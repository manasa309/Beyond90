from django.shortcuts import render

from .forms import SimilarityFilterForm
from .services import SIMILARITY_FEATURES, find_similar_players


def player_similarity(request):
    form = SimilarityFilterForm(request.GET or None)
    target = None
    matches = []
    comparison_rows = []

    if form.is_bound and form.is_valid():
        selected_target = form.cleaned_data["target"]
        result = find_similar_players(
            target_id=selected_target.pk,
            position_group=form.cleaned_data["position_group"],
            age_bracket=form.cleaned_data["age_bracket"],
            min_minutes=form.cleaned_data["min_minutes"] or 0,
        )
        target = result["target"]
        matches = result["matches"]
        if target:
            for label, key, _ in SIMILARITY_FEATURES:
                comparison_rows.append(
                    {
                        "label": label,
                        "target_value": target["metrics"][key],
                        "candidate_values": [
                            candidate["metrics"][key] for candidate in matches
                        ],
                    }
                )

    return render(
        request,
        "scouting/similarity.html",
        {
            "form": form,
            "target": target,
            "matches": matches,
            "comparison_rows": comparison_rows,
        },
    )
