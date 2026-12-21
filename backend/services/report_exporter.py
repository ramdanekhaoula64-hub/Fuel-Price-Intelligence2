import io
from datetime import datetime, timezone

import openpyxl
import pandas as pd
from openpyxl.styles import Font
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from backend.analysis.market_analysis import query_normalized_market_prices
from backend.database import DataSource
from backend.decisions.decision_engine import generate_trading_decisions
from backend.finance.financial_engine import analyze_company_financials
from backend.forecasting.forecast_engine import run_forecast_engine
from backend.risk.risk_engine import evaluate_company_risks


def gather_report_data(
    db: Session,
    company_id: int,
    market: str,
    country: str,
    product: str,
    price_type: str,
    currency: str,
    unit: str,
) -> dict:
    mkt = query_normalized_market_prices(
        db,
        markets=[market],
        countries=[country],
        products=[product],
        price_types=[price_type],
        target_currency=currency,
        target_unit=unit,
    )
    obs_rows = [
        {
            "Date": o["observation_date"],
            "Country": o["country_code"],
            "Product": o["product_code"],
            "PriceType": o["price_type"],
            "Raw": f"{o['price']} {o['currency']}/{o['unit']}",
            "Normalized": f"{o['normalized_price']} {currency}/{unit}",
            "Source": o["source_code"],
        }
        for o in mkt["observations"][-25:]
    ]

    fc = run_forecast_engine(db, market, country, product, price_type, currency, unit, horizon_days=30)
    fc_rows = [
        {
            "Date": f["date"],
            "BaseForecast": f["predicted"],
            "Bullish_P85": f["bullish"],
            "Bearish_P15": f["bearish"],
            "Band_P10_P90": f"{f['lower']} - {f['upper']}",
        }
        for f in fc.get("forecast", [])
    ]
    sc_rows = [
        {
            "Scenario": s["type"].upper(),
            "EndPrice": s["endPrice"],
            "PctChange": f"{s['pctChange']}%",
            "Range": f"{s['expectedMin']} - {s['expectedMax']}",
            "Invalidation": s["invalidationConditions"],
        }
        for s in fc.get("scenarios", [])
    ]

    fin = analyze_company_financials(db, company_id) if company_id > 0 else None
    fin_rows = (
        [
            {
                "AvailableCash": fin["availableCash"],
                "AvailableLiquidity": fin["availableLiquidity"],
                "PurchaseCost": fin["totalPurchaseCost"],
                "OperationalCost": fin["totalOperationalLandedCost"],
                "TotalAcquisition": fin["totalAcquisitionCost"],
                "EstimatedRevenue": fin["estimatedSellingRevenue"],
                "NetProfit": fin["netProfit"],
                "MarginPct": f"{fin['profitMarginPct']}%",
            }
        ]
        if fin and fin["hasCompanyProfile"]
        else []
    )

    risks = evaluate_company_risks(db, company_id, market, country) if company_id > 0 else []
    risk_rows = [
        {
            "Category": r["category"],
            "Severity": r["severity"],
            "Affected": r["affectedEntity"],
            "Metric": r["metricValue"],
            "Mitigation": r["mitigation"],
        }
        for r in risks
    ]

    decs = generate_trading_decisions(db, company_id, market, country) if company_id > 0 else {"recommendations": []}
    rec_rows = [
        {
            "Product": d["productCode"],
            "Action": d["action"],
            "Quantity": f"{d['suggestedQuantity']} {d['unit']}",
            "Window": d["timeWindow"],
            "EstCost": d["estimatedPurchaseCost"],
            "EstRev": d["estimatedSellingRevenue"],
            "EstNetProfit": d["estimatedNetProfit"],
            "Confidence": d["confidenceLevel"],
        }
        for d in decs.get("recommendations", [])
    ]

    sources = [f"{s.name} ({s.status}, last sync: {s.last_success_at or 'N/A'})" for s in db.query(DataSource).all()]
    return {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "meta": f"Market: {market} | Country: {country} | Product: {product} ({price_type}) | Basis: {currency}/{unit}",
        "model_note": f"Forecast Model: {fc.get('selectedModel')} | {fc.get('validationMethod')}",
        "sources": " ; ".join(sources),
        "sections": {
            "Observed_Market_Prices": obs_rows,
            "Forecast_Estimates": fc_rows,
            "Market_Scenarios": sc_rows,
            "Company_Financials": fin_rows,
            "Risk_Assessments": risk_rows,
            "Trading_Recommendations": rec_rows,
        },
    }


def export_report_pdf(report: dict) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=32, rightMargin=32, topMargin=32, bottomMargin=32)
    styles = getSampleStyleSheet()
    story = [
        Paragraph("<b>FUEL PRICE INTELLIGENCE — Analytical & Trading Report</b>", styles["Title"]),
        Paragraph(report["meta"], styles["Normal"]),
        Paragraph(f"Generated: {report['generated_at']} | {report['model_note']}", styles["BodyText"]),
        Paragraph(f"Sources: {report['sources']}", styles["BodyText"]),
        Spacer(1, 12),
    ]

    for title, rows in report["sections"].items():
        if not rows:
            continue
        story.append(Paragraph(f"<b>{title.replace('_', ' ')}</b>", styles["Heading3"]))
        cols = list(rows[0].keys())
        data = [cols] + [[str(r.get(c, ""))[:48] for c in cols] for r in rows[:30]]
        tbl = Table(data, repeatRows=1)
        tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2b231e")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#d6ccba")),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#fcfaf5"), colors.HexColor("#f3eee5")]),
                ]
            )
        )
        story.append(tbl)
        story.append(Spacer(1, 10))

    doc.build(story)
    return buf.getvalue()


def export_report_excel(report: dict) -> bytes:
    wb = openpyxl.Workbook()
    meta_ws = wb.active
    meta_ws.title = "Metadata"
    meta_ws.append(["Field", "Value"])
    meta_ws.append(["System", "Fuel Price Intelligence"])
    meta_ws.append(["Scope", report["meta"]])
    meta_ws.append(["Model", report["model_note"]])
    meta_ws.append(["GeneratedAt", report["generated_at"]])
    meta_ws.append(["Sources", report["sources"]])
    meta_ws["A1"].font = Font(bold=True)
    meta_ws["B1"].font = Font(bold=True)

    for title, rows in report["sections"].items():
        if not rows:
            continue
        ws = wb.create_sheet(title=title[:31])
        cols = list(rows[0].keys())
        ws.append(cols)
        for cell in ws[1]:
            cell.font = Font(bold=True)
        for r in rows:
            ws.append([r.get(c, "") for c in cols])

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def export_report_csv(report: dict) -> bytes:
    lines = [
        f"# Fuel Price Intelligence Report | {report['meta']} | {report['generated_at']}",
        f"# {report['model_note']}",
    ]
    for title, rows in report["sections"].items():
        if not rows:
            continue
        lines.append(f"\n## {title}")
        df = pd.DataFrame(rows)
        lines.append(df.to_csv(index=False).strip())
    return "\n".join(lines).encode("utf-8")
