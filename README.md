# Beyond90 | FootballIQ

Beyond90 is a Django football-player network and analytics portfolio project. It includes player sign-up and profile editing, a searchable player directory, match-by-match performance records, position-adjusted analytics, an interactive percentile radar, CSV exports, and a player similarity finder.

## Run locally

From the project folder in PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo_data
python manage.py createsuperuser
python manage.py runserver
```

Open <http://127.0.0.1:8000/> for the overview, <http://127.0.0.1:8000/players/> for the searchable directory, <http://127.0.0.1:8000/accounts/signup/> to create a player account, and <http://127.0.0.1:8000/admin/> to manage profiles and match data.

`seed_demo_data` is safe to run more than once. It creates 34 fictional players across the four broad position groups, including six goalkeepers, with eight match records per player. Existing demo goalkeeper records with no saves are backfilled with illustrative save and clean-sheet values. Do not present the generated records as real-world football statistics.

## Analytics

Player pages calculate totals and averages from match-level records, including goals, assists, goal contributions per 90 minutes, passing percentage, and an SVG rating trend. The overview ranks players by goals and rating and summarizes all recorded matches. Ratings and profile data are indicative and depend on their source.

The Analytics page at `/analysis/` supports shared date, position, club, competition, and minimum-minutes filters. It reports position-group per-90 output, compares selected players, and shows an interactive radar of position-relative percentiles. Use **Download CSV** to export the current leaderboard filters. Goalkeeper profiles and tables include saves and clean sheets rather than outfield-only defensive stats.

The Scouting page at `/scouting/` ranks up to five candidates by cosine similarity over standardized per-90 metrics. Set a target player, position group, age bracket, and candidate minutes threshold to see the side-by-side comparison.

## Data model

- `Player` stores public player profile information.
- `MatchPerformance` stores one player's match-level statistics, including goalkeeper saves and clean sheets, and is editable in Django admin.
- A player can have no match records; the site displays empty analytics states rather than fabricated values.

## Match-data ingestion

Staff users can upload CSV or Excel `.xlsx` match-performance files at `/ingest/`. Each data row must include `player`, `match_date`, and `opponent`. Optional statistics include `minutes_played`, `goals`, `assists`, `shots`, `key_passes`, `tackles`, `interceptions`, `saves`, `clean_sheets`, `pass_completion`, `rating`, and `competition`. Common FBref-style abbreviations such as `Min`, `Gls`, `Ast`, `Sh`, `KP`, `Tkl`, and `Int` are recognized. Blank or non-numeric optional statistics are imputed as zero; rows with fewer than 90 minutes are flagged in the ingestion summary but retained.

The importer skips repeated player/date/opponent rows within a file and upserts records using the existing unique player/date/opponent key. To run the same pipeline from the command line:

```powershell
python manage.py import_football_data path\to\match_data.csv
```

Use an `.xlsx` path for Excel files. By default, every player name must match an existing profile. To opt in to creating missing profiles, include `position`, `date_of_birth`, `nationality`, `preferred_foot`, `height`, and `club` columns and pass `--create-players`; the upload page has the equivalent checkbox. The import summary reports processed rows, duplicates skipped, imputed nulls, low-minute rows, and created or updated records.
