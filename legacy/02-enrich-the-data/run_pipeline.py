import argparse
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
SCRIPTS_DIR = BASE_DIR / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import filter_major_cities_30km_min3km
import match_enrichment


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--refresh",
        action="store_true",
        help="Refetch raw enrichment datasets from the API instead of reusing cached JSON files.",
    )
    args = parser.parse_args()

    filter_major_cities_30km_min3km.main()
    match_enrichment.main(refresh=args.refresh)


if __name__ == "__main__":
    main()
