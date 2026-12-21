import io
import re
from datetime import datetime, timezone
from typing import Optional

import openpyxl
import requests
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from backend.config import EIA_API_KEY_ENV, SUPPORTED_EU_COUNTRIES
from backend.database import DataSource, ExchangeRate, MarketPrice, utc_now_iso


def _update_source_status(
    db: Session,
    code: str,
    status: str,
    error_message: Optional[str],
    explicit_count: Optional[int] = None,
) -> None:
    now = utc_now_iso()
    src = db.query(DataSource).filter(DataSource.code == code).first()
    if not src:
        return
    if explicit_count is not None:
        count = explicit_count
    else:
        count = db.query(MarketPrice).filter(MarketPrice.source_code == code).count()
    src.status = status
    src.last_checked_at = now
    if status in ("connected", "degraded"):
        src.last_success_at = now
    src.error_message = error_message
    src.records_count = count
    db.commit()


def _upsert_market_prices(db: Session, rows: list[dict]) -> int:
    if not rows:
        return 0
    chunk_size = 400
    for i in range(0, len(rows), chunk_size):
        batch = rows[i : i + chunk_size]
        stmt = sqlite_insert(MarketPrice).values(batch)
        stmt = stmt.on_conflict_do_update(
            index_elements=[
                "country_code",
                "market_code",
                "product_code",
                "price_type",
                "observation_date",
                "source_code",
            ],
            set_={
                "price": stmt.excluded.price,
                "retrieval_date": stmt.excluded.retrieval_date,
                "source_url": stmt.excluded.source_url,
                "notes": stmt.excluded.notes,
            },
        )
        db.execute(stmt)
    db.commit()
    return len(rows)


def fetch_exchange_rates(db: Session) -> dict:
    now = utc_now_iso()
    url = "https://open.er-api.com/v6/latest/USD"
    targets = ["EUR", "GBP", "MAD", "NGN", "ZAR", "KES", "EGP", "XOF", "DZD", "TND", "GHS", "PLN", "SEK", "USD"]

    try:
        resp = requests.get(url, timeout=12)
        resp.raise_for_status()
        payload = resp.json()
        if payload.get("result") != "success" or not isinstance(payload.get("rates"), dict):
            raise ValueError("Invalid exchange rate response payload")

        obs_raw = payload.get("time_last_update_utc")
        obs_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        if obs_raw:
            try:
                obs_date = datetime.strptime(obs_raw[:25].strip(), "%a, %d %b %Y %H:%M:%S").strftime("%Y-%m-%d")
            except Exception:
                pass

        rates_dict = payload["rates"]
        rows = []
        for cur in targets:
            val = rates_dict.get(cur)
            if isinstance(val, (int, float)) and val > 0:
                rows.append(
                    {
                        "base_currency": "USD",
                        "target_currency": cur,
                        "rate": float(val),
                        "observation_date": obs_date,
                        "retrieval_date": now,
                        "source_name": "ExchangeRate-API (USD base)",
                        "source_url": url,
                    }
                )

        if rows:
            stmt = sqlite_insert(ExchangeRate).values(rows)
            stmt = stmt.on_conflict_do_update(
                index_elements=["base_currency", "target_currency", "observation_date"],
                set_={"rate": stmt.excluded.rate, "retrieval_date": stmt.excluded.retrieval_date},
            )
            db.execute(stmt)
            db.commit()

        _update_source_status(db, "OPEN_FX", "connected", None, explicit_count=len(rows))
        return {
            "sourceCode": "OPEN_FX",
            "status": "connected",
            "insertedOrUpdated": len(rows),
            "message": f"Retrieved {len(rows)} live FX rates ({obs_date})",
            "lastCheckedAt": now,
        }
    except Exception as exc:
        msg = str(exc)
        _update_source_status(db, "OPEN_FX", "unavailable", msg)
        return {
            "sourceCode": "OPEN_FX",
            "status": "unavailable",
            "insertedOrUpdated": 0,
            "message": msg,
            "lastCheckedAt": now,
        }


def fetch_eia_prices(db: Session, custom_api_key: Optional[str] = None) -> dict:
    now = utc_now_iso()
    primary_key = (custom_api_key or "").strip() or EIA_API_KEY_ENV or "DEMO_KEY"
    keys_to_try = [primary_key] if primary_key == "DEMO_KEY" else [primary_key, "DEMO_KEY"]
    last_err = "EIA request failed"
    fallback_used = False

    for idx, api_key in enumerate(keys_to_try):
        using_demo = api_key == "DEMO_KEY"
        if idx > 0:
            fallback_used = True
        try:
            rows_to_insert: list[dict] = []

            # 1. U.S. Weekly Retail Gasoline (EPMR) and No 2 Diesel (EPD2D)
            gnd_url = (
                f"https://api.eia.gov/v2/petroleum/pri/gnd/data/?api_key={api_key}"
                "&frequency=weekly&data[0]=value&facets[duoarea][]=NUS"
                "&facets[product][]=EPMR&facets[product][]=EPD2D"
                "&sort[0][column]=period&sort[0][direction]=desc&length=240"
            )
            r1 = requests.get(gnd_url, timeout=15)
            if r1.status_code in (401, 403) and idx + 1 < len(keys_to_try):
                last_err = f"Configured EIA key rejected (HTTP {r1.status_code})"
                continue
            r1.raise_for_status()
            j1 = r1.json()
            if "error" in j1:
                raise ValueError(j1["error"].get("message", "EIA API error"))

            for item in j1.get("response", {}).get("data", []):
                try:
                    val = float(item.get("value"))
                except (TypeError, ValueError):
                    continue
                if val <= 0:
                    continue
                series = str(item.get("series", ""))
                prod = item.get("product")
                if prod == "EPMR" and "EMM_EPMR_PTE_NUS_DPG" in series:
                    p_code = "gasoline"
                elif prod == "EPD2D" and "EMD_EPD2D_PTE_NUS_DPG" in series:
                    p_code = "diesel"
                else:
                    continue

                rows_to_insert.append(
                    {
                        "country_code": "US",
                        "market_code": "USA",
                        "product_code": p_code,
                        "price": val,
                        "currency": "USD",
                        "unit": "gal",
                        "price_type": "retail",
                        "observation_date": str(item.get("period")),
                        "publication_date": str(item.get("period")),
                        "retrieval_date": now,
                        "source_code": "EIA_API",
                        "source_url": "https://www.eia.gov/petroleum/gasdiesel/",
                        "notes": item.get("series-description") or "U.S. Weekly Retail Price",
                    }
                )

            # 2. U.S. Weekly Spot Prices: NY Harbor Conventional Regular Gasoline & ULSD No 2 Diesel
            spt_url = (
                f"https://api.eia.gov/v2/petroleum/pri/spt/data/?api_key={api_key}"
                "&frequency=weekly&data[0]=value&facets[duoarea][]=Y35NY"
                "&facets[product][]=EPMRU&facets[product][]=EPD2DXL0"
                "&sort[0][column]=period&sort[0][direction]=desc&length=240"
            )
            r2 = requests.get(spt_url, timeout=15)
            if r2.ok:
                j2 = r2.json()
                for item in j2.get("response", {}).get("data", []):
                    try:
                        val = float(item.get("value"))
                    except (TypeError, ValueError):
                        continue
                    if val <= 0:
                        continue
                    prod = item.get("product")
                    p_code = "gasoline" if prod == "EPMRU" else "diesel" if prod == "EPD2DXL0" else None
                    if not p_code:
                        continue
                    rows_to_insert.append(
                        {
                            "country_code": "US",
                            "market_code": "USA",
                            "product_code": p_code,
                            "price": val,
                            "currency": "USD",
                            "unit": "gal",
                            "price_type": "spot",
                            "observation_date": str(item.get("period")),
                            "publication_date": str(item.get("period")),
                            "retrieval_date": now,
                            "source_code": "EIA_API",
                            "source_url": "https://www.eia.gov/dnav/pet/pet_pri_spt_s1_w.htm",
                            "notes": item.get("series-description") or "NY Harbor Spot Price",
                        }
                    )

            inserted = _upsert_market_prices(db, rows_to_insert)
            status = "degraded" if using_demo else "connected"
            if fallback_used:
                note = "Configured EIA API key was rejected (403); synchronized using EIA DEMO_KEY fallback."
            elif using_demo:
                note = "Connected using EIA DEMO_KEY (rate-limited). Configure personal EIA_API_KEY in Settings or .env for production sync."
            else:
                note = None
            _update_source_status(db, "EIA_API", status, note)
            return {
                "sourceCode": "EIA_API",
                "status": status,
                "insertedOrUpdated": inserted,
                "message": f"Synchronized {inserted} official U.S. EIA retail and spot observations.",
                "lastCheckedAt": now,
            }
        except Exception as exc:
            last_err = re.sub(r"api_key=[^&\s]+", "api_key=REDACTED", str(exc))

    _update_source_status(db, "EIA_API", "unavailable", last_err)
    return {
        "sourceCode": "EIA_API",
        "status": "unavailable",
        "insertedOrUpdated": 0,
        "message": last_err,
        "lastCheckedAt": now,
    }


def fetch_eu_weekly_oil_bulletin(db: Session) -> dict:
    now = utc_now_iso()
    bulletin_url = "https://energy.ec.europa.eu/data-and-analysis/weekly-oil-bulletin_en"

    try:
        page = requests.get(bulletin_url, timeout=15)
        page.raise_for_status()
        match = re.search(r"/document/download/[^\"']+Prices_History[^\"']+", page.text, re.IGNORECASE)
        if not match:
            raise ValueError("Could not locate historical Excel link on EC Weekly Oil Bulletin page")

        xlsx_url = f"https://energy.ec.europa.eu{match.group(0)}"
        xlsx_resp = requests.get(xlsx_url, timeout=30)
        xlsx_resp.raise_for_status()

        wb = openpyxl.load_workbook(io.BytesIO(xlsx_resp.content), read_only=True, data_only=True)
        rows_to_insert: list[dict] = []

        def parse_sheet(sheet_name: str, price_type: str, note: str) -> None:
            if sheet_name not in wb.sheetnames:
                return
            ws = wb[sheet_name]
            row_iter = ws.iter_rows(values_only=True)
            header = next(row_iter, None)
            if not header:
                return

            col_map: list[tuple[int, str, str]] = []
            for idx, h in enumerate(header):
                if not h:
                    continue
                m = re.match(r"^([A-Z]{2})_price_(?:with|wo)_tax_(euro95|diesel)$", str(h).strip(), re.IGNORECASE)
                if m:
                    cc = m.group(1).upper()
                    if cc in SUPPORTED_EU_COUNTRIES:
                        prod = "gasoline" if m.group(2).lower() == "euro95" else "diesel"
                        col_map.append((idx, cc, prod))

            # Skip rows 2 & 3 (labels/units), process latest 104 weekly observations (rows 4..108)
            row_idx = 1
            for r in row_iter:
                row_idx += 1
                if row_idx < 4:
                    continue
                if row_idx > 108:
                    break
                d_val = r[0]
                if isinstance(d_val, datetime):
                    obs_date = d_val.strftime("%Y-%m-%d")
                elif isinstance(d_val, str) and re.match(r"^\d{4}-\d{2}-\d{2}", d_val):
                    obs_date = d_val[:10]
                else:
                    continue

                for c_idx, cc, prod in col_map:
                    if c_idx >= len(r):
                        continue
                    raw_val = r[c_idx]
                    if raw_val is None:
                        continue
                    try:
                        num = float(raw_val)
                    except (TypeError, ValueError):
                        continue
                    if num <= 0:
                        continue
                    # EC Weekly Oil Bulletin values are EUR per 1,000 liters
                    rows_to_insert.append(
                        {
                            "country_code": cc,
                            "market_code": "EUROPE",
                            "product_code": prod,
                            "price": round(num / 1000.0, 4),
                            "currency": "EUR",
                            "unit": "L",
                            "price_type": price_type,
                            "observation_date": obs_date,
                            "publication_date": obs_date,
                            "retrieval_date": now,
                            "source_code": "EC_WOB",
                            "source_url": bulletin_url,
                            "notes": note,
                        }
                    )

        parse_sheet("Prices with taxes", "retail", "EC Weekly Oil Bulletin (Consumer price incl. taxes & duties)")
        parse_sheet("Prices wo taxes", "ex_tax", "EC Weekly Oil Bulletin (Price net of duties and taxes)")
        wb.close()

        inserted = _upsert_market_prices(db, rows_to_insert)
        _update_source_status(db, "EC_WOB", "connected", None)
        return {
            "sourceCode": "EC_WOB",
            "status": "connected",
            "insertedOrUpdated": inserted,
            "message": f"Synchronized {inserted} official EC Weekly Oil Bulletin observations.",
            "lastCheckedAt": now,
        }
    except Exception as exc:
        msg = str(exc)
        _update_source_status(db, "EC_WOB", "unavailable", msg)
        return {
            "sourceCode": "EC_WOB",
            "status": "unavailable",
            "insertedOrUpdated": 0,
            "message": msg,
            "lastCheckedAt": now,
        }
