<p align="center">
  <img src="docs/screenshots/beyond90-logo.png" alt="Beyond90 logo" width="220">
</p>

# Beyond90 | FootballIQ

Beyond90 is a football player discovery and performance analytics platform built with Django. It combines player profiles, match-level statistics, position-aware analytics, CSV and Excel data ingestion, and similarity-based scouting in one web application.

---

## Overview

The platform provides a central space for exploring player profiles and evaluating performance from match data.

Core capabilities include:

- Player registration and profile management
- A searchable and filterable player directory
- Match-performance records and rating trends
- Position-relative analytics and percentile comparisons
- Interactive player radar charts
- CSV exports for filtered analytics
- Cosine-similarity player scouting
- Staff-only CSV and Excel match-data ingestion
- Django administration for profiles and match records

> The demo dataset contains 34 fictional players and their match records. It is intended for development, demonstration, and testing only, not for real-world scouting or recruitment decisions.

## Application Preview

### Overview

The landing page introduces the Beyond90 player network and highlights the platform's focus on football profiles and performance.

![Beyond90 overview page](docs/screenshots/overview.png)

### Player Directory

Search and browse player profiles, with filters for position and profile details.

![Beyond90 player directory](docs/screenshots/player-directory.png)

### Analytics

Explore match statistics, position-aware per-90 rankings, and exportable analytics.

![Beyond90 analytics page](docs/screenshots/analytics.png)

### Scouting

Find statistically similar players using position, age, and minutes filters.

![Beyond90 scouting page](docs/screenshots/scouting.png)

---

## Key Features

### Player Profiles

- Create an account and link it to a player profile
- Edit personal, physical, and footballing profile details
- Upload profile images
- Browse players by name, club, nationality, or position
- View appearances, minutes, goals, assists, passing, ratings, and goalkeeper statistics
- Inspect recent match records and a rating trend

### Analytics Dashboard

- Summary of total players, matches, goals, assists, and average rating
- Top-player rankings
- Recent-match overview
- Date, position, club, competition, and minimum-minute filters
- Per-90 metrics for goals, assists, shots, key passes, tackles, interceptions, saves, and clean sheets
- Position-group leaderboard rankings and percentile scores
- Comparison of up to two selected players through an interactive radar chart
- Filtered leaderboard export in CSV format

### Player Similarity Scouting

- Select a target player
- Filter candidates by position group and age bracket
- Apply a minimum recorded-minute threshold
- Rank up to five candidates using standardized per-90 metrics and cosine similarity
- Compare target and candidate values side by side

### Match-Data Import

- Upload `.csv` or `.xlsx` files through the staff-only ingestion page
- Import records from the command line
- Recognize common FBref-style column names
- Skip duplicate records within an upload
- Update or create match-performance records by player, date, and opponent
- Flag low-minute records while retaining valid data
- Optionally create missing player profiles

---

## Technology Stack

| Category | Technology |
| --- | --- |
| Framework | Django |
| Language | Python |
| Database | SQLite |
| Data processing | pandas and NumPy |
| Visualization | Plotly |
| Spreadsheet support | openpyxl |
| Image handling | Pillow |
| Frontend | Django templates, HTML, CSS, and JavaScript |

---

## Requirements

- Python 3.10 or later recommended
- pip
- Django 5.1 or later
- A virtual-environment tool such as `venv`

The complete Python dependencies are listed in `requirements.txt`.

---

## Local Setup

Clone the repository and enter the project directory:

```powershell
git clone https://github.com/manasa309/FootballIQ.git
cd FootballIQ
```

Create and activate a virtual environment:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Apply database migrations:

```powershell
python manage.py migrate
```

Load the fictional demonstration dataset:

```powershell
python manage.py seed_demo_data
```

Create a Django administrator account:

```powershell
python manage.py createsuperuser
```

Start the development server:

```powershell
python manage.py runserver
```

Open <http://127.0.0.1:8000/>.

---

## Application Routes

| Area | Route | Access |
| --- | --- | --- |
| Dashboard | `/` | Public |
| Analytics | `/analysis/` | Public |
| CSV export | `/analysis/export.csv` | Public |
| Player directory | `/players/` | Public |
| Player profile | `/players/<player_id>/` | Public |
| Player similarity | `/scouting/` | Public |
| Sign up | `/accounts/signup/` | Public |
| Login | `/accounts/login/` | Public |
| Logout | `/accounts/logout/` | Authenticated |
| My profile | `/accounts/profile/` | Authenticated |
| Edit profile | `/accounts/profile/edit/` | Authenticated |
| Match-data ingestion | `/ingest/` | Staff |
| Django admin | `/admin/` | Staff |

---

## Demo Data

The `seed_demo_data` management command creates 34 fictional players across four position groups, including goalkeepers, and generates eight match records per player.

The command is safe to run repeatedly:

```powershell
python manage.py seed_demo_data
```

Existing fictional goalkeeper records are backfilled with illustrative save and clean-sheet values when needed.

> Player names, clubs, competitions, and statistics in the seeded data are fictional. Do not present the demo dataset as real football data.

---

## Importing Match Data

Staff users can import match-performance data from the browser at `/ingest/`.

Required columns:

| Column | Description |
| --- | --- |
| `player` | Exact name of an existing player profile |
| `match_date` | Match date |
| `opponent` | Opposing team |

Supported optional columns include:

```text
minutes_played, goals, assists, shots, key_passes, tackles,
interceptions, saves, clean_sheets, pass_completion, rating,
competition
```

Common abbreviations are also recognized, including `Min`, `Gls`, `Ast`, `Sh`, `KP`, `Tkl`, `Int`, `Saves`, and `CS`.

Blank or non-numeric optional values are imputed as zero. Records below 90 minutes are flagged in the import summary and retained. Duplicate player/date/opponent rows within a file are skipped.

### Import through the command line

CSV example:

```powershell
python manage.py import_football_data "path\to\match_data.csv"
```

Excel example:

```powershell
python manage.py import_football_data "path\to\match_data.xlsx"
```

By default, imported player names must match existing player profiles. Missing profiles can be created with:

```powershell
python manage.py import_football_data "path\to\match_data.csv" --create-players
```

The player creation option requires the following profile columns:

```text
position, date_of_birth, nationality, preferred_foot, height, club
```

The import summary reports received and processed rows, skipped duplicates, imputed null values, low-minute records, created and updated match records, and newly created player profiles.

---

## Running Tests

Run the complete Django test suite:

```powershell
python manage.py test
```

Run tests for an individual application:

```powershell
python manage.py test analytics
python manage.py test players
python manage.py test scouting
python manage.py test accounts
```

---

## Project Structure

```text
FootballIQ/
|-- accounts/       Account registration, login, logout, and profile editing
|-- analytics/      Dashboard, filters, imports, per-90 calculations, and exports
|-- config/         Django project settings and top-level routes
|-- matches/        Additional match-related application files
|-- media/          Uploaded player images
|-- players/        Player model, directory, and player detail pages
|-- scouting/       Similarity search and candidate comparison
|-- manage.py       Django command-line utility
|-- requirements.txt
`-- README.md
```

---

## Data Model

### Player

Stores the public profile and account linkage for a player:

- Name and date of birth
- Nationality
- Position
- Preferred foot
- Height and club
- Profile image
- Biography
- Optional Django user account

### MatchPerformance

Stores one match record for a player:

- Match date and opponent
- Competition
- Minutes played
- Goals, assists, shots, and key passes
- Tackles and interceptions
- Goalkeeper saves and clean sheet
- Pass completion
- Match rating

The combination of player, match date, and opponent is unique. Players may have no match records; the interface presents empty analytics states rather than generating fabricated values.

---

## Development Notes

- Django debug mode and SQLite are configured for local development.
- The default settings file contains development credentials and is not production-ready.
- Before deployment, replace the hard-coded secret key, set `DEBUG=False`, configure `ALLOWED_HOSTS`, and use a production database and media storage solution.
- Ratings and imported statistics should be treated according to their source quality and completeness.
- The app includes illustrative match ingestion and analytics logic intended for a portfolio or academic context.

---

## License

No license has been included in this repository. If the project is intended for public distribution or reuse, add an appropriate open-source license.
