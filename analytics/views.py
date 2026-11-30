import csv
import io
import json

from django.db.models import Avg, Count, Max, Sum
from django.contrib.admin.views.decorators import staff_member_required
from django.http import HttpResponse, HttpResponseBadRequest
from django.shortcuts import render
import plotly.graph_objects as go
from plotly.offline import get_plotlyjs_version

from analytics.models import MatchPerformance
from players.models import Player

from .analysis_services import (
    build_player_rows,
    filter_performances,
    summarize_performances,
)
from .forms import AnalyticsFilterForm, DataImportForm
from .services import DataImportError, import_performance_file


def _percentile_of_score(values, score):
    if not values:
        return 0
    below = sum(value < score for value in values)
    equal = sum(value == score for value in values)
    return (below + (equal / 2)) * 100 / len(values)


def dashboard(request):
    season = MatchPerformance.objects.aggregate(
        matches=Count("id"),
        goals=Sum("goals"),
        assists=Sum("assists"),
        average_rating=Avg("rating"),
        players=Count("player", distinct=True),
        best_rating=Max("rating"),
    )
    leaders = (
        Player.objects.annotate(
            total_goals=Sum("performances__goals"),
            total_assists=Sum("performances__assists"),
            average_rating=Avg("performances__rating"),
            appearances=Count("performances"),
        )
        .filter(appearances__gt=0)
        .order_by("-total_goals", "-average_rating", "name")[:5]
    )
    recent_performances = MatchPerformance.objects.select_related("player")[:6]
    total_players = Player.objects.count()

    context = {
        "season": season,
        "leaders": leaders,
        "recent_performances": recent_performances,
        "total_players": total_players,
        "average_rating": season["average_rating"] or 0,
    }
    return render(request, "analytics/dashboard.html", context)


def _percentile_radar_data(selected_players, player_rows):
    metrics = [
        ("goals_per_90", "Goals / 90"),
        ("assists_per_90", "Assists / 90"),
        ("shots_per_90", "Shots / 90"),
        ("key_passes_per_90", "Key passes / 90"),
        ("tackles_per_90", "Tackles / 90"),
        ("interceptions_per_90", "Interceptions / 90"),
    ]
    if any(player["position_group"] == "Goalkeeper" for player in selected_players[:2]):
        metrics.extend(
            [
                ("saves_per_90", "Saves / 90"),
                ("clean_sheets_per_90", "Clean sheets / 90"),
            ]
        )

    peers_by_group = {}
    for row in player_rows:
        peers_by_group.setdefault(row["position_group"], []).append(row)

    figure = go.Figure()
    labels = [label for _, label in metrics]
    for player in selected_players[:2]:
        peers = peers_by_group[player["position_group"]]
        percentiles = [
            round(
                _percentile_of_score(
                    [peer[metric] or 0 for peer in peers],
                    player[metric] or 0,
                ),
                1,
            )
            for metric, _ in metrics
        ]
        figure.add_trace(
            go.Scatterpolar(
                r=percentiles + [percentiles[0]],
                theta=labels + [labels[0]],
                fill="toself",
                name=player["player__name"],
                opacity=0.65,
            )
        )

    figure.update_layout(
        polar={
            "angularaxis": {"gridcolor": "#dce3da"},
            "radialaxis": {
                "visible": True,
                "range": [0, 100],
                "tickvals": [25, 50, 75, 100],
            }
        },
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin={"l": 40, "r": 40, "t": 35, "b": 35},
        legend={"orientation": "h", "y": -0.15},
    )
    return json.loads(figure.to_json())


def analysis(request):
    filter_form = AnalyticsFilterForm(request.GET)
    performances = None
    player_rows = []
    selected_players = []
    unmatched_players = []
    rating_trends = []
    radar_chart_data = None
    summary = None

    if filter_form.is_valid():
        filters = filter_form.cleaned_data
        performances = filter_performances(filters)
        summary = summarize_performances(performances)
        player_rows = build_player_rows(performances)
        matching_players = {player["player_id"]: player for player in player_rows}
        requested_players = list(filters["players"])
        selected_players = [
            matching_players[player.pk]
            for player in requested_players
            if player.pk in matching_players
        ]
        unmatched_players = [
            player
            for player in requested_players
            if player.pk not in matching_players
        ]

        if len(selected_players) >= 2:
            radar_chart_data = _percentile_radar_data(selected_players, player_rows)
            for player in selected_players:
                recent_ratings = list(
                    performances.filter(player_id=player["player_id"])
                    .order_by("-match_date", "-id")
                    .values("match_date", "rating")[:10]
                )
                recent_ratings.reverse()
                points = []
                for index, performance in enumerate(recent_ratings):
                    x = 12 + (index * 276 / max(len(recent_ratings) - 1, 1))
                    y = 86 - (max(5, min(performance["rating"], 10)) - 5) / 5 * 76
                    points.append(f"{round(x, 1)},{round(y, 1)}")
                rating_trends.append(
                    {
                        "name": player["player__name"],
                        "points": " ".join(points),
                    }
                )

    context = {
        "filter_form": filter_form,
        "player_rows": player_rows,
        "selected_players": selected_players,
        "unmatched_players": unmatched_players,
        "rating_trends": rating_trends,
        "radar_chart_data": radar_chart_data,
        "plotly_js_version": get_plotlyjs_version(),
        "summary": summary,
    }
    return render(request, "analytics/analysis.html", context)


def analysis_export(request):
    filter_form = AnalyticsFilterForm(request.GET)
    if not filter_form.is_valid():
        return HttpResponseBadRequest("Invalid analytics filters.")

    rows = build_player_rows(filter_performances(filter_form.cleaned_data))
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        (
            "Player",
            "Position group",
            "Club",
            "Matches",
            "Minutes",
            "Goals / 90",
            "Assists / 90",
            "Shots / 90",
            "Key passes / 90",
            "Tackles / 90",
            "Interceptions / 90",
            "Saves / 90",
            "Clean sheets / 90",
            "Average rating",
            "Position percentile",
        )
    )
    for row in rows:
        name = str(row["player__name"])
        club = str(row["player__club"])
        writer.writerow(
            (
                f"'{name}" if name.startswith(("=", "+", "-", "@")) else name,
                row["position_group"],
                f"'{club}" if club.startswith(("=", "+", "-", "@")) else club,
                row["appearances"],
                row["minutes"],
                round(row["goals_per_90"], 4),
                round(row["assists_per_90"], 4),
                round(row["shots_per_90"], 4),
                round(row["key_passes_per_90"], 4),
                round(row["tackles_per_90"], 4),
                round(row["interceptions_per_90"], 4),
                round(row["saves_per_90"], 4),
                round(row["clean_sheets_per_90"], 4),
                row["average_rating"],
                row["position_percentile"],
            )
        )

    response = HttpResponse(output.getvalue(), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="beyond90_leaderboard.csv"'
    return response


@staff_member_required
def ingest_data(request):
    form = DataImportForm(request.POST or None, request.FILES or None)
    summary = None

    if request.method == "POST" and form.is_valid():
        uploaded_file = form.cleaned_data["file"]
        try:
            summary = import_performance_file(
                uploaded_file,
                filename=uploaded_file.name,
                create_missing_players=form.cleaned_data["create_missing_players"],
            )
        except DataImportError as error:
            form.add_error("file", str(error))

    return render(
        request,
        "analytics/ingest.html",
        {"form": form, "summary": summary},
    )
