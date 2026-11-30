from datetime import date

from django.test import TestCase
from django.urls import reverse

from analytics.models import MatchPerformance
from players.models import Player
from scouting.services import find_similar_players


class PlayerSimilarityTests(TestCase):
    def setUp(self):
        today = date.today()
        self.target = self.create_player(
            "Target Forward",
            "ST",
            date(today.year - 26, 6, 1),
        )
        self.similar = self.create_player(
            "Similar Forward",
            "ST",
            date(today.year - 19, 6, 1),
        )
        self.different = self.create_player(
            "Different Forward",
            "ST",
            date(today.year - 27, 6, 1),
        )
        self.defender = self.create_player(
            "Defender",
            "CB",
            date(today.year - 22, 6, 1),
        )
        self.create_performance(self.target, goals=2, assists=1, shots=4, key_passes=2, tackles=1)
        self.create_performance(self.similar, goals=2, assists=1, shots=4, key_passes=2, tackles=1)
        self.create_performance(self.different, tackles=5, interceptions=6)
        self.create_performance(self.defender, tackles=5, interceptions=6)

    def create_player(self, name, position, birth_date):
        return Player.objects.create(
            name=name,
            date_of_birth=birth_date,
            nationality="Canadian",
            position=position,
            preferred_foot="Right",
            height=178,
            club="Test FC",
        )

    def create_performance(self, player, **stats):
        return MatchPerformance.objects.create(
            player=player,
            match_date=date(2025, 1, 1),
            opponent=f"Opponent {player.name}",
            minutes_played=90,
            **stats,
        )

    def test_cosine_similarity_ranks_matching_players_first(self):
        result = find_similar_players(self.target.pk, min_minutes=90)

        self.assertEqual(result["matches"][0]["player"], self.similar)
        self.assertEqual(result["matches"][0]["similarity_percent"], 100)
        self.assertNotIn(
            self.defender,
            [match["player"] for match in result["matches"]],
        )

    def test_filters_apply_position_age_and_minimum_minutes(self):
        age_filtered = find_similar_players(
            self.target.pk,
            age_bracket="under_21",
            min_minutes=90,
        )
        minutes_filtered = find_similar_players(
            self.target.pk,
            age_bracket="under_21",
            min_minutes=91,
        )

        self.assertEqual(
            [match["player"] for match in age_filtered["matches"]],
            [self.similar],
        )
        self.assertEqual(minutes_filtered["matches"], [])

    def test_identical_zero_stat_profiles_receive_full_similarity(self):
        target = self.create_player("Zero Target", "GK", date(2000, 1, 1))
        candidate = self.create_player("Zero Candidate", "GK", date(2001, 1, 1))
        self.create_performance(target)
        self.create_performance(candidate)

        result = find_similar_players(target.pk, min_minutes=90)

        self.assertEqual(result["matches"][0]["similarity_percent"], 100)

    def test_similarity_page_renders_candidate_comparison(self):
        response = self.client.get(
            reverse("scouting:similarity"),
            {"target": self.target.pk, "min_minutes": 90},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Players like")
        self.assertContains(response, "Similar Forward")
        self.assertContains(response, "100.0% match")
