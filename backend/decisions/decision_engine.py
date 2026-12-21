import json

from sqlalchemy.orm import Session

from backend.analysis.market_analysis import convert_price_value, get_latest_fx_map, get_product_densities
from backend.database import Buyer, Company, CompanyFinancial, MarketPrice, OperationalCost, RecommendationRecord, Supplier
from backend.finance.financial_engine import analyze_company_financials, convert_volume
from backend.forecasting.forecast_engine import run_forecast_engine


def generate_trading_decisions(db: Session, company_id: int, market_code: str, country_code: str) -> dict:
    company = db.query(Company).filter(Company.id == company_id).first()
    if not company:
        return {"hasCompanyProfile": False, "recommendations": []}

    target_cur = company.preferred_currency or "USD"
    target_unit = company.preferred_unit or "L"
    fin_summary = analyze_company_financials(db, company_id)
    fin = db.query(CompanyFinancial).filter(CompanyFinancial.company_id == company_id).first()
    suppliers = db.query(Supplier).filter(Supplier.company_id == company_id, Supplier.status == "active").all()
    buyers = db.query(Buyer).filter(Buyer.company_id == company_id, Buyer.status == "active").all()
    op_costs = {o.product_code: o for o in db.query(OperationalCost).filter(OperationalCost.company_id == company_id).all()}

    fx_map = get_latest_fx_map(db)
    densities = get_product_densities(db)
    recommendations: list[dict] = []

    db.query(RecommendationRecord).filter(RecommendationRecord.company_id == company_id).delete()

    for product_code in ("gasoline", "diesel"):
        avail_types = [
            r[0]
            for r in db.query(MarketPrice.price_type)
            .filter(
                MarketPrice.market_code == market_code,
                MarketPrice.country_code == country_code,
                MarketPrice.product_code == product_code,
            )
            .distinct()
            .all()
        ]
        pref_type = next((pt for pt in ("spot", "wholesale", "ex_tax", "retail") if pt in avail_types), "retail")

        fc = run_forecast_engine(
            db, market_code, country_code, product_code, pref_type, target_cur, target_unit, horizon_days=30
        )

        latest_mkt = fc["historical"][-1]["price"] if fc["historical"] else None
        base_sc = next((s for s in fc["scenarios"] if s["type"] == "base"), None)
        bull_sc = next((s for s in fc["scenarios"] if s["type"] == "bullish"), None)
        bear_sc = next((s for s in fc["scenarios"] if s["type"] == "bearish"), None)

        op = op_costs.get(product_code)
        op_per_unit = 0.0
        if op:
            raw_op = (
                op.transportation
                + op.insurance
                + op.storage
                + op.customs_duties
                + op.taxes
                + op.financing
                + op.loading_unloading
                + op.other_costs
            )
            op_per_unit, _, _ = convert_price_value(raw_op, op.currency, target_cur, op.unit, target_unit, product_code, fx_map, densities)

        prod_suppliers = []
        for s in suppliers:
            if s.product_code != product_code:
                continue
            u_price, _, _ = convert_price_value(s.offer_price, s.currency, target_cur, s.unit, target_unit, product_code, fx_map, densities)
            qty = convert_volume(s.available_quantity, s.unit, target_unit, product_code, densities)
            prod_suppliers.append({"obj": s, "normPrice": u_price, "normQty": qty, "landedUnit": u_price + op_per_unit})
        prod_suppliers.sort(key=lambda x: x["landedUnit"])

        prod_buyers = []
        for b in buyers:
            if b.product_code != product_code:
                continue
            u_price, _, _ = convert_price_value(b.offered_price, b.currency, target_cur, b.unit, target_unit, product_code, fx_map, densities)
            qty = convert_volume(b.required_quantity, b.unit, target_unit, product_code, densities)
            prod_buyers.append({"obj": b, "normPrice": u_price, "normQty": qty})
        prod_buyers.sort(key=lambda x: x["normPrice"], reverse=True)

        stock_info = next((b for b in fin_summary["breakEvenByProduct"] if b["productCode"] == product_code), None)
        stock_qty = stock_info["quantity"] if stock_info else 0.0
        stock_be = stock_info["breakEvenPrice"] if stock_info else 0.0

        best_sup = prod_suppliers[0] if prod_suppliers else None
        best_buy = prod_buyers[0] if prod_buyers else None

        target_margin = fin.target_margin_pct if fin else 5.0
        max_budget = min(
            fin_summary["availableLiquidity"],
            fin.max_investment if (fin and fin.max_investment > 0) else fin_summary["availableLiquidity"],
        )
        risk_tol = fin.risk_tolerance if fin else "moderate"

        fc_pct = base_sc["pctChange"] if base_sc else 0.0
        mape = fc["bestMetrics"]["mape"] if fc["bestMetrics"] else 15.0
        confidence = "Low" if (not fc["sufficientData"] or mape > 10.0) else "High" if mape <= 4.5 else "Moderate"

        action = "WAIT"
        suggested_qty = 0.0
        time_window = "Monitor next 7–14 days"
        est_cost = est_rev = est_net = 0.0
        reasons: list[str] = []
        risks: list[str] = []
        assumptions = [
            f"Operational landed cost add-on calculated at {op_per_unit:.4f} {target_cur}/{target_unit}.",
            f"Forecast basis: {country_code} {pref_type} series ({fc['observationsUsed']} observations, model: {fc['selectedModel']}).",
        ]
        invalidation: list[str] = []

        ref_exit = best_buy["normPrice"] if best_buy else (base_sc["endPrice"] if base_sc else (latest_mkt or 0.0))
        stock_margin = ((ref_exit - stock_be) / ref_exit) * 100.0 if (stock_qty > 0 and ref_exit > 0) else -999.0

        exp_sell_bm = best_buy["normPrice"] if best_buy else (base_sc["endPrice"] if base_sc else (latest_mkt or 0.0))
        buy_margin = ((exp_sell_bm - best_sup["landedUnit"]) / exp_sell_bm) * 100.0 if (best_sup and exp_sell_bm > 0) else -999.0

        if stock_qty > 0 and best_buy and stock_margin >= target_margin:
            sell_qty = min(stock_qty, best_buy["normQty"])
            is_partial = sell_qty < stock_qty and fc_pct > 1.5
            action = "PARTIAL SELL" if is_partial else "SELL"
            suggested_qty = round(sell_qty, 2)
            b_obj = best_buy["obj"]
            time_window = f"Before {b_obj.required_delivery_date}" if b_obj.required_delivery_date else "Immediate (Next 3–7 days)"
            est_cost = round(suggested_qty * stock_be, 2)
            est_rev = round(suggested_qty * best_buy["normPrice"], 2)
            est_net = round(est_rev - est_cost, 2)
            reasons.append(
                f"Active buyer ({b_obj.name}) offers {best_buy['normPrice']:.4f} {target_cur}/{target_unit}, yielding {stock_margin:.2f}% net margin above landed break-even ({stock_be:.4f})."
            )
            reasons.append(
                f"Forecast indicates {fc_pct:+.2f}% drift; retaining remaining {stock_qty - sell_qty:,.0f} {target_unit} balances profit capture and upside."
                if is_partial
                else f"Securing contracted margin protects equity against bearish scenario ({bear_sc['pctChange'] if bear_sc else 0}%)."
            )
            invalidation.append(f"Buyer bid from {b_obj.name} expires or drops below break-even ({stock_be:.4f} {target_cur}/{target_unit}).")

        elif best_sup and max_budget > 0 and buy_margin >= target_margin and (fc_pct >= -1.0 or best_buy is not None):
            max_aff = max_budget / best_sup["landedUnit"] if best_sup["landedUnit"] > 0 else 0.0
            cap_ratio = 0.5 if risk_tol == "conservative" else 0.75 if risk_tol == "moderate" else 1.0
            raw_qty = min(best_sup["normQty"], max_aff * cap_ratio, best_buy["normQty"] if best_buy else float("inf"))
            if raw_qty > 0:
                action = "PARTIAL BUY" if (raw_qty < best_sup["normQty"] * 0.9 or risk_tol == "conservative") else "BUY"
                suggested_qty = round(raw_qty, 2)
                s_obj = best_sup["obj"]
                time_window = f"Prior to {s_obj.offer_validity}" if s_obj.offer_validity else "Next 5–10 days"
                est_cost = round(suggested_qty * best_sup["landedUnit"], 2)
                est_rev = round(suggested_qty * exp_sell_bm, 2)
                est_net = round(est_rev - est_cost, 2)
                reasons.append(
                    f"Supplier {s_obj.name} landed cost ({best_sup['landedUnit']:.4f} {target_cur}/{target_unit}) sits {buy_margin:.2f}% below expected realization ({exp_sell_bm:.4f})."
                )
                reasons.append(
                    f"Liquidity verified: commitment ({est_cost:,.2f} {target_cur}) stays within free liquidity ({fin_summary['availableLiquidity']:,.2f} {target_cur}) and {risk_tol} risk bounds."
                )
                invalidation.append(
                    f"Free liquidity drops below {est_cost:,.2f} {target_cur} or forecast falls below {best_sup['landedUnit'] * (1 + target_margin / 100):.4f}."
                )

        elif stock_qty > 0:
            action = "HOLD"
            suggested_qty = round(stock_qty, 2)
            time_window = "Hold 14–30 days & monitor buyer bids"
            est_cost = round(stock_qty * stock_be, 2)
            est_rev = round(stock_qty * ref_exit, 2)
            est_net = round(est_rev - est_cost, 2)
            reasons.append(
                f"Inventory break-even ({stock_be:.4f} {target_cur}/{target_unit}) does not reach target {target_margin:.1f}% margin at current exit bids."
            )
            reasons.append(
                f"30-day {fc['selectedModel']} path projects {fc_pct:+.2f}% move (Bullish: {bull_sc['pctChange'] if bull_sc else 0:+.2f}%)."
                if fc["sufficientData"]
                else "Awaiting sufficient historical data and stronger buyer offers."
            )
            invalidation.append(
                f"Bearish pressure pushes market below {bear_sc['endPrice']:.4f} {target_cur}/{target_unit} or storage costs erode remaining margin."
                if bear_sc
                else "Material negative margin deterioration."
            )
        else:
            action = "WAIT"
            time_window = "Await viable supplier/buyer spread"
            if not best_sup:
                reasons.append("No active supplier offers recorded for this product; add supplier offers in Trader Profile.")
            elif max_budget <= 0:
                reasons.append("Free uncommitted liquidity is zero or negative; cannot fund physical purchase safely.")
            else:
                reasons.append(
                    f"Best supplier landed cost ({best_sup['landedUnit']:.4f}) does not satisfy target {target_margin:.1f}% margin."
                )
            invalidation.append("New supplier offer or buyer bid establishes net margin above target threshold.")

        if not fc["sufficientData"]:
            risks.append("Historical forecast data insufficient (<8 points); decision relies on current cost/offer spread.")
        else:
            risks.append(f"Forecast uncertainty (MAPE {mape:.2f}%); bearish 30-day case projects {bear_sc['pctChange'] if bear_sc else 0}%.")
        if op_per_unit == 0:
            risks.append("No operational costs configured for this product; landed cost equals offer price until transport/duties are entered.")

        alternatives = [
            {
                "strategy": "Staged Split Execution (50% Now / 50% in 14d)",
                "expectedNetProfit": round(est_net * 0.85, 2),
                "summary": "Mitigates entry/exit timing risk while keeping 50% cash liquidity buffer.",
            },
            {
                "strategy": "Wait 14 Days for Trend Confirmation",
                "expectedNetProfit": round(
                    (exp_sell_bm - (best_sup["landedUnit"] if best_sup else stock_be) * (1 + ((bear_sc["pctChange"] if bear_sc else 0) / 100.0)))
                    * suggested_qty
                    * 0.5,
                    2,
                )
                if est_cost > 0
                else 0.0,
                "summary": "Captures lower replacement cost if bearish scenario unfolds, risking offer expiration.",
            },
        ]

        rec_obj = {
            "productCode": product_code,
            "marketCode": market_code,
            "countryCode": country_code,
            "action": action,
            "suggestedQuantity": suggested_qty,
            "unit": target_unit,
            "timeWindow": time_window,
            "estimatedPurchaseCost": est_cost,
            "estimatedSellingRevenue": est_rev,
            "estimatedNetProfit": est_net,
            "confidenceLevel": confidence,
            "reasons": reasons,
            "risks": risks,
            "assumptions": assumptions,
            "invalidationConditions": invalidation,
            "alternatives": alternatives,
        }
        recommendations.append(rec_obj)

        db.add(
            RecommendationRecord(
                company_id=company_id,
                market_code=market_code,
                country_code=country_code,
                product_code=product_code,
                action=action,
                suggested_quantity=suggested_qty,
                unit=target_unit,
                time_window=time_window,
                est_purchase_cost=est_cost,
                est_selling_revenue=est_rev,
                est_net_profit=est_net,
                confidence_level=confidence,
                reasons_json=json.dumps(reasons),
                risks_json=json.dumps(risks),
                invalidation_conditions_json=json.dumps(invalidation),
                alternatives_json=json.dumps(alternatives),
            )
        )

    db.commit()
    return {"hasCompanyProfile": True, "recommendations": recommendations}
