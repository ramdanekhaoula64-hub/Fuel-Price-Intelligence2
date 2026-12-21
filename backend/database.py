import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Generator

from sqlalchemy import (
    Boolean,
    Column,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    create_engine,
    event,
    text,
)
from sqlalchemy.orm import Session, declarative_base, sessionmaker

from backend.config import BACKUP_DIR, DATABASE_URL, DB_FILE

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args, future=True)

if DATABASE_URL.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL;")
        cursor.execute("PRAGMA foreign_keys=ON;")
        cursor.close()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
Base = declarative_base()


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# --- ORM MODELS (PostgreSQL-compatible schema) ---

class Company(Base):
    __tablename__ = "companies"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False)
    country = Column(String(120), nullable=False)
    operating_markets = Column(Text, nullable=False, default='["EUROPE","USA"]')
    preferred_currency = Column(String(10), nullable=False, default="USD")
    preferred_unit = Column(String(16), nullable=False, default="L")
    business_type = Column(String(120), nullable=False, default="Wholesale Trader")
    created_at = Column(String(40), nullable=False, default=utc_now_iso)
    updated_at = Column(String(40), nullable=False, default=utc_now_iso)


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id", ondelete="CASCADE"), nullable=False)
    email = Column(String(200), nullable=False, unique=True)
    full_name = Column(String(200), nullable=False)
    role = Column(String(50), nullable=False, default="trader")
    created_at = Column(String(40), nullable=False, default=utc_now_iso)


class CompanyFinancial(Base):
    __tablename__ = "company_financials"
    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, unique=True)
    total_capital = Column(Float, nullable=False, default=0.0)
    available_cash = Column(Float, nullable=False, default=0.0)
    committed_capital = Column(Float, nullable=False, default=0.0)
    financing_cost_pct = Column(Float, nullable=False, default=0.0)
    max_investment = Column(Float, nullable=False, default=0.0)
    target_margin_pct = Column(Float, nullable=False, default=5.0)
    max_acceptable_loss = Column(Float, nullable=False, default=0.0)
    risk_tolerance = Column(String(30), nullable=False, default="moderate")
    updated_at = Column(String(40), nullable=False, default=utc_now_iso)


class Market(Base):
    __tablename__ = "markets"
    id = Column(Integer, primary_key=True)
    code = Column(String(32), nullable=False, unique=True)
    name_en = Column(String(100), nullable=False)
    name_fr = Column(String(100), nullable=False)
    name_ar = Column(String(100), nullable=False)
    region = Column(String(100), nullable=False)


class Country(Base):
    __tablename__ = "countries"
    id = Column(Integer, primary_key=True)
    code = Column(String(8), nullable=False, unique=True)
    name_en = Column(String(120), nullable=False)
    name_fr = Column(String(120), nullable=False)
    name_ar = Column(String(120), nullable=False)
    market_code = Column(String(32), ForeignKey("markets.code"), nullable=False)
    default_currency = Column(String(10), nullable=False)


class Product(Base):
    __tablename__ = "products"
    id = Column(Integer, primary_key=True)
    code = Column(String(32), nullable=False, unique=True)
    name_en = Column(String(120), nullable=False)
    name_fr = Column(String(120), nullable=False)
    name_ar = Column(String(120), nullable=False)
    density_kg_per_l = Column(Float, nullable=False)
    liters_per_mt = Column(Float, nullable=False)


class DataSource(Base):
    __tablename__ = "data_sources"
    id = Column(Integer, primary_key=True)
    code = Column(String(50), nullable=False, unique=True)
    name = Column(String(200), nullable=False)
    region = Column(String(32), nullable=False)
    url = Column(String(400), nullable=False)
    api_type = Column(String(50), nullable=False)
    requires_key = Column(Boolean, nullable=False, default=False)
    status = Column(String(40), nullable=False, default="requires_config")
    last_checked_at = Column(String(40), nullable=True)
    last_success_at = Column(String(40), nullable=True)
    error_message = Column(Text, nullable=True)
    records_count = Column(Integer, nullable=False, default=0)


class MarketPrice(Base):
    __tablename__ = "market_prices"
    id = Column(Integer, primary_key=True)
    country_code = Column(String(8), nullable=False)
    market_code = Column(String(32), nullable=False)
    product_code = Column(String(32), nullable=False)
    price = Column(Float, nullable=False)
    currency = Column(String(10), nullable=False)
    unit = Column(String(16), nullable=False)
    price_type = Column(String(32), nullable=False)
    observation_date = Column(String(20), nullable=False)
    publication_date = Column(String(20), nullable=True)
    retrieval_date = Column(String(40), nullable=False)
    source_code = Column(String(50), nullable=False)
    source_url = Column(String(400), nullable=True)
    notes = Column(Text, nullable=True)
    is_anomaly = Column(Boolean, nullable=False, default=False)
    anomaly_score = Column(Float, nullable=True)

    __table_args__ = (
        UniqueConstraint(
            "country_code",
            "market_code",
            "product_code",
            "price_type",
            "observation_date",
            "source_code",
            name="uq_market_price_obs",
        ),
        Index("idx_market_prices_lookup", "market_code", "country_code", "product_code", "price_type", "observation_date"),
    )


class ExchangeRate(Base):
    __tablename__ = "exchange_rates"
    id = Column(Integer, primary_key=True)
    base_currency = Column(String(10), nullable=False)
    target_currency = Column(String(10), nullable=False)
    rate = Column(Float, nullable=False)
    observation_date = Column(String(20), nullable=False)
    retrieval_date = Column(String(40), nullable=False)
    source_name = Column(String(150), nullable=False)
    source_url = Column(String(400), nullable=False)

    __table_args__ = (
        UniqueConstraint("base_currency", "target_currency", "observation_date", name="uq_fx_obs"),
    )


class InventoryLot(Base):
    __tablename__ = "inventory_lots"
    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    product_code = Column(String(32), nullable=False)
    quantity = Column(Float, nullable=False)
    unit = Column(String(16), nullable=False, default="L")
    purchase_price = Column(Float, nullable=False)
    currency = Column(String(10), nullable=False, default="USD")
    purchase_date = Column(String(20), nullable=False)
    storage_location = Column(String(200), nullable=False)
    storage_cost_per_unit_month = Column(Float, nullable=False, default=0.0)
    expected_selling_price = Column(Float, nullable=True)
    availability_status = Column(String(32), nullable=False, default="available")
    delivery_constraint = Column(Text, nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(String(40), nullable=False, default=utc_now_iso)


class Supplier(Base):
    __tablename__ = "suppliers"
    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(200), nullable=False)
    country = Column(String(120), nullable=False)
    product_code = Column(String(32), nullable=False)
    available_quantity = Column(Float, nullable=False)
    unit = Column(String(16), nullable=False, default="L")
    offer_price = Column(Float, nullable=False)
    currency = Column(String(10), nullable=False, default="USD")
    delivery_location = Column(String(200), nullable=False)
    delivery_date = Column(String(20), nullable=True)
    payment_conditions = Column(String(200), nullable=True)
    offer_validity = Column(String(20), nullable=True)
    status = Column(String(32), nullable=False, default="active")
    created_at = Column(String(40), nullable=False, default=utc_now_iso)


class Buyer(Base):
    __tablename__ = "buyers"
    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(200), nullable=False)
    country = Column(String(120), nullable=False)
    product_code = Column(String(32), nullable=False)
    required_quantity = Column(Float, nullable=False)
    unit = Column(String(16), nullable=False, default="L")
    offered_price = Column(Float, nullable=False)
    currency = Column(String(10), nullable=False, default="USD")
    delivery_location = Column(String(200), nullable=False)
    required_delivery_date = Column(String(20), nullable=True)
    payment_conditions = Column(String(200), nullable=True)
    offer_validity = Column(String(20), nullable=True)
    status = Column(String(32), nullable=False, default="active")
    created_at = Column(String(40), nullable=False, default=utc_now_iso)


class Contract(Base):
    __tablename__ = "contracts"
    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    contract_type = Column(String(20), nullable=False)
    counterparty_name = Column(String(200), nullable=False)
    product_code = Column(String(32), nullable=False)
    quantity = Column(Float, nullable=False)
    unit = Column(String(16), nullable=False, default="L")
    contract_price = Column(Float, nullable=False)
    currency = Column(String(10), nullable=False, default="USD")
    contract_date = Column(String(20), nullable=False)
    delivery_deadline = Column(String(20), nullable=True)
    payment_deadline = Column(String(20), nullable=True)
    status = Column(String(32), nullable=False, default="active")
    penalties = Column(Text, nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(String(40), nullable=False, default=utc_now_iso)


class OperationalCost(Base):
    __tablename__ = "operational_costs"
    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id", ondelete="CASCADE"), nullable=False)
    product_code = Column(String(32), nullable=False)
    transportation = Column(Float, nullable=False, default=0.0)
    insurance = Column(Float, nullable=False, default=0.0)
    storage = Column(Float, nullable=False, default=0.0)
    customs_duties = Column(Float, nullable=False, default=0.0)
    taxes = Column(Float, nullable=False, default=0.0)
    financing = Column(Float, nullable=False, default=0.0)
    loading_unloading = Column(Float, nullable=False, default=0.0)
    other_costs = Column(Float, nullable=False, default=0.0)
    currency = Column(String(10), nullable=False, default="USD")
    unit = Column(String(16), nullable=False, default="L")
    notes = Column(Text, nullable=True)
    updated_at = Column(String(40), nullable=False, default=utc_now_iso)

    __table_args__ = (
        UniqueConstraint("company_id", "product_code", name="uq_company_op_cost"),
    )


class ForecastRun(Base):
    __tablename__ = "forecast_runs"
    id = Column(Integer, primary_key=True)
    market_code = Column(String(32), nullable=False)
    country_code = Column(String(8), nullable=False)
    product_code = Column(String(32), nullable=False)
    price_type = Column(String(32), nullable=False)
    target_currency = Column(String(10), nullable=False)
    target_unit = Column(String(16), nullable=False)
    selected_model = Column(String(100), nullable=False)
    selection_reason = Column(Text, nullable=False)
    data_frequency = Column(String(32), nullable=False)
    observations_used = Column(Integer, nullable=False)
    horizon_days = Column(Integer, nullable=False)
    mae = Column(Float, nullable=True)
    rmse = Column(Float, nullable=True)
    mape = Column(Float, nullable=True)
    model_metrics_json = Column(Text, nullable=False)
    created_at = Column(String(40), nullable=False, default=utc_now_iso)


class ForecastValue(Base):
    __tablename__ = "forecast_values"
    id = Column(Integer, primary_key=True)
    run_id = Column(Integer, ForeignKey("forecast_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    forecast_date = Column(String(20), nullable=False)
    predicted_price = Column(Float, nullable=False)
    lower_bound = Column(Float, nullable=False)
    upper_bound = Column(Float, nullable=False)
    scenario_type = Column(String(20), nullable=False)


class ScenarioRecord(Base):
    __tablename__ = "scenarios"
    id = Column(Integer, primary_key=True)
    run_id = Column(Integer, ForeignKey("forecast_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    scenario_type = Column(String(20), nullable=False)
    expected_min_price = Column(Float, nullable=False)
    expected_max_price = Column(Float, nullable=False)
    pct_change = Column(Float, nullable=False)
    market_impact = Column(Text, nullable=False)
    potential_benefit = Column(Text, nullable=False)
    potential_risk = Column(Text, nullable=False)
    invalidation_conditions = Column(Text, nullable=False)


class RecommendationRecord(Base):
    __tablename__ = "recommendations"
    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    market_code = Column(String(32), nullable=False)
    country_code = Column(String(8), nullable=False)
    product_code = Column(String(32), nullable=False)
    action = Column(String(30), nullable=False)
    suggested_quantity = Column(Float, nullable=False)
    unit = Column(String(16), nullable=False)
    time_window = Column(String(120), nullable=False)
    est_purchase_cost = Column(Float, nullable=False)
    est_selling_revenue = Column(Float, nullable=False)
    est_net_profit = Column(Float, nullable=False)
    confidence_level = Column(String(30), nullable=False)
    reasons_json = Column(Text, nullable=False)
    risks_json = Column(Text, nullable=False)
    invalidation_conditions_json = Column(Text, nullable=False)
    alternatives_json = Column(Text, nullable=False)
    created_at = Column(String(40), nullable=False, default=utc_now_iso)


class RiskAssessmentRecord(Base):
    __tablename__ = "risk_assessments"
    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    category = Column(String(100), nullable=False)
    severity = Column(String(20), nullable=False)
    affected_entity = Column(String(200), nullable=False)
    financial_impact = Column(Float, nullable=True)
    explanation = Column(Text, nullable=False)
    mitigation = Column(Text, nullable=False)
    metric_value = Column(String(200), nullable=True)
    created_at = Column(String(40), nullable=False, default=utc_now_iso)


class Notification(Base):
    __tablename__ = "notifications"
    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, nullable=False, default=0, index=True)
    title_key = Column(String(80), nullable=False)
    title = Column(String(250), nullable=False)
    description = Column(Text, nullable=False)
    category = Column(String(40), nullable=False)
    severity = Column(String(20), nullable=False)
    related_entity_type = Column(String(60), nullable=True)
    related_entity_id = Column(String(120), nullable=True)
    related_page = Column(String(40), nullable=True)
    recommended_action = Column(Text, nullable=True)
    is_read = Column(Boolean, nullable=False, default=False)
    event_hash = Column(String(180), nullable=True, unique=True)
    created_at = Column(String(40), nullable=False, default=utc_now_iso)


class UserSetting(Base):
    __tablename__ = "user_settings"
    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, nullable=False, default=0, unique=True)
    language = Column(String(10), nullable=False, default="en")
    preferred_currency = Column(String(10), nullable=False, default="USD")
    preferred_unit = Column(String(16), nullable=False, default="L")
    default_market = Column(String(32), nullable=False, default="USA")
    custom_feed_url = Column(String(400), nullable=True)
    forecast_horizon_days = Column(Integer, nullable=False, default=30)
    alert_price_spike_pct = Column(Float, nullable=False, default=4.0)
    alert_volatility_z = Column(Float, nullable=False, default=2.2)
    alert_min_cash = Column(Float, nullable=False, default=25000.0)
    alert_contract_days = Column(Integer, nullable=False, default=7)
    disabled_notification_categories = Column(Text, nullable=False, default="[]")
    auto_refresh_minutes = Column(Integer, nullable=False, default=60)
    updated_at = Column(String(40), nullable=False, default=utc_now_iso)


class UploadedFile(Base):
    __tablename__ = "uploaded_files"
    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, nullable=False, default=0)
    filename = Column(String(250), nullable=False)
    file_type = Column(String(32), nullable=False)
    size_bytes = Column(Integer, nullable=False)
    uploaded_at = Column(String(40), nullable=False, default=utc_now_iso)


class ImportHistory(Base):
    __tablename__ = "import_history"
    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, nullable=False, default=0)
    filename = Column(String(250), nullable=False)
    target_table = Column(String(60), nullable=False)
    total_rows = Column(Integer, nullable=False)
    imported_rows = Column(Integer, nullable=False)
    error_rows = Column(Integer, nullable=False)
    status = Column(String(30), nullable=False)
    details_json = Column(Text, nullable=True)
    created_at = Column(String(40), nullable=False, default=utc_now_iso)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        _seed_reference_catalogs(db)
        db.commit()
    finally:
        db.close()


def _seed_reference_catalogs(db: Session) -> None:
    markets = [
        ("EUROPE", "Europe", "Europe", "أوروبا", "Europe"),
        ("USA", "United States", "États-Unis", "الولايات المتحدة", "North America"),
        ("AFRICA", "Africa", "Afrique", "أفريقيا", "Africa"),
    ]
    for code, en, fr, ar, region in markets:
        if not db.query(Market).filter(Market.code == code).first():
            db.add(Market(code=code, name_en=en, name_fr=fr, name_ar=ar, region=region))

    products = [
        ("gasoline", "Gasoline / Petrol", "Essence / Sans-Plomb", "البنزين", 0.745, 1342.28),
        ("diesel", "Diesel / Gas Oil", "Gazole / Diesel", "الديزل / السولار", 0.835, 1197.60),
    ]
    for code, en, fr, ar, dens, lmt in products:
        if not db.query(Product).filter(Product.code == code).first():
            db.add(Product(code=code, name_en=en, name_fr=fr, name_ar=ar, density_kg_per_l=dens, liters_per_mt=lmt))

    db.flush()

    countries = [
        ("US", "United States", "États-Unis", "الولايات المتحدة", "USA", "USD"),
        ("FR", "France", "France", "فرنسا", "EUROPE", "EUR"),
        ("DE", "Germany", "Allemagne", "ألمانيا", "EUROPE", "EUR"),
        ("IT", "Italy", "Italie", "إيطاليا", "EUROPE", "EUR"),
        ("ES", "Spain", "Espagne", "إسبانيا", "EUROPE", "EUR"),
        ("NL", "Netherlands", "Pays-Bas", "هولندا", "EUROPE", "EUR"),
        ("BE", "Belgium", "Belgique", "بلجيكا", "EUROPE", "EUR"),
        ("PL", "Poland", "Pologne", "بولندا", "EUROPE", "PLN"),
        ("PT", "Portugal", "Portugal", "البرتغال", "EUROPE", "EUR"),
        ("AT", "Austria", "Autriche", "النمسا", "EUROPE", "EUR"),
        ("SE", "Sweden", "Suède", "السويد", "EUROPE", "SEK"),
        ("MA", "Morocco", "Maroc", "المغرب", "AFRICA", "MAD"),
        ("EG", "Egypt", "Égypte", "مصر", "AFRICA", "EGP"),
        ("NG", "Nigeria", "Nigeria", "نيجيريا", "AFRICA", "NGN"),
        ("ZA", "South Africa", "Afrique du Sud", "جنوب أفريقيا", "AFRICA", "ZAR"),
        ("KE", "Kenya", "Kenya", "كينيا", "AFRICA", "KES"),
        ("DZ", "Algeria", "Algérie", "الجزائر", "AFRICA", "DZD"),
        ("TN", "Tunisia", "Tunisie", "تونس", "AFRICA", "TND"),
        ("GH", "Ghana", "Ghana", "غانا", "AFRICA", "GHS"),
        ("SN", "Senegal", "Sénégal", "السنغال", "AFRICA", "XOF"),
    ]
    for code, en, fr, ar, mkt, cur in countries:
        if not db.query(Country).filter(Country.code == code).first():
            db.add(Country(code=code, name_en=en, name_fr=fr, name_ar=ar, market_code=mkt, default_currency=cur))

    sources = [
        (
            "EIA_API",
            "U.S. Energy Information Administration (EIA) Open Data v2",
            "USA",
            "https://api.eia.gov/v2/",
            "rest_json",
            True,
            "requires_config",
            "Ready to fetch via EIA Open Data API v2. Configure EIA_API_KEY in the local .env file for higher rate limits.",
        ),
        (
            "EC_WOB",
            "European Commission Weekly Oil Bulletin",
            "EUROPE",
            "https://energy.ec.europa.eu/data-and-analysis/weekly-oil-bulletin_en",
            "xlsx_official",
            False,
            "requires_config",
            "Official EU member-state weekly retail and ex-tax prices (.xlsx). Click Sync to retrieve latest bulletin.",
        ),
        (
            "OPEN_FX",
            "ExchangeRate-API (USD base)",
            "GLOBAL",
            "https://open.er-api.com/v6/latest/USD",
            "rest_json",
            False,
            "requires_config",
            "Live daily currency exchange rates for USD, EUR, MAD, NGN, ZAR, KES, EGP, and African currencies.",
        ),
        (
            "AFRICA_LOCAL",
            "Africa National Authorities & Local CSV/Excel Datasets",
            "AFRICA",
            "local://csv-excel-import",
            "file_upload",
            False,
            "manual_only",
            "Official standardized open JSON APIs are unavailable across African markets; upload verified CSV/Excel datasets from national petroleum agencies or suppliers.",
        ),
        (
            "ARGUS_MEDIA",
            "Argus Media Commercial Feed",
            "GLOBAL",
            "https://www.argusmedia.com/",
            "licensed_api",
            True,
            "requires_config",
            "Commercial subscription & licensed API credentials required. Not connected.",
        ),
        (
            "SP_GLOBAL",
            "S&P Global Commodity Insights (Platts)",
            "GLOBAL",
            "https://www.spglobal.com/commodityinsights/",
            "licensed_api",
            True,
            "requires_config",
            "Commercial subscription & licensed API credentials required. Not connected.",
        ),
    ]
    for code, name, region, url, api_type, req_key, status, err_msg in sources:
        source = db.query(DataSource).filter(DataSource.code == code).first()
        if source is None:
            db.add(
                DataSource(
                    code=code,
                    name=name,
                    region=region,
                    url=url,
                    api_type=api_type,
                    requires_key=req_key,
                    status=status,
                    error_message=err_msg,
                )
            )
        else:
            # Keep source attribution accurate when an existing local database is reused.
            source.name = name
            source.url = url
            source.api_type = api_type
            source.requires_key = req_key

    if not db.query(UserSetting).filter(UserSetting.company_id == 0).first():
        db.add(UserSetting(company_id=0, language="en", preferred_currency="USD", preferred_unit="L", default_market="USA"))


def create_database_backup() -> dict:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    if DATABASE_URL.startswith("sqlite"):
        with engine.connect() as conn:
            conn.execute(text("PRAGMA wal_checkpoint(TRUNCATE);"))
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H-%M-%SZ")
    filename = f"fuel_intelligence_backup_{ts}.db"
    target = BACKUP_DIR / filename
    if DB_FILE.exists():
        shutil.copy2(DB_FILE, target)
    return {
        "filename": filename,
        "sizeBytes": target.stat().st_size if target.exists() else 0,
        "createdAt": utc_now_iso(),
    }


def list_database_backups() -> list[dict]:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    files = sorted(BACKUP_DIR.glob("*.db"), key=lambda p: p.stat().st_mtime, reverse=True)
    return [
        {
            "filename": p.name,
            "sizeBytes": p.stat().st_size,
            "createdAt": datetime.fromtimestamp(p.stat().st_mtime, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        for p in files
    ]
