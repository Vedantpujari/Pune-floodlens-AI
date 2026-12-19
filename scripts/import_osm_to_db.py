"""CLI script to import real OpenStreetMap Wakad GeoJSON files into the configured database."""

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.services.osm_importer import import_wakad_assets, import_wakad_roads  # noqa: E402


def main() -> None:
    settings = get_settings()
    roads_file = settings.data_dir / "wakad_roads.geojson"
    assets_file = settings.data_dir / "wakad_assets.geojson"

    with SessionLocal() as db:
        roads_res = import_wakad_roads(db, roads_file)
        assets_res = import_wakad_assets(db, assets_file)

    print("Wakad Roads Import:", roads_res)
    print("Wakad Assets Import:", assets_res)


if __name__ == "__main__":
    main()
