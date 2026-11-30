import re
from pathlib import Path

import pandas as pd
from django.db import transaction

from analytics.models import MatchPerformance
from players.models import Player


class DataImportError(ValueError):
    """Raised when an uploaded dataset cannot safely be imported."""


COLUMN_ALIASES = {
    "player": ("player", "player_name", "name"),
    "match_date": ("match_date", "date", "game_date", "kickoff_date"),
    "opponent": ("opponent", "opposition", "vs"),
    "competition": ("competition", "league", "tournament"),
    "minutes_played": ("minutes_played", "minutes", "min"),
    "goals": ("goals", "goal", "gls"),
    "assists": ("assists", "assist", "ast"),
    "shots": ("shots", "total_shots", "sh"),
    "key_passes": ("key_passes", "key_pass", "kp"),
    "tackles": ("tackles", "tkl"),
    "interceptions": ("interceptions", "int"),
    "saves": ("saves", "shots_saved", "saves_made"),
    "clean_sheet": ("clean_sheet", "clean_sheets", "cs"),
    "pass_completion": (
        "pass_completion",
        "pass_completion_pct",
        "pass_completion_percentage",
        "pass_percentage",
        "pass_pct",
        "cmp_pct",
    ),
    "rating": ("rating", "match_rating", "performance_rating"),
    "player_position": ("player_position", "position", "pos"),
    "date_of_birth": ("date_of_birth", "birth_date", "dob"),
    "nationality": ("nationality", "country"),
    "preferred_foot": ("preferred_foot", "foot"),
    "height": ("height", "height_cm"),
    "club": ("club", "team"),
}
REQUIRED_COLUMNS = ("player", "match_date", "opponent")
INTEGER_COLUMNS = (
    "minutes_played",
    "goals",
    "assists",
    "shots",
    "key_passes",
    "tackles",
    "interceptions",
    "saves",
    "clean_sheet",
)
OPTIONAL_COLUMNS = (
    "competition",
    *INTEGER_COLUMNS,
    "pass_completion",
    "rating",
)
PLAYER_PROFILE_COLUMNS = (
    "player_position",
    "date_of_birth",
    "nationality",
    "preferred_foot",
    "height",
    "club",
)


def _normalize_column_name(value):
    return re.sub(r"[^a-z0-9]+", "_", str(value).strip().lower()).strip("_")


def _load_dataframe(source, filename):
    suffix = Path(filename).suffix.lower()
    try:
        if suffix == ".csv":
            return pd.read_csv(source)
        if suffix == ".xlsx":
            return pd.read_excel(source, engine="openpyxl")
    except (OSError, ValueError, ImportError) as error:
        raise DataImportError(f"Could not read the uploaded file: {error}") from error
    raise DataImportError("Only CSV and Excel .xlsx files are supported.")


def _canonicalize_columns(frame):
    aliases = {
        _normalize_column_name(alias): field
        for field, names in COLUMN_ALIASES.items()
        for alias in names
    }
    renamed = {}
    for column in frame.columns:
        normalized = _normalize_column_name(column)
        if normalized in aliases:
            target = aliases[normalized]
            if target in renamed.values():
                raise DataImportError(
                    f"Multiple input columns map to '{target}'. Keep only one."
                )
            renamed[column] = target
    frame = frame.rename(columns=renamed)

    missing = [column for column in REQUIRED_COLUMNS if column not in frame.columns]
    if missing:
        expected = ", ".join(REQUIRED_COLUMNS)
        raise DataImportError(
            f"Missing required columns: {', '.join(missing)}. "
            f"Required columns are: {expected}."
        )
    return frame


def _clean_dataframe(frame):
    if frame.empty:
        raise DataImportError("The uploaded file contains no data rows.")

    frame = _canonicalize_columns(frame)
    frame["player"] = frame["player"].astype("string").str.strip()
    frame["opponent"] = frame["opponent"].astype("string").str.strip()
    for column in PLAYER_PROFILE_COLUMNS:
        if column not in frame:
            frame[column] = pd.NA
        if column in {"player_position", "nationality", "preferred_foot", "club"}:
            frame[column] = frame[column].astype("string").str.strip()
    if "competition" not in frame:
        frame["competition"] = pd.NA
    frame["competition"] = frame["competition"].fillna("").astype(str).str.strip()

    dates = pd.to_datetime(frame["match_date"], errors="coerce")
    invalid_rows = frame.index[
        frame["player"].isna()
        | frame["player"].eq("")
        | frame["opponent"].isna()
        | frame["opponent"].eq("")
        | dates.isna()
    ]
    if len(invalid_rows):
        row_numbers = ", ".join(str(index + 2) for index in invalid_rows[:10])
        raise DataImportError(
            "Required player, match date, or opponent values are missing or invalid "
            f"on spreadsheet row(s): {row_numbers}."
        )
    frame["match_date"] = dates.dt.date

    nulls_imputed = 0
    for column in OPTIONAL_COLUMNS:
        if column not in frame:
            frame[column] = pd.NA
        if column == "competition":
            nulls_imputed += int(frame[column].isna().sum())
            frame[column] = frame[column].fillna("")
            continue

        values = (
            frame[column]
            .astype("string")
            .str.replace("%", "", regex=False)
            .str.replace(",", "", regex=False)
        )
        numeric = pd.to_numeric(values, errors="coerce")
        nulls_imputed += int(numeric.isna().sum())
        frame[column] = numeric.fillna(0)

        if column in INTEGER_COLUMNS:
            invalid_fraction = frame[column].mod(1).ne(0)
            if invalid_fraction.any():
                row_numbers = ", ".join(
                    str(index + 2) for index in frame.index[invalid_fraction][:10]
                )
                raise DataImportError(
                    f"'{column}' must contain whole numbers (spreadsheet row(s): "
                    f"{row_numbers})."
                )
            if frame[column].lt(0).any() or frame[column].gt(65535).any():
                raise DataImportError(
                    f"'{column}' values must be between 0 and 65535."
                )

    for column, maximum in (("pass_completion", 100), ("rating", 10)):
        if frame[column].lt(0).any() or frame[column].gt(maximum).any():
            raise DataImportError(
                f"'{column}' values must be between 0 and {maximum}."
            )
    if frame["clean_sheet"].isin((0, 1)).eq(False).any():
        raise DataImportError("'clean_sheets' values must be 0 or 1.")

    return frame, nulls_imputed


def _player_defaults(row):
    def profile_text(column):
        value = row[column]
        return "" if pd.isna(value) else str(value).strip()

    position_value = profile_text("player_position").casefold()
    position_choices = {
        code.casefold(): code for code, _ in Player.POSITION_CHOICES
    }
    position_choices.update(
        {label.casefold(): code for code, label in Player.POSITION_CHOICES}
    )
    position_choices.update(
        {
            "goalkeeper": "GK",
            "defender": "CB",
            "defence": "CB",
            "defense": "CB",
            "midfielder": "CM",
            "midfield": "CM",
            "forward": "ST",
            "attacker": "ST",
            "attack": "ST",
        }
    )
    position = position_choices.get(position_value)
    foot_value = profile_text("preferred_foot").casefold()
    foot = {"left": "Left", "right": "Right"}.get(foot_value)
    birth_date = pd.to_datetime(row["date_of_birth"], errors="coerce")
    height = pd.to_numeric(row["height"], errors="coerce")
    defaults = {
        "date_of_birth": birth_date.date() if not pd.isna(birth_date) else None,
        "nationality": profile_text("nationality"),
        "position": position,
        "preferred_foot": foot,
        "height": float(height) if not pd.isna(height) else None,
        "club": profile_text("club"),
    }
    invalid = [
        key
        for key, value in defaults.items()
        if value is None or value == ""
    ]
    if defaults["height"] is not None and not 100 <= defaults["height"] <= 250:
        invalid.append("height (100–250 cm)")
    if invalid:
        raise DataImportError(
            "Auto-creating this player requires valid profile columns: "
            + ", ".join(invalid)
            + "."
        )
    return defaults


def import_performance_file(source, filename=None, create_missing_players=False):
    """Validate a CSV/XLSX file and upsert its match-performance records."""
    filename = filename or getattr(source, "name", "")
    frame = _load_dataframe(source, filename)
    frame, nulls_imputed = _clean_dataframe(frame)
    received = len(frame)

    player_names = frame["player"].str.casefold().unique().tolist()
    player_by_name = {}
    ambiguous_names = set()
    for player in Player.objects.only("pk", "name").order_by("pk"):
        normalized_name = player.name.casefold()
        if normalized_name in player_by_name:
            ambiguous_names.add(normalized_name)
        else:
            player_by_name[normalized_name] = player

    ambiguous_matches = sorted(set(player_names) & ambiguous_names)
    if ambiguous_matches:
        raise DataImportError(
            "Player names must be unique to import these rows: "
            + ", ".join(ambiguous_matches[:10])
            + "."
        )

    unknown_names = sorted(set(player_names) - set(player_by_name))
    if unknown_names and not create_missing_players:
        names = ", ".join(unknown_names[:10])
        raise DataImportError(
            f"Create player profiles before importing these names: {names}, or "
            "enable the create-missing-players option and include their profile data."
        )

    missing_player_defaults = {}
    for name in unknown_names:
        player_row = frame.loc[frame["player"].str.casefold().eq(name)].iloc[0]
        try:
            missing_player_defaults[name] = _player_defaults(player_row)
        except DataImportError as error:
            raise DataImportError(f"{name}: {error}") from error

    frame["opponent"] = frame["opponent"].astype(str).str.strip()
    frame["player_key"] = frame["player"].str.casefold()
    deduped = frame.drop_duplicates(
        subset=("player_key", "match_date", "opponent"),
        keep="first",
    )
    duplicates_skipped = received - len(deduped)
    outliers_flagged = int(deduped["minutes_played"].lt(90).sum())
    created = 0
    updated = 0
    players_created = 0

    with transaction.atomic():
        for name, defaults in missing_player_defaults.items():
            player_name = frame.loc[
                frame["player"].str.casefold().eq(name), "player"
            ].iloc[0]
            player = Player.objects.create(name=player_name, **defaults)
            player_by_name[name] = player
            players_created += 1

        deduped["player_id"] = deduped["player_key"].map(
            {name: player.pk for name, player in player_by_name.items()}
        )
        for row in deduped.to_dict(orient="records"):
            _, was_created = MatchPerformance.objects.update_or_create(
                player_id=row["player_id"],
                match_date=row["match_date"],
                opponent=row["opponent"],
                defaults={
                    "competition": row["competition"],
                    "minutes_played": int(row["minutes_played"]),
                    "goals": int(row["goals"]),
                    "assists": int(row["assists"]),
                    "shots": int(row["shots"]),
                    "key_passes": int(row["key_passes"]),
                    "tackles": int(row["tackles"]),
                    "interceptions": int(row["interceptions"]),
                    "saves": int(row["saves"]),
                    "clean_sheet": bool(row["clean_sheet"]),
                    "pass_completion": float(row["pass_completion"]),
                    "rating": float(row["rating"]),
                },
            )
            if was_created:
                created += 1
            else:
                updated += 1

    return {
        "rows_received": received,
        "rows_processed": len(deduped),
        "duplicates_skipped": duplicates_skipped,
        "nulls_imputed": nulls_imputed,
        "outliers_flagged": outliers_flagged,
        "records_created": created,
        "records_updated": updated,
        "players_created": players_created,
    }
