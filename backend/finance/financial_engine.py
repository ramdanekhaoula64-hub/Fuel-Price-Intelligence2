import json
from collections import defaultdict

import plotly.graph_objects as go
from sqlalchemy.orm import Session

from backend.analysis.market_analysis import convert_price_value, get_latest_fx_map, get_product_densities
from backend.config import LITERS_PER_GALLON
from backend.database import Buyer, Company, CompanyFinancial, InventoryLot, OperationalCost


def convert_volume(qty: float, from_unit: str, to_unit: str, product_code: str, densities: dict[str, dict]) -> float:
    liters_per_mt = densities.get(product_code, {}).get("liters_per_mt", 1342.28 if product_code == "gasoline" else 1197.60)
    fu = from_unit.strip().lower()
    if fu in {"l", "liter", "litre"}:
        liters = qty
    elif fu in {"gal", "gallon"}:
        liters = qty * LITERS_PER_GALLON
    elif fu in {"mt", "t", "tonne"}:
        liters = qty * liters_per_mt
    else:
        liters = qty

    tu = to_unit.strip().lower()
    if tu in {"l", "liter", "litre"}:
        return liters
    if tu in {"gal", "gallon"}:
        return liters / LITERS_PER_GALLON
    if tu in {"mt", "t", "tonne"}:
        return liters / liters_per_mt
    return liters


def analyze_company_financials(db: Session, company_id: int) -> dict:
    company = db.query(Company).filter(Company.id == company_id).first()
    if not company:
        return {
            "hasCompanyProfile": False,
            "currency": "USD",
            "unit": "L",
            "totalCapital": 0.0,
            "availableCash": 0.0,
            "committedCapital": 0.0,
            "availableLiquidity": 0.0,
            "totalInventoryQuantity": 0.0,
            "totalPurchaseCost": 0.0,
            "totalOperationalLandedCost": 0.0,
            "totalAcquisitionCost": 0.0,
            "transportationCost": 0.0,
            "insuranceCost": 0.0,
            "storageCost": 0.0,
            "taxAndCustomsCost": 0.0,
            "financingCost": 0.0,
            "loadingOtherCost": 0.0,
            "estimatedSellingRevenue": 0.0,
            "grossProfit": 0.0,
            "netProfit": 0.0,
            "profitMarginPct": 0.0,
            "inventoryExposureValue": 0.0,
            "expectedProfitOrLoss": 0.0,
            "breakEvenByProduct": [],
            "fxProvenance": [],
            "plotlyCostFigure": None,
        }

    target_cur = company.preferred_currency or "USD"
    target_unit = company.preferred_unit or "L"
    fin = db.query(CompanyFinancial).filter(CompanyFinancial.company_id == company_id).first()
    lots = db.query(InventoryLot).filter(InventoryLot.company_id == company_id).all()
    op_costs = {o.product_code: o for o in db.query(OperationalCost).filter(OperationalCost.company_id == company_id).all()}
    buyers = db.query(Buyer).filter(Buyer.company_id == company_id, Buyer.status == "active").all()

    fx_map = get_latest_fx_map(db)
    densities = get_product_densities(db)
    fx_used: dict[str, dict] = {}

    def track_fx(from_cur: str) -> None:
        if from_cur != target_cur:
            r_from = fx_map.get(from_cur, {}).get("rate")
            r_to = fx_map.get(target_cur, {}).get("rate")
            if r_from and r_to and r_from > 0:
                info = fx_map.get(target_cur) or fx_map.get(from_cur) or {}
                fx_used[f"{from_cur}/{target_cur}"] = {
                    "pair": f"{from_cur}/{target_cur}",
                    "rate": round(r_to / r_from, 5),
                    "date": info.get("date", ""),
                    "source": info.get("source", "Recorded FX"),
                }

    total_qty = 0.0
    total_purchase = 0.0
    t_cost = i_cost = s_cost = tc_cost = f_cost = lo_cost = est_rev = 0.0
    by_product = defaultdict(lambda: {"qty": 0.0, "purchase": 0.0, "op": 0.0, "rev": 0.0, "has_sell": False})

    for lot in lots:
        track_fx(lot.currency)
        qty_u = convert_volume(lot.quantity, lot.unit, target_unit, lot.product_code, densities)
        p_unit, _, _ = convert_price_value(
            lot.purchase_price, lot.currency, target_cur, lot.unit, target_unit, lot.product_code, fx_map, densities
        )
        lot_purchase = qty_u * p_unit
        op = op_costs.get(lot.product_code)

        def conv_op(val: float) -> float:
            if not op or not val:
                return 0.0
            track_fx(op.currency)
            u_val, _, _ = convert_price_value(val, op.currency, target_cur, op.unit, target_unit, lot.product_code, fx_map, densities)
            return u_val * qty_u

        l_trans = conv_op(op.transportation if op else 0.0)
        l_ins = conv_op(op.insurance if op else 0.0)
        l_tax = conv_op((op.customs_duties + op.taxes) if op else 0.0)
        l_load = conv_op((op.loading_unloading + op.other_costs) if op else 0.0)

        lot_store_u, _, _ = convert_price_value(
            lot.storage_cost_per_unit_month or 0.0, lot.currency, target_cur, lot.unit, target_unit, lot.product_code, fx_map, densities
        )
        l_store = (lot_store_u * qty_u) + conv_op(op.storage if op else 0.0)
        explicit_fin = conv_op(op.financing if op else 0.0)
        l_fin = explicit_fin if explicit_fin > 0 else lot_purchase * ((fin.financing_cost_pct if fin else 0.0) / 100.0) * (30.0 / 365.0)
        lot_op_total = l_trans + l_ins + l_store + l_tax + l_load + l_fin

        sell_u = None
        if lot.expected_selling_price and lot.expected_selling_price > 0:
            sell_u, _, _ = convert_price_value(
                lot.expected_selling_price, lot.currency, target_cur, lot.unit, target_unit, lot.product_code, fx_map, densities
            )
        else:
            matching_buyers = [b for b in buyers if b.product_code == lot.product_code]
            if matching_buyers:
                best_b = []
                for b in matching_buyers:
                    track_fx(b.currency)
                    bu, _, _ = convert_price_value(b.offered_price, b.currency, target_cur, b.unit, target_unit, lot.product_code, fx_map, densities)
                    best_b.append(bu)
                sell_u = max(best_b)

        total_qty += qty_u
        total_purchase += lot_purchase
        t_cost += l_trans
        i_cost += l_ins
        s_cost += l_store
        tc_cost += l_tax
        f_cost += l_fin
        lo_cost += l_load
        if sell_u is not None:
            est_rev += qty_u * sell_u

        agg = by_product[lot.product_code]
        agg["qty"] += qty_u
        agg["purchase"] += lot_purchase
        agg["op"] += lot_op_total
        if sell_u is not None:
            agg["rev"] += qty_u * sell_u
            agg["has_sell"] = True

    total_op = t_cost + i_cost + s_cost + tc_cost + f_cost + lo_cost
    total_acq = total_purchase + total_op
    gross_profit = est_rev - total_purchase if est_rev > 0 else 0.0
    net_profit = est_rev - total_acq if est_rev > 0 else 0.0
    margin_pct = (net_profit / est_rev) * 100.0 if est_rev > 0 else 0.0

    avail_cash = fin.available_cash if fin else 0.0
    comm_cap = fin.committed_capital if fin else 0.0

    break_even = []
    for p_code, agg in by_product.items():
        qty = agg["qty"]
        landed_u = (agg["purchase"] + agg["op"]) / qty if qty > 0 else 0.0
        avg_p = agg["purchase"] / qty if qty > 0 else 0.0
        ref_sell = (agg["rev"] / qty) if (agg["has_sell"] and qty > 0) else None
        est_m = ((ref_sell - landed_u) / ref_sell) * 100.0 if (ref_sell and ref_sell > 0) else None
        break_even.append(
            {
                "productCode": p_code,
                "quantity": round(qty, 2),
                "avgPurchasePrice": round(avg_p, 4),
                "landedCostPerUnit": round(landed_u, 4),
                "breakEvenPrice": round(landed_u, 4),
                "referenceSellingPrice": round(ref_sell, 4) if ref_sell is not None else None,
                "estimatedMarginPct": round(est_m, 2) if est_m is not None else None,
            }
        )

    # Plotly Cost Breakdown Bar Figure
    labels = ["Purchase Cost", "Transportation", "Customs & Taxes", "Storage", "Financing", "Insurance & Loading"]
    vals = [
        round(total_purchase, 2),
        round(t_cost, 2),
        round(tc_cost, 2),
        round(s_cost, 2),
        round(f_cost, 2),
        round(i_cost + lo_cost, 2),
    ]
    fig = go.Figure(
        go.Bar(
            y=labels[::-1],
            x=vals[::-1],
            orientation="h",
            marker_color=["#15803d", "#7c3aed", "#2b4c7e", "#b45309", "#9a5b1f", "#2b231e"],
        )
    )
    fig.update_layout(
        title=dict(text="Landed Cost Structure", font=dict(size=14, color="#241d18")),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="#f7f3ea",
        font=dict(family="IBM Plex Mono, monospace", size=11, color="#4a3f36"),
        margin=dict(l=130, r=20, t=42, b=36),
        xaxis=dict(title=target_cur, gridcolor="#e2dacb"),
        yaxis=dict(gridcolor="#e2dacb"),
    )

    return {
        "hasCompanyProfile": True,
        "currency": target_cur,
        "unit": target_unit,
        "totalCapital": round(fin.total_capital if fin else 0.0, 2),
        "availableCash": round(avail_cash, 2),
        "committedCapital": round(comm_cap, 2),
        "availableLiquidity": round(max(0.0, avail_cash - comm_cap), 2),
        "totalInventoryQuantity": round(total_qty, 2),
        "totalPurchaseCost": round(total_purchase, 2),
        "totalOperationalLandedCost": round(total_op, 2),
        "totalAcquisitionCost": round(total_acq, 2),
        "transportationCost": round(t_cost, 2),
        "insuranceCost": round(i_cost, 2),
        "storageCost": round(s_cost, 2),
        "taxAndCustomsCost": round(tc_cost, 2),
        "financingCost": round(f_cost, 2),
        "loadingOtherCost": round(lo_cost, 2),
        "estimatedSellingRevenue": round(est_rev, 2),
        "grossProfit": round(gross_profit, 2),
        "netProfit": round(net_profit, 2),
        "profitMarginPct": round(margin_pct, 2),
        "inventoryExposureValue": round(total_acq, 2),
        "expectedProfitOrLoss": round(net_profit, 2),
        "breakEvenByProduct": break_even,
        "fxProvenance": list(fx_used.values()),
        "plotlyCostFigure": json.loads(fig.to_json()),
    }
