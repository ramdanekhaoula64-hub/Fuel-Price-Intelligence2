import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

DATA_DIR = BASE_DIR / "data"
BACKUP_DIR = DATA_DIR / "backups"
FRONTEND_DIR = BASE_DIR / "frontend"

DATA_DIR.mkdir(parents=True, exist_ok=True)
BACKUP_DIR.mkdir(parents=True, exist_ok=True)

DB_FILE = DATA_DIR / "fuel_intelligence.db"
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{DB_FILE}")

EIA_API_KEY_ENV = os.getenv("EIA_API_KEY", "").strip()

LITERS_PER_GALLON = 3.785411784

# Product-specific physical densities (never one universal factor for all fuels)
PRODUCT_DENSITIES = {
    "gasoline": {"density_kg_per_l": 0.745, "liters_per_mt": 1342.28},
    "diesel": {"density_kg_per_l": 0.835, "liters_per_mt": 1197.60},
}

SUPPORTED_EU_COUNTRIES = {"FR", "DE", "IT", "ES", "NL", "BE", "PL", "PT", "AT", "SE"}
