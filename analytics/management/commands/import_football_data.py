from django.core.management.base import BaseCommand, CommandError

from analytics.services import DataImportError, import_performance_file


class Command(BaseCommand):
    help = "Import match-performance records from a CSV or Excel .xlsx file."

    def add_arguments(self, parser):
        parser.add_argument("file_path", help="Path to a .csv or .xlsx file")

    def handle(self, *args, **options):
        file_path = options["file_path"]
        try:
            with open(file_path, "rb") as source:
                summary = import_performance_file(source, filename=file_path)
        except OSError as error:
            raise CommandError(f"Could not open '{file_path}': {error}") from error
        except DataImportError as error:
            raise CommandError(str(error)) from error

        self.stdout.write(self.style.SUCCESS("Import completed"))
        for label, key in (
            ("Rows received", "rows_received"),
            ("Rows processed", "rows_processed"),
            ("Duplicate rows skipped", "duplicates_skipped"),
            ("Null values imputed", "nulls_imputed"),
            ("Low-minute rows flagged (< 90)", "outliers_flagged"),
            ("Records created", "records_created"),
            ("Records updated", "records_updated"),
        ):
            self.stdout.write(f"{label}: {summary[key]}")
