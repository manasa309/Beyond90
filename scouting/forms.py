from django import forms

from analytics.analysis_services import POSITION_GROUPS
from players.models import Player


AGE_BRACKETS = (
    ("", "Any age"),
    ("under_21", "20 and under"),
    ("21_24", "21–24"),
    ("25_29", "25–29"),
    ("30_plus", "30 and over"),
)


class SimilarityFilterForm(forms.Form):
    target = forms.ModelChoiceField(
        queryset=Player.objects.none(),
        empty_label="Select a player",
    )
    position_group = forms.ChoiceField(
        required=False,
        choices=[
            ("", "Target player's position"),
            *[(group, group) for group in sorted(set(POSITION_GROUPS.values()))],
        ],
    )
    age_bracket = forms.ChoiceField(required=False, choices=AGE_BRACKETS)
    min_minutes = forms.IntegerField(
        required=False,
        min_value=0,
        initial=450,
        label="Candidate minimum minutes",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["target"].queryset = Player.objects.order_by("name")
        self.fields["min_minutes"].widget.attrs.update(
            {"min": 0, "placeholder": "450"}
        )
