"""Entry point for the polite Books to Scrape pipeline."""

from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT / "cache"
OUTPUT_DIR = ROOT / "output"


def main() -> None:
    """Pipeline stages are added here one at a time."""
    CACHE_DIR.mkdir(exist_ok=True)
    OUTPUT_DIR.mkdir(exist_ok=True)
    print("BE-05 polite scraper: staged pipeline")


if __name__ == "__main__":
    main()
