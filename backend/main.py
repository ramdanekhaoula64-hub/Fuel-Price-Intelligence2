import json
import threading
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Response, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.analysis.market_analysis import (
    build_monitor_plotly_charts,
    get_latest_fx_map,
    query_normalized_market_prices,
    run_market_intelligence,
)
from backend.collectors.spreadsheet_importer import (
    commit_validated_import,
    parse_uploaded_file,
    validate_import_rows,
)
from backend.config import BACKUP_DIR, EIA_API_KEY_ENV, FRONTEND_DIR
from backend.database import (
    Buyer,
    Company,
    CompanyFinancial,
    Contract,
    Country,
    DataSource,
    ImportHistory,
    InventoryLot,
    Market,
    MarketPrice,
    Notification,
    OperationalCost,
    Product,
    Supplier,
    UserSetting,
    create_database_backup,
    get_db,
    init_db,
    list_database_backups,
    utc_now_iso,
)
from backend.decisions.decision_engine import generate_trading_decisions
from backend.finance.financial_engine import analyze_company_financials
from backend.forecasting.forecast_engine import run_forecast_engine
from backend.notifications.notification_engine import evaluate_deterministic_notifications
from backend.risk.risk_engine import evaluate_company_risks
from backend.services.report_exporter import (
    export_report_csv,
    export_report_excel,
    export_report_pdf,
    gather_report_data,
)
from backend.services.sync_service import get_sync_state, restart_scheduler, run_full_market_sync


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    restart_scheduler()
    # Non-blocking initial official market sync if database has no market prices yet
    from backend.database import SessionLocal

    db = SessionLocal()
    try:
        cnt = db.query(MarketPrice).count()
    finally:
        db.close()

    if cnt == 0:
        t = threading.Thread(target=run_full_market_sync, args=(0,), daemon=True)
        t.start()

    yield


app = FastAPI(title="Fuel Price Intelligence API", version="1.0.0", lifespan=lifespan)


@app.get("/api/health")
def api_health():
    return {"status": "ok", "application": "Fuel Price Intelligence", "backend": "Python / FastAPI"}


# --- Pydantic Schemas ---

class SyncRequest(BaseModel):
    companyId: int = 0


class ForecastRequest(BaseModel):
    market: str = "USA"
    country: str = "US"
    product: str = "gasoline"
    priceType: str = "retail"
    currency: str = "USD"
    unit: str = "L"
    horizonDays: int = 30


class CompanyPayload(BaseModel):
    name: str
    country: str
    operating_markets: list[str] = ["EUROPE", "USA"]
    preferred_currency: str = "USD"
    preferred_unit: str = "L"
    business_type: str = "Wholesale Trader"
    financials: Optional[dict] = None


class ImportCommitPayload(BaseModel):
    filename: str
    targetTable: str
    validRows: list[dict]
    companyId: int = 0
    errorCount: int = 0


class NotificationMarkPayload(BaseModel):
    id: Optional[int] = None
    all: bool = False


class SettingsUpdatePayload(BaseModel):
    language: Optional[str] = None
    preferred_currency: Optional[str] = None
    preferred_unit: Optional[str] = None
    default_market: Optional[str] = None
    forecast_horizon_days: Optional[int] = None
    alert_price_spike_pct: Optional[float] = None
    alert_volatility_z: Optional[float] = None
    alert_min_cash: Optional[float] = None
    alert_contract_days: Optional[int] = None
    disabled_notification_categories: Optional[list[str]] = None
    auto_refresh_minutes: Optional[int] = None


# --- Core Endpoints ---

@app.get("/api/bootstrap")
def api_bootstrap(db: Session = Depends(get_db)):
    markets = [
        {"id": m.id, "code": m.code, "name_en": m.name_en, "name_fr": m.name_fr, "name_ar": m.name_ar, "region": m.region}
        for m in db.query(Market).order_by(Market.id).all()
    ]
    countries = [
        {
            "id": c.id,
            "code": c.code,
            "name_en": c.name_en,
            "name_fr": c.name_fr,
            "name_ar": c.name_ar,
            "market_code": c.market_code,
            "default_currency": c.default_currency,
        }
        for c in db.query(Country).order_by(Country.market_code, Country.name_en).all()
    ]
    products = [
        {
            "id": p.id,
            "code": p.code,
            "name_en": p.name_en,
            "name_fr": p.name_fr,
            "name_ar": p.name_ar,
            "density_kg_per_l": p.density_kg_per_l,
            "liters_per_mt": p.liters_per_mt,
        }
        for p in db.query(Product).order_by(Product.id).all()
    ]
    sources = [
        {
            "id": s.id,
            "code": s.code,
            "name": s.name,
            "region": s.region,
            "url": s.url,
            "api_type": s.api_type,
            "requires_key": bool(s.requires_key),
            "status": s.status,
            "last_checked_at": s.last_checked_at,
            "last_success_at": s.last_success_at,
            "error_message": s.error_message,
            "records_count": s.records_count,
        }
        for s in db.query(DataSource).order_by(DataSource.id).all()
    ]
    companies = []
    for c in db.query(Company).order_by(Company.id.desc()).all():
        try:
            om = json.loads(c.operating_markets or "[]")
        except Exception:
            om = ["EUROPE", "USA"]
        companies.append(
            {
                "id": c.id,
                "name": c.name,
                "country": c.country,
                "operating_markets": om,
                "preferred_currency": c.preferred_currency,
                "preferred_unit": c.preferred_unit,
                "business_type": c.business_type,
            }
        )

    s_row = db.query(UserSetting).filter(UserSetting.company_id == 0).first()
    unread = db.query(Notification).filter(Notification.is_read == False).count()  # noqa: E712
    sync_state = get_sync_state()

    try:
        dis_cats = json.loads(s_row.disabled_notification_categories or "[]") if s_row else []
    except Exception:
        dis_cats = []

    return {
        "markets": markets,
        "countries": countries,
        "products": products,
        "dataSources": sources,
        "companies": companies,
        "fxRates": get_latest_fx_map(db),
        "unreadNotifications": unread,
        "lastSyncCheckAt": sync_state["lastSyncCheckAt"],
        "syncInProgress": sync_state["syncInProgress"],
        "settings": {
            "language": s_row.language if s_row else "en",
            "preferred_currency": s_row.preferred_currency if s_row else "USD",
            "preferred_unit": s_row.preferred_unit if s_row else "L",
            "default_market": s_row.default_market if s_row else "USA",
            "forecast_horizon_days": s_row.forecast_horizon_days if s_row else 30,
            "alert_price_spike_pct": s_row.alert_price_spike_pct if s_row else 4.0,
            "alert_volatility_z": s_row.alert_volatility_z if s_row else 2.2,
            "alert_min_cash": s_row.alert_min_cash if s_row else 25000.0,
            "alert_contract_days": s_row.alert_contract_days if s_row else 7,
            "disabled_notification_categories": dis_cats,
            "auto_refresh_minutes": s_row.auto_refresh_minutes if s_row else 60,
            "has_eia_api_key": bool(EIA_API_KEY_ENV),
            "eia_key_source": "environment" if EIA_API_KEY_ENV else "demo_key",
        },
    }


@app.post("/api/sync")
def api_sync(payload: SyncRequest, db: Session = Depends(get_db)):
    outcome = run_full_market_sync(payload.companyId)
    sources = [
        {
            "id": s.id,
            "code": s.code,
            "name": s.name,
            "region": s.region,
            "status": s.status,
            "last_checked_at": s.last_checked_at,
            "last_success_at": s.last_success_at,
            "error_message": s.error_message,
            "records_count": s.records_count,
        }
        for s in db.query(DataSource).order_by(DataSource.id).all()
    ]
    return {**outcome, "dataSources": sources}


@app.get("/api/market-prices")
def api_market_prices(
    markets: Optional[str] = Query(None),
    countries: Optional[str] = Query(None),
    products: Optional[str] = Query(None),
    priceTypes: Optional[str] = Query(None),
    currency: str = Query("USD"),
    unit: str = Query("L"),
    db: Session = Depends(get_db),
):
    mkt_list = [x for x in (markets or "").split(",") if x] or None
    cnt_list = [x for x in (countries or "").split(",") if x] or None
    prod_list = [x for x in (products or "").split(",") if x] or None
    pt_list = [x for x in (priceTypes or "").split(",") if x] or None

    res = query_normalized_market_prices(
        db,
        markets=mkt_list,
        countries=cnt_list,
        products=prod_list,
        price_types=pt_list,
        target_currency=currency.upper(),
        target_unit=unit,
    )
    obs = res["observations"]

    latest_map: dict[str, dict] = {}
    for o in obs:
        key = f"{o['country_code']}_{o['product_code']}_{o['price_type']}_{o['source_code']}"
        prev = latest_map.get(key)
        pct_change = (
            round(((o["normalized_price"] - prev["normalized_price"]) / prev["normalized_price"]) * 100.0, 2)
            if prev and prev["normalized_price"] > 0
            else 0.0
        )
        latest_map[key] = {**o, "prev_price": prev["normalized_price"] if prev else None, "pct_change": pct_change}

    latest_snapshots = list(latest_map.values())
    plotly_charts = build_monitor_plotly_charts(obs, latest_snapshots, currency.upper(), unit)

    return {
        "observations": obs[-250:],
        "latestSnapshots": latest_snapshots,
        "context": res["context"],
        **plotly_charts,
    }


@app.get("/api/market-intelligence")
def api_market_intelligence(
    market: str = Query("USA"),
    country: str = Query("US"),
    product: str = Query("gasoline"),
    priceType: str = Query("retail"),
    compareMarket: str = Query("EUROPE"),
    compareCountry: str = Query("FR"),
    comparePriceType: str = Query("retail"),
    currency: str = Query("USD"),
    unit: str = Query("L"),
    db: Session = Depends(get_db),
):
    return run_market_intelligence(
        db,
        market.upper(),
        country.upper(),
        product.lower(),
        priceType.lower(),
        compareMarket.upper(),
        compareCountry.upper(),
        comparePriceType.lower(),
        currency.upper(),
        unit,
    )


@app.post("/api/forecast")
def api_forecast(payload: ForecastRequest, db: Session = Depends(get_db)):
    return run_forecast_engine(
        db,
        payload.market.upper(),
        payload.country.upper(),
        payload.product.lower(),
        payload.priceType.lower(),
        payload.currency.upper(),
        payload.unit,
        min(90, max(7, payload.horizonDays)),
    )


# --- Company & Trader Profile CRUD ---

@app.get("/api/company/{company_id}")
def api_get_company(company_id: int, db: Session = Depends(get_db)):
    c = db.query(Company).filter(Company.id == company_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Company profile not found")

    fin = db.query(CompanyFinancial).filter(CompanyFinancial.company_id == company_id).first()
    inv = db.query(InventoryLot).filter(InventoryLot.company_id == company_id).order_by(InventoryLot.id.desc()).all()
    sups = db.query(Supplier).filter(Supplier.company_id == company_id).order_by(Supplier.id.desc()).all()
    buys = db.query(Buyer).filter(Buyer.company_id == company_id).order_by(Buyer.id.desc()).all()
    cons = db.query(Contract).filter(Contract.company_id == company_id).order_by(Contract.id.desc()).all()
    ops = db.query(OperationalCost).filter(OperationalCost.company_id == company_id).all()
    imps = db.query(ImportHistory).filter(ImportHistory.company_id == company_id).order_by(ImportHistory.id.desc()).limit(20).all()

    return {
        "company": {
            "id": c.id,
            "name": c.name,
            "country": c.country,
            "operating_markets": json.loads(c.operating_markets or "[]"),
            "preferred_currency": c.preferred_currency,
            "preferred_unit": c.preferred_unit,
            "business_type": c.business_type,
        },
        "financials": {
            "total_capital": fin.total_capital,
            "available_cash": fin.available_cash,
            "committed_capital": fin.committed_capital,
            "financing_cost_pct": fin.financing_cost_pct,
            "max_investment": fin.max_investment,
            "target_margin_pct": fin.target_margin_pct,
            "max_acceptable_loss": fin.max_acceptable_loss,
            "risk_tolerance": fin.risk_tolerance,
        }
        if fin
        else None,
        "inventory": [
            {
                "id": x.id,
                "product_code": x.product_code,
                "quantity": x.quantity,
                "unit": x.unit,
                "purchase_price": x.purchase_price,
                "currency": x.currency,
                "purchase_date": x.purchase_date,
                "storage_location": x.storage_location,
                "storage_cost_per_unit_month": x.storage_cost_per_unit_month,
                "expected_selling_price": x.expected_selling_price,
                "availability_status": x.availability_status,
            }
            for x in inv
        ],
        "suppliers": [
            {
                "id": x.id,
                "name": x.name,
                "country": x.country,
                "product_code": x.product_code,
                "available_quantity": x.available_quantity,
                "unit": x.unit,
                "offer_price": x.offer_price,
                "currency": x.currency,
                "delivery_location": x.delivery_location,
                "offer_validity": x.offer_validity,
            }
            for x in sups
        ],
        "buyers": [
            {
                "id": x.id,
                "name": x.name,
                "country": x.country,
                "product_code": x.product_code,
                "required_quantity": x.required_quantity,
                "unit": x.unit,
                "offered_price": x.offered_price,
                "currency": x.currency,
                "delivery_location": x.delivery_location,
                "offer_validity": x.offer_validity,
            }
            for x in buys
        ],
        "contracts": [
            {
                "id": x.id,
                "contract_type": x.contract_type,
                "counterparty_name": x.counterparty_name,
                "product_code": x.product_code,
                "quantity": x.quantity,
                "unit": x.unit,
                "contract_price": x.contract_price,
                "currency": x.currency,
                "contract_date": x.contract_date,
                "delivery_deadline": x.delivery_deadline,
                "status": x.status,
            }
            for x in cons
        ],
        "operationalCosts": [
            {
                "product_code": x.product_code,
                "transportation": x.transportation,
                "insurance": x.insurance,
                "storage": x.storage,
                "customs_duties": x.customs_duties,
                "taxes": x.taxes,
                "financing": x.financing,
                "loading_unloading": x.loading_unloading,
                "other_costs": x.other_costs,
                "currency": x.currency,
                "unit": x.unit,
            }
            for x in ops
        ],
        "importHistory": [
            {
                "id": x.id,
                "filename": x.filename,
                "target_table": x.target_table,
                "imported_rows": x.imported_rows,
                "error_rows": x.error_rows,
                "status": x.status,
                "created_at": x.created_at,
            }
            for x in imps
        ],
    }


@app.post("/api/company")
def api_create_company(payload: CompanyPayload, db: Session = Depends(get_db)):
    if not payload.name.strip() or not payload.country.strip():
        raise HTTPException(status_code=400, detail="Company name and country are required.")
    c = Company(
        name=payload.name.strip(),
        country=payload.country.strip(),
        operating_markets=json.dumps(payload.operating_markets),
        preferred_currency=payload.preferred_currency.upper(),
        preferred_unit=payload.preferred_unit,
        business_type=payload.business_type,
    )
    db.add(c)
    db.flush()

    fin = payload.financials or {}
    db.add(
        CompanyFinancial(
            company_id=c.id,
            total_capital=float(fin.get("total_capital", 0)),
            available_cash=float(fin.get("available_cash", 0)),
            committed_capital=float(fin.get("committed_capital", 0)),
            financing_cost_pct=float(fin.get("financing_cost_pct", 0)),
            max_investment=float(fin.get("max_investment", 0)),
            target_margin_pct=float(fin.get("target_margin_pct", 5)),
            max_acceptable_loss=float(fin.get("max_acceptable_loss", 0)),
            risk_tolerance=str(fin.get("risk_tolerance", "moderate")),
        )
    )
    db.commit()
    evaluate_deterministic_notifications(db, c.id)
    return {"id": c.id}


@app.put("/api/company/{company_id}")
def api_update_company(company_id: int, payload: CompanyPayload, db: Session = Depends(get_db)):
    c = db.query(Company).filter(Company.id == company_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Company not found")
    c.name = payload.name.strip()
    c.country = payload.country.strip()
    c.operating_markets = json.dumps(payload.operating_markets)
    c.preferred_currency = payload.preferred_currency.upper()
    c.preferred_unit = payload.preferred_unit
    c.business_type = payload.business_type
    c.updated_at = utc_now_iso()

    if payload.financials is not None:
        fin = db.query(CompanyFinancial).filter(CompanyFinancial.company_id == company_id).first()
        if not fin:
            fin = CompanyFinancial(company_id=company_id)
            db.add(fin)
        f = payload.financials
        fin.total_capital = float(f.get("total_capital", 0))
        fin.available_cash = float(f.get("available_cash", 0))
        fin.committed_capital = float(f.get("committed_capital", 0))
        fin.financing_cost_pct = float(f.get("financing_cost_pct", 0))
        fin.max_investment = float(f.get("max_investment", 0))
        fin.target_margin_pct = float(f.get("target_margin_pct", 5))
        fin.max_acceptable_loss = float(f.get("max_acceptable_loss", 0))
        fin.risk_tolerance = str(f.get("risk_tolerance", "moderate"))
        fin.updated_at = utc_now_iso()

    db.commit()
    evaluate_deterministic_notifications(db, company_id)
    return {"ok": True}


@app.post("/api/company/{company_id}/inventory")
def api_add_inventory(company_id: int, body: dict, db: Session = Depends(get_db)):
    if not body.get("product_code") or not body.get("quantity") or not body.get("purchase_price") or not body.get("storage_location"):
        raise HTTPException(status_code=400, detail="Product, quantity, purchase price, and storage location are required.")
    lot = InventoryLot(
        company_id=company_id,
        product_code=str(body["product_code"]),
        quantity=float(body["quantity"]),
        unit=str(body.get("unit", "L")),
        purchase_price=float(body["purchase_price"]),
        currency=str(body.get("currency", "USD")).upper(),
        purchase_date=str(body.get("purchase_date") or utc_now_iso()[:10]),
        storage_location=str(body["storage_location"]),
        storage_cost_per_unit_month=float(body.get("storage_cost_per_unit_month") or 0),
        expected_selling_price=float(body["expected_selling_price"]) if body.get("expected_selling_price") else None,
        availability_status=str(body.get("availability_status", "available")),
    )
    db.add(lot)
    db.commit()
    evaluate_deterministic_notifications(db, company_id)
    return {"id": lot.id}


@app.delete("/api/company/{company_id}/inventory/{item_id}")
def api_del_inventory(company_id: int, item_id: int, db: Session = Depends(get_db)):
    db.query(InventoryLot).filter(InventoryLot.id == item_id, InventoryLot.company_id == company_id).delete()
    db.commit()
    return {"ok": True}


@app.post("/api/company/{company_id}/suppliers")
def api_add_supplier(company_id: int, body: dict, db: Session = Depends(get_db)):
    if not body.get("name") or not body.get("country") or not body.get("available_quantity") or not body.get("offer_price"):
        raise HTTPException(status_code=400, detail="Supplier name, country, quantity, and offer price are required.")
    sup = Supplier(
        company_id=company_id,
        name=str(body["name"]),
        country=str(body["country"]),
        product_code=str(body.get("product_code", "diesel")),
        available_quantity=float(body["available_quantity"]),
        unit=str(body.get("unit", "L")),
        offer_price=float(body["offer_price"]),
        currency=str(body.get("currency", "USD")).upper(),
        delivery_location=str(body.get("delivery_location") or body["country"]),
        delivery_date=body.get("delivery_date") or None,
        payment_conditions=body.get("payment_conditions") or None,
        offer_validity=body.get("offer_validity") or None,
    )
    db.add(sup)
    db.commit()
    evaluate_deterministic_notifications(db, company_id)
    return {"id": sup.id}


@app.delete("/api/company/{company_id}/suppliers/{item_id}")
def api_del_supplier(company_id: int, item_id: int, db: Session = Depends(get_db)):
    db.query(Supplier).filter(Supplier.id == item_id, Supplier.company_id == company_id).delete()
    db.commit()
    return {"ok": True}


@app.post("/api/company/{company_id}/buyers")
def api_add_buyer(company_id: int, body: dict, db: Session = Depends(get_db)):
    if not body.get("name") or not body.get("country") or not body.get("required_quantity") or not body.get("offered_price"):
        raise HTTPException(status_code=400, detail="Buyer name, country, quantity, and offered price are required.")
    buy = Buyer(
        company_id=company_id,
        name=str(body["name"]),
        country=str(body["country"]),
        product_code=str(body.get("product_code", "diesel")),
        required_quantity=float(body["required_quantity"]),
        unit=str(body.get("unit", "L")),
        offered_price=float(body["offered_price"]),
        currency=str(body.get("currency", "USD")).upper(),
        delivery_location=str(body.get("delivery_location") or body["country"]),
        required_delivery_date=body.get("required_delivery_date") or None,
        payment_conditions=body.get("payment_conditions") or None,
        offer_validity=body.get("offer_validity") or None,
    )
    db.add(buy)
    db.commit()
    evaluate_deterministic_notifications(db, company_id)
    return {"id": buy.id}


@app.delete("/api/company/{company_id}/buyers/{item_id}")
def api_del_buyer(company_id: int, item_id: int, db: Session = Depends(get_db)):
    db.query(Buyer).filter(Buyer.id == item_id, Buyer.company_id == company_id).delete()
    db.commit()
    return {"ok": True}


@app.post("/api/company/{company_id}/contracts")
def api_add_contract(company_id: int, body: dict, db: Session = Depends(get_db)):
    if not body.get("contract_type") or not body.get("counterparty_name") or not body.get("quantity") or not body.get("contract_price"):
        raise HTTPException(status_code=400, detail="Contract type, counterparty, quantity, and price are required.")
    con = Contract(
        company_id=company_id,
        contract_type=str(body["contract_type"]),
        counterparty_name=str(body["counterparty_name"]),
        product_code=str(body.get("product_code", "diesel")),
        quantity=float(body["quantity"]),
        unit=str(body.get("unit", "L")),
        contract_price=float(body["contract_price"]),
        currency=str(body.get("currency", "USD")).upper(),
        contract_date=str(body.get("contract_date") or utc_now_iso()[:10]),
        delivery_deadline=body.get("delivery_deadline") or None,
        payment_deadline=body.get("payment_deadline") or None,
        status=str(body.get("status", "active")),
        penalties=body.get("penalties") or None,
    )
    db.add(con)
    db.commit()
    evaluate_deterministic_notifications(db, company_id)
    return {"id": con.id}


@app.delete("/api/company/{company_id}/contracts/{item_id}")
def api_del_contract(company_id: int, item_id: int, db: Session = Depends(get_db)):
    db.query(Contract).filter(Contract.id == item_id, Contract.company_id == company_id).delete()
    db.commit()
    return {"ok": True}


@app.put("/api/company/{company_id}/operational-costs")
def api_upsert_op_costs(company_id: int, body: dict, db: Session = Depends(get_db)):
    prod = str(body.get("product_code") or "")
    if not prod:
        raise HTTPException(status_code=400, detail="product_code is required.")
    op = db.query(OperationalCost).filter(OperationalCost.company_id == company_id, OperationalCost.product_code == prod).first()
    if not op:
        op = OperationalCost(company_id=company_id, product_code=prod)
        db.add(op)
    op.transportation = float(body.get("transportation") or 0)
    op.insurance = float(body.get("insurance") or 0)
    op.storage = float(body.get("storage") or 0)
    op.customs_duties = float(body.get("customs_duties") or 0)
    op.taxes = float(body.get("taxes") or 0)
    op.financing = float(body.get("financing") or 0)
    op.loading_unloading = float(body.get("loading_unloading") or 0)
    op.other_costs = float(body.get("other_costs") or 0)
    op.currency = str(body.get("currency", "USD")).upper()
    op.unit = str(body.get("unit", "L"))
    op.updated_at = utc_now_iso()
    db.commit()
    evaluate_deterministic_notifications(db, company_id)
    return {"ok": True}


# --- CSV / Excel Upload & Templates ---

@app.post("/api/import/preview")
async def api_import_preview(file: UploadFile = File(...), targetTable: str = Form(...)):
    content = await file.read()
    try:
        raw_rows = parse_uploaded_file(content, file.filename or "upload.csv")
        return validate_import_rows(raw_rows, targetTable)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/import/commit")
def api_import_commit(payload: ImportCommitPayload, db: Session = Depends(get_db)):
    if payload.targetTable != "market_prices" and payload.companyId <= 0:
        raise HTTPException(status_code=400, detail="Create or select a company profile before importing company records.")
    inserted = commit_validated_import(
        db, payload.validRows, payload.targetTable, payload.filename, payload.companyId, payload.errorCount
    )
    evaluate_deterministic_notifications(db, payload.companyId)
    return {"inserted": inserted}


@app.get("/api/import/template/{table}")
def api_import_template(table: str):
    templates = {
        "market_prices": "country_code,market_code,product_code,price,currency,unit,price_type,observation_date,source_code,notes\nMA,AFRICA,diesel,12.45,MAD,L,retail,2026-11-30,AFRICA_LOCAL,National retail reference\n",
        "inventory_lots": "product_code,quantity,unit,purchase_price,currency,purchase_date,storage_location,storage_cost_per_unit_month,expected_selling_price,availability_status\ndiesel,50000,L,1.08,USD,2026-11-15,Tangier Med Terminal,0.015,1.19,available\n",
        "suppliers": "name,country,product_code,available_quantity,unit,offer_price,currency,delivery_location,delivery_date,payment_conditions,offer_validity\nMediterranean Supply Co,Spain,diesel,100000,L,1.04,USD,Algeciras FOB,2026-12-15,LC 30 days,2026-12-12\n",
        "buyers": "name,country,product_code,required_quantity,unit,offered_price,currency,delivery_location,required_delivery_date,payment_conditions,offer_validity\nRegional Fleet Distribution,Morocco,diesel,60000,L,1.21,USD,Casablanca Depot,2026-12-20,Wire on delivery,2026-12-14\n",
        "contracts": "contract_type,counterparty_name,product_code,quantity,unit,contract_price,currency,contract_date,delivery_deadline,payment_deadline,status\nsale,Atlas Logistics,gasoline,40000,L,1.25,USD,2026-11-28,2026-12-18,2026-12-28,active\n",
    }
    csv_text = templates.get(table)
    if not csv_text:
        raise HTTPException(status_code=404, detail="Unknown template")
    return Response(
        content=csv_text,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{table}_template.csv"'},
    )


# --- Financial, Risk & Decision Routes ---

@app.get("/api/financial-analysis/{company_id}")
def api_financial_analysis(
    company_id: int,
    market: str = Query("USA"),
    country: str = Query("US"),
    db: Session = Depends(get_db),
):
    financial = analyze_company_financials(db, company_id)
    risks = evaluate_company_risks(db, company_id, market.upper(), country.upper()) if company_id > 0 else []
    decisions = generate_trading_decisions(db, company_id, market.upper(), country.upper())
    return {"financial": financial, "risks": risks, "decisions": decisions}


# --- Notifications Routes ---

@app.get("/api/notifications")
def api_get_notifications(
    category: str = Query("all"),
    severity: str = Query("all"),
    unreadOnly: bool = Query(False),
    db: Session = Depends(get_db),
):
    q = db.query(Notification)
    if category != "all":
        q = q.filter(Notification.category == category)
    if severity != "all":
        q = q.filter(Notification.severity == severity)
    if unreadOnly:
        q = q.filter(Notification.is_read == False)  # noqa: E712

    rows = q.order_by(Notification.created_at.desc(), Notification.id.desc()).limit(200).all()
    unread_count = db.query(Notification).filter(Notification.is_read == False).count()  # noqa: E712

    return {
        "items": [
            {
                "id": n.id,
                "company_id": n.company_id,
                "title_key": n.title_key,
                "title": n.title,
                "description": n.description,
                "category": n.category,
                "severity": n.severity,
                "related_entity_type": n.related_entity_type,
                "related_entity_id": n.related_entity_id,
                "related_page": n.related_page,
                "recommended_action": n.recommended_action,
                "is_read": bool(n.is_read),
                "created_at": n.created_at,
            }
            for n in rows
        ],
        "unreadCount": unread_count,
    }


@app.post("/api/notifications/mark-read")
def api_mark_read(payload: NotificationMarkPayload, db: Session = Depends(get_db)):
    if payload.all:
        db.query(Notification).update({Notification.is_read: True})
    elif payload.id:
        db.query(Notification).filter(Notification.id == payload.id).update({Notification.is_read: True})
    db.commit()
    unread_count = db.query(Notification).filter(Notification.is_read == False).count()  # noqa: E712
    return {"ok": True, "unreadCount": unread_count}


@app.post("/api/notifications/evaluate")
def api_eval_notifications(payload: SyncRequest, db: Session = Depends(get_db)):
    created = evaluate_deterministic_notifications(db, payload.companyId)
    unread_count = db.query(Notification).filter(Notification.is_read == False).count()  # noqa: E712
    return {"created": created, "unreadCount": unread_count}


# --- Settings & SQLite Backups ---

@app.put("/api/settings")
def api_update_settings(payload: SettingsUpdatePayload, db: Session = Depends(get_db)):
    s = db.query(UserSetting).filter(UserSetting.company_id == 0).first()
    if not s:
        s = UserSetting(company_id=0)
        db.add(s)

    if payload.language is not None:
        s.language = payload.language
    if payload.preferred_currency is not None:
        s.preferred_currency = payload.preferred_currency.upper()
    if payload.preferred_unit is not None:
        s.preferred_unit = payload.preferred_unit
    if payload.default_market is not None:
        s.default_market = payload.default_market.upper()
    if payload.forecast_horizon_days is not None:
        s.forecast_horizon_days = int(payload.forecast_horizon_days)
    if payload.alert_price_spike_pct is not None:
        s.alert_price_spike_pct = float(payload.alert_price_spike_pct)
    if payload.alert_volatility_z is not None:
        s.alert_volatility_z = float(payload.alert_volatility_z)
    if payload.alert_min_cash is not None:
        s.alert_min_cash = float(payload.alert_min_cash)
    if payload.alert_contract_days is not None:
        s.alert_contract_days = int(payload.alert_contract_days)
    if payload.disabled_notification_categories is not None:
        s.disabled_notification_categories = json.dumps(payload.disabled_notification_categories)
    if payload.auto_refresh_minutes is not None:
        s.auto_refresh_minutes = max(15, int(payload.auto_refresh_minutes))
    s.updated_at = utc_now_iso()
    db.commit()
    restart_scheduler()
    return {"ok": True}


@app.get("/api/backups")
def api_list_backups():
    return {"backups": list_database_backups()}


@app.post("/api/backups")
def api_create_backup():
    backup = create_database_backup()
    return {"backup": backup, "backups": list_database_backups()}


@app.get("/api/backups/{filename}")
def api_download_backup(filename: str):
    safe_name = Path(filename).name
    resolved = (BACKUP_DIR / safe_name).resolve()
    base = BACKUP_DIR.resolve()
    if not str(resolved).startswith(str(base) + "/") or not resolved.exists():
        raise HTTPException(status_code=404, detail="Backup file not found")
    return FileResponse(path=resolved, filename=safe_name, media_type="application/octet-stream")


# --- Report Export Endpoints (PDF / Excel / CSV) ---

@app.get("/api/reports/export")
def api_export_report(
    format: str = Query("pdf"),
    companyId: int = Query(0),
    market: str = Query("USA"),
    country: str = Query("US"),
    product: str = Query("gasoline"),
    priceType: str = Query("retail"),
    currency: str = Query("USD"),
    unit: str = Query("L"),
    db: Session = Depends(get_db),
):
    report = gather_report_data(db, companyId, market.upper(), country.upper(), product.lower(), priceType.lower(), currency.upper(), unit)
    date_tag = utc_now_iso()[:10]
    fmt = format.lower()
    if fmt == "pdf":
        data = export_report_pdf(report)
        return Response(
            content=data,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="fuel_price_intelligence_{date_tag}.pdf"'},
        )
    if fmt in ("xlsx", "excel"):
        data = export_report_excel(report)
        return Response(
            content=data,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="fuel_price_intelligence_{date_tag}.xlsx"'},
        )
    if fmt == "csv":
        data = export_report_csv(report)
        return Response(
            content=data,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="fuel_price_intelligence_{date_tag}.csv"'},
        )
    raise HTTPException(status_code=400, detail="Unsupported report format (use pdf, xlsx, or csv)")


# --- Serve Pure HTML/CSS/JS Frontend ---

if FRONTEND_DIR.exists():
    app.mount("/css", StaticFiles(directory=str(FRONTEND_DIR / "css")), name="css")
    app.mount("/js", StaticFiles(directory=str(FRONTEND_DIR / "js")), name="js")
    if (FRONTEND_DIR / "assets").exists():
        app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIR / "assets")), name="assets")


@app.get("/")
def serve_index():
    return FileResponse(str(FRONTEND_DIR / "index.html"))
