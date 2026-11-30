import random
from datetime import date, timedelta

from django.core.management.base import BaseCommand

from analytics.models import MatchPerformance
from players.models import Player


DEMO_PLAYERS = [
    ("Maya Okafor", "CM", "Nigerian", "Harbor City FC", "Right", 170, "A tempo-setting midfielder who thrives between the lines."),
    ("Elias Berg", "ST", "Swedish", "Northbridge FC", "Left", 184, "A sharp finisher with a knack for finding space in the box."),
    ("Sofia Costa", "LW", "Portuguese", "Redwood Athletic", "Right", 165, "A direct wide forward who creates chances at speed."),
    ("Noah Williams", "CB", "English", "Lakeside United", "Right", 186, "A composed defender comfortable building from the back."),
    ("Amara Diallo", "DM", "Senegalese", "Harbor City FC", "Right", 168, "An energetic ball-winner who keeps the team moving."),
    ("Luca Moretti", "AM", "Italian", "Eastvale Rovers", "Left", 176, "A creative playmaker with a quick eye for the final pass."),
    ("Isla Campbell", "GK", "Scottish", "Northbridge FC", "Right", 173, "An assured goalkeeper with strong distribution."),
    ("Mateo Reyes", "RB", "Mexican", "Redwood Athletic", "Right", 178, "An adventurous full-back who brings width and recovery pace."),
    ("Zara McLeod", "GK", "Irish", "Kingswell United", "Left", 176, "A quick goalkeeper with confident command of the area."),
    ("Felix Hart", "GK", "German", "Westmoor City", "Right", 191, "A composed shot-stopper who organizes the back line."),
    ("Priya Nair", "GK", "Indian", "Ashford Athletic", "Right", 172, "An agile goalkeeper who reacts sharply in close range."),
    ("Tomas Varga", "GK", "Hungarian", "Pinehill FC", "Left", 188, "A tall goalkeeper with reliable handling and distribution."),
    ("Laila Haddad", "GK", "Moroccan", "Oakridge FC", "Right", 179, "A disciplined goalkeeper with quick footwork."),
    ("Jasper Cole", "CB", "Welsh", "Millfield Town", "Right", 189, "A strong centre-back who reads danger early."),
    ("Kofi Mensah", "CB", "Ghanaian", "Southgate Rovers", "Right", 185, "A mobile defender comfortable defending in space."),
    ("Elena Rossi", "LB", "Italian", "Eastvale Rovers", "Left", 168, "A balanced full-back who supports attacks with good timing."),
    ("Gabriel Silva", "RB", "Brazilian", "Harbor City FC", "Right", 180, "A progressive full-back with energetic recovery runs."),
    ("Theo Novak", "LB", "Croatian", "Northbridge FC", "Left", 182, "A measured defender with accurate crossing."),
    ("Nia Okeke", "CB", "Nigerian", "Redwood Athletic", "Right", 178, "A composed centre-back with strong aerial timing."),
    ("Hugo Martin", "DM", "Spanish", "Lakeside United", "Right", 177, "A positional midfielder who protects the defence."),
    ("Chloe Bennett", "CM", "American", "Oakridge FC", "Right", 169, "A tireless midfielder who links both sides of the pitch."),
    ("Youssef Karim", "AM", "Tunisian", "Westmoor City", "Left", 174, "A creative midfielder who finds pockets between the lines."),
    ("Aiden Patel", "CM", "English", "Pinehill FC", "Right", 181, "A progressive passer who controls the tempo."),
    ("Leila Abadi", "DM", "Iranian", "Kingswell United", "Left", 171, "A disciplined ball-winner with sharp anticipation."),
    ("Finn Gallagher", "AM", "Irish", "Millfield Town", "Right", 175, "A technical playmaker who creates chances from central areas."),
    ("Anika Das", "CM", "Bangladeshi", "Southgate Rovers", "Right", 166, "A composed midfielder with excellent close control."),
    ("Rafael Costa", "ST", "Portuguese", "Ashford Athletic", "Left", 183, "A mobile striker who attacks space behind the defence."),
    ("Brooke Jensen", "LW", "Danish", "Eastvale Rovers", "Right", 170, "A direct winger who creates separation in one-on-one play."),
    ("Idris Saleh", "RW", "Egyptian", "Harbor City FC", "Left", 178, "A quick wide forward with a precise final pass."),
    ("Kai Nakamura", "ST", "Japanese", "Northbridge FC", "Right", 176, "A sharp-moving forward who presses from the front."),
    ("Amelie Laurent", "LW", "French", "Lakeside United", "Left", 167, "A technical winger who combines dribbling with smart movement."),
    ("Malik Johnson", "RW", "American", "Redwood Athletic", "Right", 182, "A powerful winger who threatens the space behind."),
    ("Santiago Flores", "ST", "Argentinian", "Westmoor City", "Left", 180, "A composed finisher who links play around the box."),
    ("Emily Price", "RW", "Welsh", "Oakridge FC", "Right", 172, "A creative forward with an eye for the cut-back."),
]

OPPONENTS = [
    "Riverside Town", "Westmoor City", "Ashford Athletic", "Pinehill FC",
    "Kingswell United", "Southgate Rovers", "Millfield Town", "Oakridge FC",
]


class Command(BaseCommand):
    help = "Create clearly fictional sample players and match performances for a demo."

    def handle(self, *args, **options):
        randomizer = random.Random(2026)
        today = date.today()
        players_created = 0
        performances_created = 0

        for player_index, (
            name,
            position,
            nationality,
            club,
            foot,
            height,
            bio,
        ) in enumerate(DEMO_PLAYERS):
            player, created = Player.objects.get_or_create(
                name=name,
                defaults={
                    "date_of_birth": date(2000 + randomizer.randint(0, 5), 3, 12),
                    "nationality": nationality,
                    "position": position,
                    "preferred_foot": foot,
                    "height": height,
                    "club": club,
                    "bio": bio,
                },
            )
            players_created += int(created)
            for match_number in range(8):
                opponent = OPPONENTS[(match_number + player_index) % len(OPPONENTS)]
                match_date = today - timedelta(days=(7 * (7 - match_number)))
                goal_probability = {
                    "GK": 0.005,
                    "CB": 0.035,
                    "LB": 0.04,
                    "RB": 0.04,
                    "DM": 0.045,
                    "CM": 0.09,
                    "AM": 0.16,
                    "LW": 0.20,
                    "RW": 0.20,
                    "ST": 0.32,
                }[position]
                assist_probability = {
                    "GK": 0.005,
                    "CB": 0.015,
                    "LB": 0.08,
                    "RB": 0.08,
                    "DM": 0.07,
                    "CM": 0.13,
                    "AM": 0.22,
                    "LW": 0.20,
                    "RW": 0.20,
                    "ST": 0.15,
                }[position]
                defensive_role = position in {"CB", "LB", "RB", "DM"}
                performance_defaults = {
                    "competition": "Continental Development League",
                    "minutes_played": randomizer.choice([63, 78, 84, 90]),
                    "goals": int(randomizer.random() < goal_probability),
                    "assists": int(randomizer.random() < assist_probability),
                    "shots": randomizer.randint(0, 4) if position != "GK" else 0,
                    "key_passes": randomizer.randint(0, 4) if position != "GK" else 0,
                    "tackles": (
                        randomizer.randint(1, 6)
                        if defensive_role
                        else randomizer.randint(0, 3) if position != "GK" else 0
                    ),
                    "interceptions": (
                        randomizer.randint(1, 5)
                        if defensive_role
                        else randomizer.randint(0, 2) if position != "GK" else 0
                    ),
                    "saves": randomizer.randint(2, 8) if position == "GK" else 0,
                    "clean_sheet": (
                        randomizer.random() < 0.3 if position == "GK" else False
                    ),
                    "pass_completion": round(randomizer.uniform(70, 96), 1),
                    "rating": round(randomizer.uniform(6.2, 9.1), 1),
                }
                performance, created = MatchPerformance.objects.get_or_create(
                    player=player,
                    match_date=match_date,
                    opponent=opponent,
                    defaults=performance_defaults,
                )
                if (
                    not created
                    and position == "GK"
                    and performance.competition == "Continental Development League"
                    and performance.saves == 0
                ):
                    performance.saves = performance_defaults["saves"]
                    performance.clean_sheet = performance_defaults["clean_sheet"]
                    performance.save(update_fields=("saves", "clean_sheet"))
                performances_created += int(created)

        self.stdout.write(
            self.style.SUCCESS(
                f"Demo dataset ready: {players_created} new fictional players and "
                f"{performances_created} new match performances."
            )
        )
        self.stdout.write(
            "All names, clubs, competitions, and statistics in this demo dataset are fictional."
        )
