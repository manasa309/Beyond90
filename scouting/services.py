from datetime import date
from math import sqrt

from django.db.models import Sum

from analytics.analysis_services import POSITION_GROUPS
from players.models import Player


SIMILARITY_FEATURES = (
    ("Goals / 90", "goals_per_90", "goals"),
    ("Assists / 90", "assists_per_90", "assists"),
    ("Shots / 90", "shots_per_90", "shots"),
    ("Key passes / 90", "key_passes_per_90", "key_passes"),
    ("Tackles / 90", "tackles_per_90", "tackles"),
    ("Interceptions / 90", "interceptions_per_90", "interceptions"),
    ("Saves / 90", "saves_per_90", "saves"),
    ("Clean sheets / 90", "clean_sheets_per_90", "clean_sheets"),
)


def _age_on(birth_date, today):
    return today.year - birth_date.year - (
        (today.month, today.day) < (birth_date.month, birth_date.day)
    )


def _matches_age_bracket(age, bracket):
    if bracket == "under_21":
        return age <= 20
    if bracket == "21_24":
        return 21 <= age <= 24
    if bracket == "25_29":
        return 25 <= age <= 29
    if bracket == "30_plus":
        return age >= 30
    return True


def _player_metrics(player):
    minutes = player.minutes or 0
    metrics = {}
    for _, key, stat in SIMILARITY_FEATURES:
        value = getattr(player, stat) or 0
        metrics[key] = value * 90 / minutes if minutes else 0.0
    return metrics


def _standardize_vectors(vectors):
    if not vectors:
        return []

    column_count = len(vectors[0])
    means = []
    standard_deviations = []
    for column_index in range(column_count):
        values = [vector[column_index] for vector in vectors]
        mean = sum(values) / len(values)
        variance = sum((value - mean) ** 2 for value in values) / len(values)
        means.append(mean)
        standard_deviations.append(sqrt(variance))

    return [
        [
            (
                (value - means[column_index]) / standard_deviations[column_index]
                if standard_deviations[column_index]
                else 0.0
            )
            for column_index, value in enumerate(vector)
        ]
        for vector in vectors
    ]


def _cosine_similarity(left, right):
    dot_product = sum(a * b for a, b in zip(left, right))
    left_norm = sqrt(sum(value * value for value in left))
    right_norm = sqrt(sum(value * value for value in right))
    if left_norm == 0 or right_norm == 0:
        return 0.0
    return dot_product / (left_norm * right_norm)


def find_similar_players(
    target_id,
    position_group="",
    age_bracket="",
    min_minutes=450,
    limit=5,
):
    players = list(
        Player.objects.annotate(
            minutes=Sum("performances__minutes_played"),
            goals=Sum("performances__goals"),
            assists=Sum("performances__assists"),
            shots=Sum("performances__shots"),
            key_passes=Sum("performances__key_passes"),
            tackles=Sum("performances__tackles"),
            interceptions=Sum("performances__interceptions"),
            saves=Sum("performances__saves"),
            clean_sheets=Sum("performances__clean_sheet"),
        ).order_by("name")
    )
    target = next((player for player in players if player.pk == target_id), None)
    if target is None:
        return {"target": None, "matches": []}

    target_group = POSITION_GROUPS[target.position]
    required_group = position_group or target_group
    target_metrics = _player_metrics(target)
    today = date.today()
    candidates = []
    for player in players:
        minutes = player.minutes or 0
        if player.pk == target.pk or minutes < min_minutes:
            continue
        if POSITION_GROUPS[player.position] != required_group:
            continue
        age = _age_on(player.date_of_birth, today)
        if not _matches_age_bracket(age, age_bracket):
            continue
        candidates.append(
            {
                "player": player,
                "age": age,
                "minutes": minutes,
                "metrics": _player_metrics(player),
            }
        )

    if not candidates or not target.minutes:
        return {
            "target": {
                "player": target,
                "age": _age_on(target.date_of_birth, today),
                "minutes": target.minutes or 0,
                "metrics": target_metrics,
            },
            "matches": [],
        }

    metric_keys = [key for _, key, _ in SIMILARITY_FEATURES]
    raw_vectors = [
        [target_metrics[key] for key in metric_keys],
        *[
            [candidate["metrics"][key] for key in metric_keys]
            for candidate in candidates
        ],
    ]
    scaled_vectors = _standardize_vectors(raw_vectors)

    target_vector_is_zero = all(value == 0 for value in scaled_vectors[0])
    for index, candidate in enumerate(candidates):
        score = _cosine_similarity(
            scaled_vectors[0],
            scaled_vectors[index + 1],
        )
        candidate_is_zero = all(
            value == 0 for value in scaled_vectors[index + 1]
        )
        if (
            target_vector_is_zero
            and candidate_is_zero
            and raw_vectors[0] == raw_vectors[index + 1]
        ):
            score = 1.0
        candidate["similarity_percent"] = round(
            max(0.0, min(score, 1.0)) * 100,
            1,
        )

    candidates.sort(
        key=lambda candidate: (
            -candidate["similarity_percent"],
            candidate["player"].name.casefold(),
        )
    )
    return {
        "target": {
            "player": target,
            "age": _age_on(target.date_of_birth, today),
            "minutes": target.minutes or 0,
            "metrics": target_metrics,
        },
        "matches": candidates[:limit],
    }
