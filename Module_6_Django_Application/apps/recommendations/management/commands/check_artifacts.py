"""Django management command to verify TEDMind ML artifact readiness and alignment."""

import json
import sys
from pathlib import Path
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Verify TEDMind dataset, TF-IDF, embedding, and talk-ID alignment readiness."

    def add_arguments(self, parser):
        parser.add_argument("--skip-embeddings", action="store_true", help="Do not require semantic embeddings.")

    def handle(self, *args, **options):
        project_root = Path(__file__).resolve().parents[5]
        scripts_dir = project_root / "scripts"
        if str(scripts_dir) not in sys.path:
            sys.path.insert(0, str(scripts_dir))
        try:
            from verify_artifacts import verify_artifacts_ready
            status = verify_artifacts_ready(require_embeddings=not options["skip_embeddings"])
            self.stdout.write(self.style.SUCCESS(json.dumps(status)))
        except Exception as exc:
            raise CommandError(f"Artifact readiness check failed: {exc}") from exc
