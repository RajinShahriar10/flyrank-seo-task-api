import os
import sys
from pathlib import Path

import pytest

# The Inngest SDK refuses to serve without a signing key unless dev mode is on.
os.environ.setdefault("INNGEST_DEV", "1")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src import db, paths, seed  # noqa: E402


@pytest.fixture(autouse=True)
def isolated_db(monkeypatch, tmp_path):
    """Every test gets its own database and reports directory."""
    monkeypatch.setattr(paths, "DB_PATH", tmp_path / "report.db")
    monkeypatch.setattr(paths, "REPORTS_DIR", tmp_path / "reports")
    paths.REPORTS_DIR.mkdir()
    db.init_db()
    seed.seed(200)
    yield


@pytest.fixture
def fake_pdf(monkeypatch):
    """Skip Chromium in API tests; PDF rendering has its own test."""

    async def fake_render(html: str, output_path: Path) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(b"%PDF-1.4\n% fake test report\n")
        return output_path

    monkeypatch.setattr("src.pipeline.render_pdf", fake_render)
