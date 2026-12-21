import io
import json
import re
from typing import Any

import pandas as pd
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from backend.database import (
    Buyer,
    Contract,
    DataSource,
    ImportHistory,
    InventoryLot,
    MarketPrice,
    Supplier,
    UploadedFile,
    utc_now_iso,
)


def parse_uploaded_file(content: bytes, filename: str) -> list[dict[str, Any]]:
    lower = filename.lower()
    if lower.endswith(".csv"):
        df = pd.read_csv(io.BytesIO(content))
    elif lower.endswith(".xlsx") or lower.endswith(".xls"):
        df = pd.read_excel(io.BytesIO(content), engine="openpyxl")
    else:
        raise ValueError("Unsupported file format. Please upload .csv or .xlsx files.")

    df.columns = [str(c).strip().lower().replace(" ", "_") for c in df.columns]
    df = df.dropna(how="all")
    records = df.where(pd.notnull(df), None).to_dict(orient="records")
    return records


def _normalize_product(raw_prod: Any) -> str:
    s = str(raw_prod or "").strip().lower()
    if any(k in s for k in ("gasoline", "petrol", "essence", "euro95", "sans-plomb")):
        return "gasoline"
    if any(k in s for k in ("diesel", "gazole", "gasoil", "gas oil", "sular")):
        return "diesel"
    return ""


def validate_import_rows(raw_rows: list[dict[str, Any]], target_table: str) -> dict:
    valid_rows: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    allowed_price_types = {"retail", "wholesale", "spot", "benchmark", "import", "contract", "ex_tax"}

    for idx, raw in enumerate(raw_rows):
        row_num = idx + 2
        row_errors: list[tuple[str, str]] = []
        norm_prod = _normalize_product(raw.get("product_code") or raw.get("product"))

        if target_table == "market_prices":
            cc = str(raw.get("country_code") or raw.get("country") or "").strip().upper()
            mc = str(raw.get("market_code") or raw.get("market") or "").strip().upper()
            try:
                price = float(raw.get("price"))
            except (TypeError, ValueError):
                price = -1.0
            cur = str(raw.get("currency") or "USD").strip().upper()
            unit = str(raw.get("unit") or "L").strip()
            ptype = str(raw.get("price_type") or "retail").strip().lower()
            obs_date = str(raw.get("observation_date") or raw.get("date") or "").strip()[:10]
            src = str(raw.get("source_code") or raw.get("source") or "AFRICA_LOCAL").strip()

            if not cc:
                row_errors.append(("country_code", "Country code is required (e.g. MA, NG, ZA, FR, US)."))
            if mc not in {"EUROPE", "USA", "AFRICA"}:
                row_errors.append(("market_code", "Market must be EUROPE, USA, or AFRICA."))
            if not norm_prod:
                row_errors.append(("product_code", "Product must be gasoline or diesel."))
            if price <= 0:
                row_errors.append(("price", "Price must be a positive number."))
            if not re.match(r"^\d{4}-\d{2}-\d{2}$", obs_date):
                row_errors.append(("observation_date", "Date must be YYYY-MM-DD."))
            if ptype not in allowed_price_types:
                warnings.append({"row": row_num, "field": "price_type", "message": f"Unrecognized price_type '{ptype}', defaulted to retail."})
                ptype = "retail"

            if not row_errors:
                valid_rows.append(
                    {
                        "country_code": cc[:3],
                        "market_code": mc,
                        "product_code": norm_prod,
                        "price": price,
                        "currency": cur,
                        "unit": unit,
                        "price_type": ptype,
                        "observation_date": obs_date,
                        "publication_date": str(raw.get("publication_date") or obs_date)[:10],
                        "source_code": src,
                        "source_url": str(raw.get("source_url") or "local://upload"),
                        "notes": str(raw.get("notes") or "Imported via CSV/Excel"),
                    }
                )

        elif target_table == "inventory_lots":
            try:
                qty = float(raw.get("quantity"))
            except (TypeError, ValueError):
                qty = -1.0
            try:
                price = float(raw.get("purchase_price"))
            except (TypeError, ValueError):
                price = -1.0
            pdate = str(raw.get("purchase_date") or utc_now_iso()[:10])[:10]
            loc = str(raw.get("storage_location") or "").strip()

            if not norm_prod:
                row_errors.append(("product_code", "Product must be gasoline or diesel."))
            if qty <= 0:
                row_errors.append(("quantity", "Quantity must be positive."))
            if price <= 0:
                row_errors.append(("purchase_price", "Purchase price must be positive."))
            if not loc:
                row_errors.append(("storage_location", "Storage location is required."))

            if not row_errors:
                exp_sell = raw.get("expected_selling_price")
                valid_rows.append(
                    {
                        "product_code": norm_prod,
                        "quantity": qty,
                        "unit": str(raw.get("unit") or "L").strip(),
                        "purchase_price": price,
                        "currency": str(raw.get("currency") or "USD").strip().upper(),
                        "purchase_date": pdate,
                        "storage_location": loc,
                        "storage_cost_per_unit_month": float(raw.get("storage_cost_per_unit_month") or 0.0),
                        "expected_selling_price": float(exp_sell) if exp_sell is not None else None,
                        "availability_status": str(raw.get("availability_status") or "available").lower(),
                        "delivery_constraint": str(raw.get("delivery_constraint")) if raw.get("delivery_constraint") else None,
                        "notes": str(raw.get("notes")) if raw.get("notes") else None,
                    }
                )

        elif target_table in {"suppliers", "buyers"}:
            name = str(raw.get("name") or "").strip()
            country = str(raw.get("country") or "").strip()
            qty_raw = raw.get("available_quantity") if target_table == "suppliers" else raw.get("required_quantity")
            if qty_raw is None:
                qty_raw = raw.get("quantity")
            price_raw = raw.get("offer_price") if target_table == "suppliers" else raw.get("offered_price")
            if price_raw is None:
                price_raw = raw.get("price")
            try:
                qty = float(qty_raw)
            except (TypeError, ValueError):
                qty = -1.0
            try:
                price = float(price_raw)
            except (TypeError, ValueError):
                price = -1.0

            if not name:
                row_errors.append(("name", "Counterparty name is required."))
            if not country:
                row_errors.append(("country", "Country is required."))
            if not norm_prod:
                row_errors.append(("product_code", "Product must be gasoline or diesel."))
            if qty <= 0:
                row_errors.append(("quantity", "Quantity must be positive."))
            if price <= 0:
                row_errors.append(("price", "Price must be positive."))

            if not row_errors:
                valid_rows.append(
                    {
                        "name": name,
                        "country": country,
                        "product_code": norm_prod,
                        "quantity": qty,
                        "unit": str(raw.get("unit") or "L").strip(),
                        "price": price,
                        "currency": str(raw.get("currency") or "USD").strip().upper(),
                        "delivery_location": str(raw.get("delivery_location") or country).strip(),
                        "delivery_date": str(raw.get("delivery_date") or raw.get("required_delivery_date") or "")[:10] or None,
                        "payment_conditions": str(raw.get("payment_conditions")) if raw.get("payment_conditions") else None,
                        "offer_validity": str(raw.get("offer_validity"))[:10] if raw.get("offer_validity") else None,
                    }
                )

        elif target_table == "contracts":
            ctype = str(raw.get("contract_type") or "").strip().lower()
            cp = str(raw.get("counterparty_name") or raw.get("counterparty") or "").strip()
            try:
                qty = float(raw.get("quantity"))
            except (TypeError, ValueError):
                qty = -1.0
            try:
                price = float(raw.get("contract_price") or raw.get("price"))
            except (TypeError, ValueError):
                price = -1.0

            if ctype not in {"purchase", "sale"}:
                row_errors.append(("contract_type", "Contract type must be purchase or sale."))
            if not cp:
                row_errors.append(("counterparty_name", "Counterparty name is required."))
            if not norm_prod:
                row_errors.append(("product_code", "Product must be gasoline or diesel."))
            if qty <= 0:
                row_errors.append(("quantity", "Quantity must be positive."))
            if price <= 0:
                row_errors.append(("contract_price", "Contract price must be positive."))

            if not row_errors:
                valid_rows.append(
                    {
                        "contract_type": ctype,
                        "counterparty_name": cp,
                        "product_code": norm_prod,
                        "quantity": qty,
                        "unit": str(raw.get("unit") or "L").strip(),
                        "contract_price": price,
                        "currency": str(raw.get("currency") or "USD").strip().upper(),
                        "contract_date": str(raw.get("contract_date") or utc_now_iso()[:10])[:10],
                        "delivery_deadline": str(raw.get("delivery_deadline"))[:10] if raw.get("delivery_deadline") else None,
                        "payment_deadline": str(raw.get("payment_deadline"))[:10] if raw.get("payment_deadline") else None,
                        "status": str(raw.get("status") or "active").lower(),
                        "penalties": str(raw.get("penalties")) if raw.get("penalties") else None,
                        "notes": str(raw.get("notes")) if raw.get("notes") else None,
                    }
                )

        for field, msg in row_errors:
            errors.append({"row": row_num, "field": field, "message": msg})

    return {
        "totalRows": len(raw_rows),
        "validRows": valid_rows,
        "errors": errors,
        "warnings": warnings,
    }


def commit_validated_import(
    db: Session,
    valid_rows: list[dict[str, Any]],
    target_table: str,
    filename: str,
    company_id: int,
    error_count: int,
) -> int:
    now = utc_now_iso()
    inserted = 0

    if target_table == "market_prices":
        batch = []
        for r in valid_rows:
            batch.append(
                {
                    "country_code": r["country_code"],
                    "market_code": r["market_code"],
                    "product_code": r["product_code"],
                    "price": float(r["price"]),
                    "currency": r["currency"],
                    "unit": r["unit"],
                    "price_type": r["price_type"],
                    "observation_date": r["observation_date"],
                    "publication_date": r["publication_date"],
                    "retrieval_date": now,
                    "source_code": r.get("source_code") or "AFRICA_LOCAL",
                    "source_url": r.get("source_url") or "local://upload",
                    "notes": r.get("notes") or "",
                }
            )
        if batch:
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
                set_={"price": stmt.excluded.price, "retrieval_date": stmt.excluded.retrieval_date, "notes": stmt.excluded.notes},
            )
            db.execute(stmt)
            inserted = len(batch)

        src = db.query(DataSource).filter(DataSource.code == "AFRICA_LOCAL").first()
        if src:
            src.status = "connected"
            src.last_checked_at = now
            src.last_success_at = now
            src.error_message = None
            src.records_count = db.query(MarketPrice).filter(MarketPrice.source_code == "AFRICA_LOCAL").count() + inserted

    elif target_table == "inventory_lots":
        for r in valid_rows:
            db.add(
                InventoryLot(
                    company_id=company_id,
                    product_code=r["product_code"],
                    quantity=float(r["quantity"]),
                    unit=r["unit"],
                    purchase_price=float(r["purchase_price"]),
                    currency=r["currency"],
                    purchase_date=r["purchase_date"],
                    storage_location=r["storage_location"],
                    storage_cost_per_unit_month=float(r.get("storage_cost_per_unit_month", 0.0)),
                    expected_selling_price=r.get("expected_selling_price"),
                    availability_status=r.get("availability_status", "available"),
                    delivery_constraint=r.get("delivery_constraint"),
                    notes=r.get("notes"),
                )
            )
            inserted += 1

    elif target_table == "suppliers":
        for r in valid_rows:
            db.add(
                Supplier(
                    company_id=company_id,
                    name=r["name"],
                    country=r["country"],
                    product_code=r["product_code"],
                    available_quantity=float(r["quantity"]),
                    unit=r["unit"],
                    offer_price=float(r["price"]),
                    currency=r["currency"],
                    delivery_location=r["delivery_location"],
                    delivery_date=r.get("delivery_date"),
                    payment_conditions=r.get("payment_conditions"),
                    offer_validity=r.get("offer_validity"),
                )
            )
            inserted += 1

    elif target_table == "buyers":
        for r in valid_rows:
            db.add(
                Buyer(
                    company_id=company_id,
                    name=r["name"],
                    country=r["country"],
                    product_code=r["product_code"],
                    required_quantity=float(r["quantity"]),
                    unit=r["unit"],
                    offered_price=float(r["price"]),
                    currency=r["currency"],
                    delivery_location=r["delivery_location"],
                    required_delivery_date=r.get("delivery_date"),
                    payment_conditions=r.get("payment_conditions"),
                    offer_validity=r.get("offer_validity"),
                )
            )
            inserted += 1

    elif target_table == "contracts":
        for r in valid_rows:
            db.add(
                Contract(
                    company_id=company_id,
                    contract_type=r["contract_type"],
                    counterparty_name=r["counterparty_name"],
                    product_code=r["product_code"],
                    quantity=float(r["quantity"]),
                    unit=r["unit"],
                    contract_price=float(r["contract_price"]),
                    currency=r["currency"],
                    contract_date=r["contract_date"],
                    delivery_deadline=r.get("delivery_deadline"),
                    payment_deadline=r.get("payment_deadline"),
                    status=r.get("status", "active"),
                    penalties=r.get("penalties"),
                    notes=r.get("notes"),
                )
            )
            inserted += 1

    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "csv"
    db.add(UploadedFile(company_id=company_id, filename=filename, file_type=ext, size_bytes=len(json.dumps(valid_rows))))
    db.add(
        ImportHistory(
            company_id=company_id,
            filename=filename,
            target_table=target_table,
            total_rows=len(valid_rows) + error_count,
            imported_rows=inserted,
            error_rows=error_count,
            status="partial" if error_count > 0 else "completed",
            details_json=json.dumps({"committedAt": now}),
        )
    )
    db.commit()
    return inserted
