"""Django management command to build and verify TEDMind ML artifacts."""

import sys
from pathlib import Path
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Prepare and validate TEDMind feature CSV, TF-IDF matrices, embeddings, and manifest."

    def add_arguments(self, parser):
        parser.add_argument("--force", action="store_true", help="Force rebuild of all artifacts.")
        parser.add_argument("--skip-embeddings", action="store_true", help="Skip generating dense embeddings.")

    def handle(self, *args, **options):
        project_root = Path(__file__).resolve().parents[5]
        scripts_dir = project_root / "scripts"
        if str(scripts_dir) not in sys.path:
            sys.path.insert(0, str(scripts_dir))
        try:
            from prepare_artifacts import prepare_all_artifacts
            summary = prepare_all_artifacts(
                force=options["force"],
                skip_embeddings=options["skip_embeddings"],
            )
            self.stdout.write(
                self.style.SUCCESS(
                    f"TEDMind artifacts ready: {summary['records']} talks | "
                    f"fingerprint={summary['dataset_fingerprint']} | "
                    f"tfidf={summary['tfidf_shape']} | embeddings={summary['embeddings_shape']}"
                )
            )
        except Exception as exc:
            raise CommandError(f"Failed to prepare artifacts: {exc}") from exc
