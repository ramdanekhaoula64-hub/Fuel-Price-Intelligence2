from datetime import datetime, timezone

import numpy as np
import pandas as pd
from scipy.stats import norm
from sqlalchemy.orm import Session

from backend.analysis.market_analysis import compute_volatility_analysis, query_normalized_market_prices
from backend.database import Buyer, CompanyFinancial, Contract, RiskAssessmentRecord, Supplier
from backend.finance.financial_engine import analyze_company_financials


def evaluate_company_risks(db: Session, company_id: int, market_code: str, country_code: str) -> list[dict]:
    risks: list[dict] = []
    fin_summary = analyze_company_financials(db, company_id)
    fin = db.query(CompanyFinancial).filter(CompanyFinancial.company_id == company_id).first()
    contracts = db.query(Contract).filter(Contract.company_id == company_id, Contract.status == "active").all()
    suppliers = db.query(Supplier).filter(Supplier.company_id == company_id, Supplier.status == "active").all()
    buyers = db.query(Buyer).filter(Buyer.company_id == company_id, Buyer.status == "active").all()

    z_95 = float(norm.ppf(0.95))

    # 1. Price Volatility, Max Drawdown & Parametric 95% Value at Risk (VaR)
    for product in ("gasoline", "diesel"):
        res = query_normalized_market_prices(
            db,
            markets=[market_code],
            countries=[country_code],
            products=[product],
            target_currency=fin_summary["currency"],
            target_unit=fin_summary["unit"],
        )
        obs = res["observations"]
        if len(obs) >= 5:
            df = pd.DataFrame([{"date": o["observation_date"], "value": float(o["normalized_price"])} for o in obs])
            df["date"] = pd.to_datetime(df["date"])
            df = df.sort_values("date").drop_duplicates(subset=["date"], keep="last").reset_index(drop=True)
            vol = compute_volatility_analysis(df)
            if vol:
                peaks = df["value"].cummax()
                drawdowns = ((peaks - df["value"]) / peaks.replace(0, np.nan)).fillna(0.0) * 100.0
                max_dd = float(drawdowns.max())

                holding = next((b for b in fin_summary["breakEvenByProduct"] if b["productCode"] == product), None)
                exposure = holding["quantity"] * holding["landedCostPerUnit"] if holding else 0.0
                var_95 = round(z_95 * (vol["periodVolatilityPct"] / 100.0) * exposure, 2) if exposure > 0 else None

                if vol["annualizedVolatilityPct"] > 28.0 or (var_95 and fin and fin.max_acceptable_loss > 0 and var_95 > fin.max_acceptable_loss):
                    risks.append(
                        {
                            "category": "Price & Market Volatility Risk",
                            "severity": "critical" if vol["annualizedVolatilityPct"] > 40.0 else "high",
                            "affectedEntity": f"{country_code} {product.upper()}",
                            "financialImpact": var_95,
                            "metricValue": (
                                f"Ann. Vol {vol['annualizedVolatilityPct']}% · Max DD {max_dd:.1f}%"
                                + (f" · 95% VaR {var_95:,.2f} {fin_summary['currency']}" if var_95 else "")
                            ),
                            "explanation": f"Historical {product} volatility in {country_code} is {vol['annualizedVolatilityPct']}% annualized with {max_dd:.1f}% max drawdown.",
                            "mitigation": "Use staged procurement/sales and shorter inventory turnover cycles to limit drawdown exposure.",
                        }
                    )

    # 2. Liquidity Risk
    if fin_summary["hasCompanyProfile"] and fin:
        if fin_summary["availableCash"] < 25000.0 or fin_summary["availableLiquidity"] <= 0.0:
            risks.append(
                {
                    "category": "Liquidity & Working Capital Risk",
                    "severity": "critical" if fin_summary["availableLiquidity"] <= 0 else "high",
                    "affectedEntity": "Company Cash Reserves",
                    "financialImpact": fin_summary["availableLiquidity"],
                    "metricValue": f"Free Liquidity: {fin_summary['availableLiquidity']:,.2f} {fin_summary['currency']}",
                    "explanation": f"Available cash ({fin_summary['availableCash']:,.2f}) minus committed capital ({fin_summary['committedCapital']:,.2f}) leaves tight free liquidity.",
                    "mitigation": "Prioritize selling eligible inventory or tightening buyer payment terms before opening new purchase commitments.",
                }
            )

    # 3. Inventory Underwater / Margin Risk
    for item in fin_summary["breakEvenByProduct"]:
        if item["estimatedMarginPct"] is not None and item["estimatedMarginPct"] < 0:
            loss = round((item["referenceSellingPrice"] - item["breakEvenPrice"]) * item["quantity"], 2)
            risks.append(
                {
                    "category": "Inventory Break-Even Risk",
                    "severity": "high",
                    "affectedEntity": f"{item['productCode'].upper()} Stock ({item['quantity']:,.0f} {fin_summary['unit']})",
                    "financialImpact": abs(loss),
                    "metricValue": f"Break-even {item['breakEvenPrice']} vs Offer {item['referenceSellingPrice']}",
                    "explanation": f"Current reference exit price sits below landed break-even cost ({item['estimatedMarginPct']:.2f}% margin).",
                    "mitigation": "Review operational cost drivers, negotiate higher-netback buyer offers, or hold if validated forecast supports recovery.",
                }
            )

    # 4. Contract Deadline Risk
    now_dt = datetime.now(timezone.utc)
    for c in contracts:
        if c.delivery_deadline:
            try:
                dl = datetime.strptime(c.delivery_deadline[:10], "%Y-%m-%d").replace(tzinfo=timezone.utc)
                days_left = (dl - now_dt).days
                if days_left <= 10:
                    risks.append(
                        {
                            "category": "Contract Delivery Risk",
                            "severity": "critical" if days_left <= 3 else "medium",
                            "affectedEntity": f"{c.contract_type.upper()} · {c.counterparty_name}",
                            "financialImpact": round(c.quantity * c.contract_price, 2),
                            "metricValue": f"Overdue by {abs(days_left)}d" if days_left < 0 else f"Due in {days_left}d",
                            "explanation": f"Contract with {c.counterparty_name} for {c.quantity:,.0f} {c.unit} of {c.product_code} is due {c.delivery_deadline}.",
                            "mitigation": "Confirm terminal loading slots, transport dispatch, and customs clearance immediately.",
                        }
                    )
            except ValueError:
                pass

    # 5. Supplier & Buyer Offer Expiry Risk
    for s in suppliers:
        if s.offer_validity:
            try:
                vd = datetime.strptime(s.offer_validity[:10], "%Y-%m-%d").replace(tzinfo=timezone.utc)
                days_left = (vd - now_dt).days
                if -2 <= days_left <= 5:
                    risks.append(
                        {
                            "category": "Supplier Offer Expiry Risk",
                            "severity": "medium",
                            "affectedEntity": f"Supplier: {s.name}",
                            "financialImpact": round(s.available_quantity * s.offer_price, 2),
                            "metricValue": "Expiring Today" if days_left <= 0 else f"Expires in {days_left}d",
                            "explanation": f"Supplier quote from {s.name} at {s.offer_price} {s.currency}/{s.unit} expires {s.offer_validity}.",
                            "mitigation": "Compare landed cost against forecast before quote expiration.",
                        }
                    )
            except ValueError:
                pass

    for b in buyers:
        if b.offer_validity:
            try:
                vd = datetime.strptime(b.offer_validity[:10], "%Y-%m-%d").replace(tzinfo=timezone.utc)
                days_left = (vd - now_dt).days
                if -2 <= days_left <= 5:
                    risks.append(
                        {
                            "category": "Buyer Offer Expiry Risk",
                            "severity": "medium",
                            "affectedEntity": f"Buyer: {b.name}",
                            "financialImpact": round(b.required_quantity * b.offered_price, 2),
                            "metricValue": "Expiring Today" if days_left <= 0 else f"Expires in {days_left}d",
                            "explanation": f"Buyer bid from {b.name} at {b.offered_price} {b.currency}/{b.unit} expires {b.offer_validity}.",
                            "mitigation": "Evaluate net margin against break-even before buyer bid lapses.",
                        }
                    )
            except ValueError:
                pass

    # 6. FX Exposure
    if fin_summary["fxProvenance"]:
        risks.append(
            {
                "category": "Currency & FX Conversion Risk",
                "severity": "low",
                "affectedEntity": ", ".join(f["pair"] for f in fin_summary["fxProvenance"]),
                "financialImpact": None,
                "metricValue": f"{len(fin_summary['fxProvenance'])} active FX pair(s)",
                "explanation": "Portfolio positions or benchmark quotes span multiple currencies; FX moves affect realized margins.",
                "mitigation": "Monitor daily FX updates and align supplier/buyer invoicing currencies where feasible.",
            }
        )

    # Persist snapshot of latest risk assessments for company
    if company_id > 0:
        db.query(RiskAssessmentRecord).filter(RiskAssessmentRecord.company_id == company_id).delete()
        for r in risks:
            db.add(
                RiskAssessmentRecord(
                    company_id=company_id,
                    category=r["category"],
                    severity=r["severity"],
                    affected_entity=r["affectedEntity"],
                    financial_impact=r["financialImpact"],
                    explanation=r["explanation"],
                    mitigation=r["mitigation"],
                    metric_value=r["metricValue"],
                )
            )
        db.commit()

    return risks
