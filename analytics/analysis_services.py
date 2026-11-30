from django.db.models import Avg, Count, Sum

from analytics.models import MatchPerformance


POSITION_GROUPS = {
    "GK": "Goalkeeper",
    "CB": "Defence",
    "LB": "Defence",
    "RB": "Defence",
    "DM": "Midfield",
    "CM": "Midfield",
    "AM": "Midfield",
    "LW": "Attack",
    "RW": "Attack",
    "ST": "Attack",
}
POSITION_PERCENTILE_METRICS = {
    "Goalkeeper": "saves_per_90",
    "Defence": "interceptions_per_90",
    "Midfield": "key_passes_per_90",
    "Attack": "goal_contributions_per_90",
}
PER_90_STATS = (
    "goals",
    "assists",
    "shots",
    "key_passes",
    "tackles",
    "interceptions",
    "saves",
    "clean_sheets",
)


def filter_performances(filters):
    performances = MatchPerformance.objects.select_related("player")
    if filters["date_from"]:
        performances = performances.filter(match_date__gte=filters["date_from"])
    if filters["date_to"]:
        performances = performances.filter(match_date__lte=filters["date_to"])
    if filters["position"]:
        performances = performances.filter(player__position=filters["position"])
    if filters["club"]:
        performances = performances.filter(player__club=filters["club"])
    if filters["competition"]:
        performances = performances.filter(competition=filters["competition"])
    if filters["min_minutes"] is not None:
        performances = performances.filter(
            minutes_played__gte=filters["min_minutes"]
        )
    return performances


def summarize_performances(performances):
    return performances.aggregate(
        matches=Count("id"),
        minutes=Sum("minutes_played"),
        goals=Sum("goals"),
        assists=Sum("assists"),
        average_rating=Avg("rating"),
    )


def build_player_rows(performances):
    player_rows = list(
        performances.values(
            "player_id",
            "player__name",
            "player__position",
            "player__club",
        )
        .annotate(
            appearances=Count("id"),
            minutes=Sum("minutes_played"),
            goals=Sum("goals"),
            assists=Sum("assists"),
            shots=Sum("shots"),
            key_passes=Sum("key_passes"),
            tackles=Sum("tackles"),
            interceptions=Sum("interceptions"),
            saves=Sum("saves"),
            clean_sheets=Sum("clean_sheet"),
            average_pass_completion=Avg("pass_completion"),
            average_rating=Avg("rating"),
        )
        .order_by("player__name")
    )

    for player in player_rows:
        minutes = player["minutes"] or 0
        player["position_group"] = POSITION_GROUPS[player["player__position"]]
        for stat in PER_90_STATS:
            player[f"{stat}_per_90"] = (
                (player[stat] or 0) * 90 / minutes if minutes else 0
            )
        player["goal_contributions_per_90"] = (
            ((player["goals"] or 0) + (player["assists"] or 0)) * 90 / minutes
            if minutes
            else 0
        )

    group_values = {}
    for player in player_rows:
        metric = POSITION_PERCENTILE_METRICS[player["position_group"]]
        player["percentile_metric"] = metric
        group_values.setdefault(player["position_group"], []).append(
            player[metric] or 0
        )

    for player in player_rows:
        peers = group_values[player["position_group"]]
        player["position_peer_count"] = len(peers)
        if len(peers) < 2:
            player["position_percentile"] = None
        else:
            score = player[player["percentile_metric"]] or 0
            below = sum(value < score for value in peers)
            equal = sum(value == score for value in peers)
            player["position_percentile"] = round(
                (below + (equal / 2)) * 100 / len(peers)
            )

    player_rows.sort(
        key=lambda player: (
            player["position_group"],
            -player["goal_contributions_per_90"],
            -(player["average_rating"] or 0),
            player["player__name"].casefold(),
        )
    )
    return player_rows
