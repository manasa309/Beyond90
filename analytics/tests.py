import csv

from datetime import date
from io import BytesIO, StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

import pandas as pd

from analytics.models import MatchPerformance
from analytics.services import DataImportError, import_performance_file
from players.models import Player


class SeedDemoDataTests(TestCase):
    def test_seed_command_is_repeatable_and_creates_fictional_data(self):
        call_command("seed_demo_data", stdout=StringIO())
        initial_player_count = Player.objects.count()
        initial_performance_count = MatchPerformance.objects.count()

        call_command("seed_demo_data", stdout=StringIO())

        self.assertEqual(initial_player_count, 34)
        self.assertEqual(initial_performance_count, 272)
        self.assertEqual(Player.objects.filter(position="GK").count(), 6)
        self.assertTrue(
            MatchPerformance.objects.filter(
                player__position="GK",
                saves__gt=0,
            ).exists()
        )
        self.assertEqual(Player.objects.count(), initial_player_count)
        self.assertEqual(MatchPerformance.objects.count(), initial_performance_count)
        self.assertEqual(
            MatchPerformance.objects.values("competition").distinct().get()["competition"],
            "Continental Development League",
        )


class AnalyticsWorkspaceTests(TestCase):
    def setUp(self):
        self.striker_one = self.create_player("Avery Morgan", "ST", "Northbridge FC")
        self.striker_two = self.create_player("Jamie Clarke", "ST", "Riverside FC")
        self.defender = self.create_player("Riley Chen", "CB", "Northbridge FC")
        self.create_performance(
            self.striker_one,
            date(2025, 1, 1),
            "Premier League",
            minutes_played=90,
            goals=1,
            rating=8,
        )
        self.create_performance(
            self.striker_one,
            date(2025, 1, 2),
            "National Cup",
            minutes_played=30,
            goals=1,
            rating=7,
        )
        self.create_performance(
            self.striker_two,
            date(2025, 1, 2),
            "Premier League",
            minutes_played=90,
            goals=1,
            rating=7,
        )
        self.create_performance(
            self.defender,
            date(2025, 1, 2),
            "Premier League",
            minutes_played=90,
            tackles=3,
            rating=8,
        )

    def create_player(self, name, position, club):
        return Player.objects.create(
            name=name,
            date_of_birth=date(2002, 5, 14),
            nationality="Canadian",
            position=position,
            preferred_foot="Right",
            height=178,
            club=club,
        )

    def create_performance(self, player, match_date, competition, **stats):
        return MatchPerformance.objects.create(
            player=player,
            match_date=match_date,
            opponent=f"Opponent {player.name} {match_date}",
            competition=competition,
            **stats,
        )

    def test_analysis_filters_performances_and_groups_position_percentiles(self):
        response = self.client.get(
            reverse("analysis"),
            {
                "date_from": "2025-01-02",
                "date_to": "2025-01-02",
                "position": "ST",
                "club": "Riverside FC",
                "competition": "Premier League",
                "min_minutes": "60",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [row["player__name"] for row in response.context["player_rows"]],
            ["Jamie Clarke"],
        )
        self.assertEqual(response.context["summary"]["matches"], 1)

    def test_analysis_compares_players_using_the_same_filters(self):
        response = self.client.get(
            reverse("analysis"),
            {
                "date_from": "2025-01-01",
                "date_to": "2025-01-02",
                "players": [self.striker_one.pk, self.striker_two.pk],
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [player["player__name"] for player in response.context["selected_players"]],
            ["Avery Morgan", "Jamie Clarke"],
        )
        self.assertEqual(response.context["selected_players"][0]["appearances"], 2)
        self.assertEqual(
            response.context["selected_players"][0]["goal_contributions_per_90"],
            1.5,
        )
        self.assertEqual(
            response.context["selected_players"][0]["position_percentile"],
            75,
        )
        self.assertEqual(
            response.context["selected_players"][1]["position_percentile"],
            25,
        )
        self.assertEqual(len(response.context["rating_trends"]), 2)
        radar = response.context["radar_chart_data"]
        self.assertEqual(len(radar["data"]), 2)
        self.assertIn("Goals / 90", radar["data"][0]["theta"])
        defender_row = next(
            row
            for row in response.context["player_rows"]
            if row["player_id"] == self.defender.pk
        )
        self.assertIsNone(defender_row["position_percentile"])
        self.assertContains(response, "POSITION PERCENTILE")
        self.assertContains(response, '<strong class="percentile-score">75%</strong>')
        self.assertContains(
            response,
            '</strong> <small class="percentile-context">of 2 players</small>',
        )
        self.assertContains(response, "of 2 players")
        self.assertNotContains(response, '<small>goals + assists / 90</small>')

    def test_analysis_export_uses_the_same_filters_as_the_leaderboard(self):
        response = self.client.get(
            reverse("analysis_export"),
            {"club": "Riverside FC", "date_from": "2025-01-01"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/csv; charset=utf-8")
        rows = list(csv.DictReader(StringIO(response.content.decode("utf-8"))))
        self.assertEqual([row["Player"] for row in rows], ["Jamie Clarke"])
        self.assertIn("Goals / 90", rows[0])

    def test_analysis_tables_show_goalkeeper_performance_metrics(self):
        keeper = self.create_player("Jordan Keeper", "GK", "Northbridge FC")
        self.create_performance(
            keeper,
            date(2025, 1, 3),
            "Premier League",
            minutes_played=90,
            saves=5,
            clean_sheet=True,
        )

        response = self.client.get(reverse("analysis"))
        row = next(
            row
            for row in response.context["player_rows"]
            if row["player_id"] == keeper.pk
        )

        self.assertEqual(row["saves_per_90"], 5)
        self.assertEqual(row["clean_sheets_per_90"], 1)
        self.assertContains(response, "SAVES / 90")
        self.assertContains(response, "CLEAN SHEETS / 90")

    def test_players_without_records_in_filter_are_reported(self):
        response = self.client.get(
            reverse("analysis"),
            {
                "position": "ST",
                "players": [self.striker_one.pk, self.defender.pk],
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [player.pk for player in response.context["unmatched_players"]],
            [self.defender.pk],
        )
        self.assertContains(response, "These players are excluded from the comparison.")

    def test_analysis_rejects_reversed_date_range(self):
        response = self.client.get(
            reverse("analysis"),
            {"date_from": "2025-01-03", "date_to": "2025-01-01"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.context["filter_form"].is_valid())
        self.assertIsNone(response.context["summary"])

    def test_theme_picker_is_available_on_analytics_page(self):
        response = self.client.get(reverse("analysis"))

        self.assertContains(response, 'value="light">Light</option>')
        self.assertContains(response, 'value="dark">Dark</option>')
        self.assertContains(response, 'value="lavender">Lavender</option>')


class PerformanceDataImportTests(TestCase):
    def setUp(self):
        self.player = Player.objects.create(
            name="Avery Morgan",
            date_of_birth=date(2002, 5, 14),
            nationality="Canadian",
            position="CM",
            preferred_foot="Right",
            height=178,
            club="Northbridge FC",
        )

    def csv_file(self, contents):
        return BytesIO(contents.encode("utf-8"))

    def test_imports_alias_columns_skips_file_duplicates_and_reports_quality(self):
        contents = (
            "Player,Date,Opponent,Min,Gls,Ast,Sh,KP,Tkl,Int,"
            "Pass Completion %,Rating,Competition\n"
            "Avery Morgan,2025-01-01,Riverside FC,45,1,,,,,,,7.5,League\n"
            "Avery Morgan,2025-01-01,Riverside FC,45,9,,,,,,,7.5,League\n"
        )

        summary = import_performance_file(
            self.csv_file(contents),
            filename="stats.csv",
        )

        self.assertEqual(summary["rows_received"], 2)
        self.assertEqual(summary["rows_processed"], 1)
        self.assertEqual(summary["duplicates_skipped"], 1)
        self.assertEqual(summary["outliers_flagged"], 1)
        self.assertGreater(summary["nulls_imputed"], 0)
        self.assertEqual(summary["records_created"], 1)
        performance = MatchPerformance.objects.get()
        self.assertEqual(performance.player, self.player)
        self.assertEqual(performance.goals, 1)
        self.assertEqual(performance.minutes_played, 45)

    def test_repeat_import_updates_matching_database_record(self):
        data = (
            "player,match_date,opponent,minutes_played,goals\n"
            "Avery Morgan,2025-01-01,Riverside FC,90,1\n"
        )
        import_performance_file(self.csv_file(data), filename="stats.csv")
        summary = import_performance_file(
            self.csv_file(data.replace(",90,1", ",90,2")),
            filename="stats.csv",
        )

        self.assertEqual(summary["records_created"], 0)
        self.assertEqual(summary["records_updated"], 1)
        self.assertEqual(MatchPerformance.objects.get().goals, 2)

    def test_imports_excel_workbooks(self):
        workbook = BytesIO()
        pd.DataFrame(
            [
                {
                    "player": "Avery Morgan",
                    "match_date": "2025-01-01",
                    "opponent": "Riverside FC",
                    "minutes_played": 90,
                    "goals": 1,
                }
            ]
        ).to_excel(workbook, index=False)
        workbook.seek(0)

        summary = import_performance_file(workbook, filename="stats.xlsx")

        self.assertEqual(summary["rows_processed"], 1)
        self.assertEqual(MatchPerformance.objects.get().goals, 1)

    def test_management_command_uses_the_import_pipeline(self):
        with TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "stats.csv"
            path.write_text(
                "player,match_date,opponent,minutes_played,goals\n"
                "Avery Morgan,2025-01-01,Riverside FC,90,1\n",
                encoding="utf-8",
            )
            output = StringIO()

            call_command("import_football_data", str(path), stdout=output)

        self.assertIn("Rows processed: 1", output.getvalue())
        self.assertEqual(MatchPerformance.objects.get().goals, 1)

    def test_management_command_can_create_missing_players_with_flag(self):
        with TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "new_player.csv"
            path.write_text(
                "player,match_date,opponent,position,date_of_birth,nationality,"
                "preferred_foot,height,club\n"
                "New Player,2025-01-01,Riverside FC,CM,2002-05-14,"
                "Canadian,Right,178,Northbridge FC\n",
                encoding="utf-8",
            )
            call_command(
                "import_football_data",
                str(path),
                create_players=True,
                stdout=StringIO(),
            )

        self.assertTrue(Player.objects.filter(name="New Player").exists())
        self.assertEqual(MatchPerformance.objects.count(), 1)

    def test_missing_columns_or_unknown_players_fail_before_writing(self):
        with self.assertRaisesMessage(DataImportError, "Missing required columns"):
            import_performance_file(
                self.csv_file("player,match_date\nAvery Morgan,2025-01-01\n"),
                filename="stats.csv",
            )

        with self.assertRaisesMessage(DataImportError, "Create player profiles"):
            import_performance_file(
                self.csv_file(
                    "player,match_date,opponent\n"
                    "Unknown Player,2025-01-01,Riverside FC\n"
                ),
                filename="stats.csv",
            )

        self.assertFalse(MatchPerformance.objects.exists())

    def test_opt_in_import_creates_complete_player_profiles_and_goalkeeper_stats(self):
        contents = (
            "player,match_date,opponent,minutes_played,saves,clean_sheets,"
            "position,date_of_birth,nationality,preferred_foot,height,club\n"
            "New Keeper,2025-01-01,Riverside FC,90,5,1,"
            "GK,2002-05-14,Canadian,Right,178,Northbridge FC\n"
        )

        summary = import_performance_file(
            self.csv_file(contents),
            filename="keepers.csv",
            create_missing_players=True,
        )

        keeper = Player.objects.get(name="New Keeper")
        performance = MatchPerformance.objects.get()
        self.assertEqual(summary["players_created"], 1)
        self.assertEqual(keeper.position, "GK")
        self.assertEqual(performance.saves, 5)
        self.assertTrue(performance.clean_sheet)

    def test_opt_in_player_creation_requires_real_profile_values(self):
        contents = (
            "player,match_date,opponent,position\n"
            "New Prospect,2025-01-01,Riverside FC,CM\n"
        )

        with self.assertRaisesMessage(DataImportError, "valid profile columns"):
            import_performance_file(
                self.csv_file(contents),
                filename="players.csv",
                create_missing_players=True,
            )

        self.assertFalse(Player.objects.filter(name="New Prospect").exists())

    def test_upload_page_is_staff_only_and_shows_import_summary(self):
        response = self.client.get(reverse("ingest_data"))
        self.assertEqual(response.status_code, 302)

        staff_user = get_user_model().objects.create_user(
            username="data-admin",
            password="test-password",
            is_staff=True,
        )
        self.client.force_login(staff_user)
        uploaded_file = SimpleUploadedFile(
            "stats.csv",
            (
                b"player,match_date,opponent,minutes_played,goals\n"
                b"Avery Morgan,2025-01-01,Riverside FC,45,1\n"
            ),
            content_type="text/csv",
        )
        response = self.client.post(
            reverse("ingest_data"),
            {"file": uploaded_file},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "ROWS PROCESSED")
        self.assertContains(response, "OUTLIERS FLAGGED")
        self.assertEqual(MatchPerformance.objects.count(), 1)
