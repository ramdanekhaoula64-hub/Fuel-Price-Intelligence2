import json
from datetime import datetime, timezone

import pandas as pd
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from backend.analysis.market_analysis import detect_anomalies_ml, query_normalized_market_prices
from backend.database import Contract, DataSource, MarketPrice, Notification, UserSetting, utc_now_iso
from backend.finance.financial_engine import analyze_company_financials
from backend.risk.risk_engine import evaluate_company_risks


def _insert_notification(db: Session, disabled_cats: set[str], item: dict) -> bool:
    if item["severity"] != "critical" and item["category"] in disabled_cats:
        return False
    stmt = sqlite_insert(Notification).values(
        company_id=item["company_id"],
        title_key=item["title_key"],
        title=item["title"],
        description=item["description"],
        category=item["category"],
        severity=item["severity"],
        related_entity_type=item.get("related_entity_type"),
        related_entity_id=item.get("related_entity_id"),
        related_page=item.get("related_page"),
        recommended_action=item.get("recommended_action"),
        is_read=False,
        event_hash=item["event_hash"],
        created_at=utc_now_iso(),
    )
    stmt = stmt.on_conflict_do_nothing(index_elements=["event_hash"])
    res = db.execute(stmt)
    return bool(res.rowcount and res.rowcount > 0)


def evaluate_deterministic_notifications(db: Session, company_id: int = 0) -> int:
    settings = db.query(UserSetting).filter(UserSetting.company_id == 0).first()
    spike_thresh = settings.alert_price_spike_pct if settings else 4.0
    vol_z_thresh = settings.alert_volatility_z if settings else 2.2
    min_cash_thresh = settings.alert_min_cash if settings else 25000.0
    contract_days_thresh = settings.alert_contract_days if settings else 7
    try:
        disabled = set(json.loads(settings.disabled_notification_categories or "[]")) if settings else set()
    except Exception:
        disabled = set()

    created = 0
    now_dt = datetime.now(timezone.utc)
    hour_key = now_dt.strftime("%Y-%m-%dT%H")
    day_key = now_dt.strftime("%Y-%m-%d")

    # 1. Data source health & staleness
    for src in db.query(DataSource).all():
        if src.status == "unavailable":
            if _insert_notification(
                db,
                disabled,
                {
                    "company_id": company_id,
                    "title_key": "source_unavailable",
                    "title": f"Data source unavailable: {src.name}",
                    "description": src.error_message or "Connection check failed during retrieval.",
                    "category": "system",
                    "severity": "high",
                    "related_entity_type": "data_source",
                    "related_entity_id": src.code,
                    "related_page": "settings",
                    "recommended_action": "Verify network connectivity or API key configuration in Settings.",
                    "event_hash": f"src_unavail_{src.code}_{hour_key}",
                },
            ):
                created += 1
        elif src.status in ("connected", "degraded") and src.last_success_at:
            try:
                ls = datetime.strptime(src.last_success_at[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)
                age_days = (now_dt - ls).days
                if age_days > 8:
                    if _insert_notification(
                        db,
                        disabled,
                        {
                            "company_id": company_id,
                            "title_key": "source_stale",
                            "title": f"Market data aging: {src.name}",
                            "description": f"Last successful sync was {age_days} days ago.",
                            "category": "market",
                            "severity": "medium",
                            "related_entity_type": "data_source",
                            "related_entity_id": src.code,
                            "related_page": "monitor",
                            "recommended_action": "Run Sync Official Data to retrieve latest official publications.",
                            "event_hash": f"src_stale_{src.code}_{day_key}",
                        },
                    ):
                        created += 1
            except ValueError:
                pass

    # 2. Market price movements & Scikit-learn IsolationForest / Z-score anomalies
    combos = (
        db.query(
            MarketPrice.market_code,
            MarketPrice.country_code,
            MarketPrice.product_code,
            MarketPrice.price_type,
        )
        .distinct()
        .limit(24)
        .all()
    )
    for mkt, cc, prod, ptype in combos:
        res = query_normalized_market_prices(
            db, markets=[mkt], countries=[cc], products=[prod], price_types=[ptype], target_currency="USD", target_unit="L"
        )
        obs = res["observations"]
        if len(obs) < 4:
            continue
        prev, curr = obs[-2], obs[-1]
        if prev["normalized_price"] > 0:
            pct = ((curr["normalized_price"] - prev["normalized_price"]) / prev["normalized_price"]) * 100.0
            if abs(pct) >= spike_thresh:
                direction = "increase" if pct > 0 else "decrease"
                if _insert_notification(
                    db,
                    disabled,
                    {
                        "company_id": company_id,
                        "title_key": "market_price_move",
                        "title": f"Significant {prod} price {direction} in {cc} ({ptype})",
                        "description": f"Observation on {curr['observation_date']} moved {pct:+.2f}% to {curr['price']} {curr['currency']}/{curr['unit']} (Source: {curr['source_code']}).",
                        "category": "market",
                        "severity": "critical" if abs(pct) >= spike_thresh * 1.8 else "high",
                        "related_entity_type": "market_price",
                        "related_entity_id": f"{cc}_{prod}_{ptype}",
                        "related_page": "monitor",
                        "recommended_action": "Review Market Intelligence and re-run 30-day forecast.",
                        "event_hash": f"spike_{cc}_{prod}_{ptype}_{curr['observation_date']}",
                    },
                ):
                    created += 1

        df = pd.DataFrame([{"date": o["observation_date"], "value": float(o["normalized_price"])} for o in obs])
        df["date"] = pd.to_datetime(df["date"])
        df = df.sort_values("date").drop_duplicates(subset=["date"], keep="last").reset_index(drop=True)
        anoms = detect_anomalies_ml(df, z_threshold=vol_z_thresh)
        if anoms and anoms[-1]["date"] == curr["observation_date"]:
            la = anoms[-1]
            if _insert_notification(
                db,
                disabled,
                {
                    "company_id": company_id,
                    "title_key": "market_anomaly",
                    "title": f"ML/Statistical price anomaly: {cc} {prod} ({ptype})",
                    "description": f"{la['method']} flagged {la['date']} (z={la['zScore']}, isolation={la['isolationScore']}).",
                    "category": "market",
                    "severity": "high",
                    "related_entity_type": "anomaly",
                    "related_entity_id": f"{cc}_{prod}_{la['date']}",
                    "related_page": "intelligence",
                    "recommended_action": "Inspect anomaly marker in Market Intelligence.",
                    "event_hash": f"anom_{cc}_{prod}_{ptype}_{la['date']}",
                },
            ):
                created += 1

    # 3. Company financial, contract & risk events
    if company_id > 0:
        fin = analyze_company_financials(db, company_id)
        if fin["hasCompanyProfile"]:
            if 0 < fin["availableCash"] < min_cash_thresh:
                if _insert_notification(
                    db,
                    disabled,
                    {
                        "company_id": company_id,
                        "title_key": "low_cash",
                        "title": "Available cash below configured threshold",
                        "description": f"Available cash ({fin['availableCash']:,.2f} {fin['currency']}) is below alert floor ({min_cash_thresh:,.2f} {fin['currency']}).",
                        "category": "company",
                        "severity": "critical",
                        "related_entity_type": "financials",
                        "related_entity_id": str(company_id),
                        "related_page": "financial",
                        "recommended_action": "Review committed capital and liquidate eligible stock before new purchases.",
                        "event_hash": f"low_cash_{company_id}_{day_key}",
                    },
                ):
                    created += 1

            for risk in evaluate_company_risks(db, company_id, "USA", "US"):
                if risk["severity"] in ("critical", "high"):
                    if _insert_notification(
                        db,
                        disabled,
                        {
                            "company_id": company_id,
                            "title_key": "risk_alert",
                            "title": f"{risk['category']}: {risk['affectedEntity']}",
                            "description": risk["explanation"],
                            "category": "company" if "Contract" in risk["category"] or "Offer" in risk["category"] else "opportunity",
                            "severity": risk["severity"],
                            "related_entity_type": "risk",
                            "related_entity_id": risk["affectedEntity"],
                            "related_page": "profile" if "Contract" in risk["category"] else "decisions",
                            "recommended_action": risk["mitigation"],
                            "event_hash": f"risk_{company_id}_{risk['category']}_{risk['affectedEntity']}_{day_key}",
                        },
                    ):
                        created += 1

        for c in db.query(Contract).filter(Contract.company_id == company_id, Contract.status == "active").all():
            if not c.delivery_deadline:
                continue
            try:
                dl = datetime.strptime(c.delivery_deadline[:10], "%Y-%m-%d").replace(tzinfo=timezone.utc)
                days_left = (dl - now_dt).days
                if days_left <= contract_days_thresh:
                    if _insert_notification(
                        db,
                        disabled,
                        {
                            "company_id": company_id,
                            "title_key": "contract_deadline",
                            "title": f"Contract delivery deadline approaching ({c.counterparty_name})",
                            "description": f"{c.product_code} contract delivery due {c.delivery_deadline} ({'overdue' if days_left < 0 else f'{days_left} days left'}).",
                            "category": "company",
                            "severity": "critical" if days_left <= 2 else "high",
                            "related_entity_type": "contract",
                            "related_entity_id": str(c.id),
                            "related_page": "profile",
                            "recommended_action": "Confirm terminal logistics and delivery schedule.",
                            "event_hash": f"contract_dl_{c.id}_{c.delivery_deadline}",
                        },
                    ):
                        created += 1
            except ValueError:
                pass

    db.commit()
    return created
