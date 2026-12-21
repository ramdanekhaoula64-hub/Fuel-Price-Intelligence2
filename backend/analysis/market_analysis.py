import json
from datetime import datetime, timezone
from typing import Optional

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from scipy import stats
from sklearn.ensemble import IsolationForest
from sqlalchemy.orm import Session

from backend.config import LITERS_PER_GALLON, PRODUCT_DENSITIES
from backend.database import ExchangeRate, MarketPrice, Product


def get_latest_fx_map(db: Session) -> dict[str, dict]:
    rows = (
        db.query(ExchangeRate)
        .filter(ExchangeRate.base_currency == "USD")
        .order_by(ExchangeRate.observation_date.desc())
        .all()
    )
    fx: dict[str, dict] = {
        "USD": {
            "rate": 1.0,
            "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            "source": "Base Currency (USD)",
        }
    }
    for r in rows:
        if r.target_currency not in fx:
            fx[r.target_currency] = {
                "rate": float(r.rate),
                "date": r.observation_date,
                "source": r.source_name,
            }
    return fx


def get_product_densities(db: Session) -> dict[str, dict]:
    densities = {k: dict(v) for k, v in PRODUCT_DENSITIES.items()}
    for p in db.query(Product).all():
        densities[p.code] = {
            "density_kg_per_l": float(p.density_kg_per_l),
            "liters_per_mt": float(p.liters_per_mt),
        }
    return densities


def convert_price_value(
    price: float,
    from_cur: str,
    to_cur: str,
    from_unit: str,
    to_unit: str,
    product_code: str,
    fx_map: dict[str, dict],
    densities: dict[str, dict],
) -> tuple[float, float, bool]:
    fx_factor = 1.0
    converted = True
    if from_cur != to_cur:
        r_from = fx_map.get(from_cur, {}).get("rate")
        r_to = fx_map.get(to_cur, {}).get("rate")
        if r_from and r_to and r_from > 0:
            fx_factor = r_to / r_from
        else:
            converted = False

    liters_per_mt = densities.get(product_code, {}).get("liters_per_mt", 1342.28 if product_code == "gasoline" else 1197.60)

    def to_per_liter(val: float, u: str) -> float:
        ul = u.strip().lower()
        if ul in {"l", "liter", "litre"}:
            return val
        if ul in {"gal", "gallon"}:
            return val / LITERS_PER_GALLON
        if ul in {"mt", "t", "tonne"}:
            return val / liters_per_mt
        if ul in {"1000l", "1000 l"}:
            return val / 1000.0
        return val

    def from_per_liter(val_l: float, u: str) -> float:
        ul = u.strip().lower()
        if ul in {"l", "liter", "litre"}:
            return val_l
        if ul in {"gal", "gallon"}:
            return val_l * LITERS_PER_GALLON
        if ul in {"mt", "t", "tonne"}:
            return val_l * liters_per_mt
        return val_l

    per_l = to_per_liter(price * fx_factor, from_unit)
    final_val = from_per_liter(per_l, to_unit)
    return round(float(final_val), 4), round(float(fx_factor), 6), converted


def query_normalized_market_prices(
    db: Session,
    markets: Optional[list[str]] = None,
    countries: Optional[list[str]] = None,
    products: Optional[list[str]] = None,
    price_types: Optional[list[str]] = None,
    target_currency: str = "USD",
    target_unit: str = "L",
) -> dict:
    q = db.query(MarketPrice)
    if markets:
        q = q.filter(MarketPrice.market_code.in_(markets))
    if countries:
        q = q.filter(MarketPrice.country_code.in_(countries))
    if products:
        q = q.filter(MarketPrice.product_code.in_(products))
    if price_types:
        q = q.filter(MarketPrice.price_type.in_(price_types))
    rows = q.order_by(MarketPrice.observation_date.asc()).all()

    fx_map = get_latest_fx_map(db)
    densities = get_product_densities(db)
    fx_used: dict[str, dict] = {}
    observations: list[dict] = []

    for r in rows:
        norm_price, fx_applied, converted = convert_price_value(
            r.price, r.currency, target_currency, r.unit, target_unit, r.product_code, fx_map, densities
        )
        if r.currency != target_currency and converted:
            pair = f"{r.currency}/{target_currency}"
            info = fx_map.get(target_currency) or fx_map.get(r.currency) or {}
            fx_used[pair] = {
                "pair": pair,
                "rate": fx_applied,
                "date": info.get("date", r.observation_date),
                "source": info.get("source", "Recorded FX"),
            }
        observations.append(
            {
                "id": r.id,
                "country_code": r.country_code,
                "market_code": r.market_code,
                "product_code": r.product_code,
                "price": r.price,
                "currency": r.currency,
                "unit": r.unit,
                "price_type": r.price_type,
                "observation_date": r.observation_date,
                "publication_date": r.publication_date,
                "retrieval_date": r.retrieval_date,
                "source_code": r.source_code,
                "source_url": r.source_url,
                "notes": r.notes,
                "normalized_price": norm_price,
                "normalized_currency": target_currency if converted else r.currency,
                "normalized_unit": target_unit,
                "fx_rate_applied": fx_applied,
            }
        )

    return {
        "observations": observations,
        "context": {
            "targetCurrency": target_currency,
            "targetUnit": target_unit,
            "fxRatesUsed": list(fx_used.values()),
            "densityUsedKgPerL": {k: v["density_kg_per_l"] for k, v in densities.items()},
        },
    }


def _series_df(observations: list[dict]) -> pd.DataFrame:
    if not observations:
        return pd.DataFrame(columns=["date", "value"])
    df = pd.DataFrame([{"date": o["observation_date"], "value": float(o["normalized_price"])} for o in observations])
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").drop_duplicates(subset=["date"], keep="last").reset_index(drop=True)
    return df


def compute_descriptive_stats(df: pd.DataFrame) -> Optional[dict]:
    if df.empty:
        return None
    s = df["value"]
    q1 = float(s.quantile(0.25))
    q3 = float(s.quantile(0.75))
    first = float(s.iloc[0])
    latest = float(s.iloc[-1])
    return {
        "count": int(len(s)),
        "mean": round(float(s.mean()), 4),
        "median": round(float(s.median()), 4),
        "min": round(float(s.min()), 4),
        "max": round(float(s.max()), 4),
        "stdDev": round(float(s.std(ddof=1)) if len(s) > 1 else 0.0, 4),
        "variance": round(float(s.var(ddof=1)) if len(s) > 1 else 0.0, 6),
        "q1": round(q1, 4),
        "q3": round(q3, 4),
        "iqr": round(q3 - q1, 4),
        "range": round(float(s.max() - s.min()), 4),
        "pctChange": round(((latest - first) / first) * 100.0, 2) if first > 0 else 0.0,
        "latestPrice": round(latest, 4),
        "latestDate": df["date"].iloc[-1].strftime("%Y-%m-%d"),
    }


def compute_trend_analysis(df: pd.DataFrame) -> Optional[dict]:
    if len(df) < 3:
        return None
    s = df["value"]
    n = len(df)
    reg_slice = s.iloc[-min(n, 26) :].to_numpy()
    x = np.arange(len(reg_slice))
    res = stats.linregress(x, reg_slice)
    slope = float(res.slope)
    r_sq = float(res.rvalue**2) if not np.isnan(res.rvalue) else 0.0
    y_mean = float(np.mean(reg_slice)) or 1.0
    norm_slope_pct = (slope / y_mean) * 100.0

    direction = "rising" if norm_slope_pct > 0.15 else "falling" if norm_slope_pct < -0.15 else "sideways"
    strength = "strong" if r_sq >= 0.55 else "moderate" if r_sq >= 0.25 else "weak"

    def pct_lb(k: int) -> float:
        if n <= k:
            return 0.0
        prev = float(s.iloc[-1 - k])
        curr = float(s.iloc[-1])
        return round(((curr - prev) / prev) * 100.0, 2) if prev > 0 else 0.0

    sma_short = s.rolling(4).mean()
    sma_med = s.rolling(12).mean()
    sma_long = s.rolling(26).mean()

    return {
        "direction": direction,
        "strength": strength,
        "slopePerStep": round(slope, 5),
        "rSquared": round(r_sq, 3),
        "shortTermChangePct": pct_lb(min(4, n - 1)),
        "mediumTermChangePct": pct_lb(min(12, n - 1)),
        "longTermChangePct": pct_lb(min(26, n - 1)),
        "smaShort": [
            {"date": d.strftime("%Y-%m-%d"), "value": round(float(v), 4) if pd.notnull(v) else None}
            for d, v in zip(df["date"], sma_short)
        ],
        "smaMedium": [
            {"date": d.strftime("%Y-%m-%d"), "value": round(float(v), 4) if pd.notnull(v) else None}
            for d, v in zip(df["date"], sma_med)
        ],
        "smaLong": [
            {"date": d.strftime("%Y-%m-%d"), "value": round(float(v), 4) if pd.notnull(v) else None}
            for d, v in zip(df["date"], sma_long)
        ],
    }


def compute_volatility_analysis(df: pd.DataFrame) -> Optional[dict]:
    if len(df) < 5:
        return None
    rets = df["value"].pct_change().dropna()
    if len(rets) < 3:
        return None

    period_vol = float(rets.std(ddof=1))
    avg_days = max(1.0, (df["date"].iloc[-1] - df["date"].iloc[0]).days / max(1, len(df) - 1))
    periods_per_year = 252.0 if avg_days <= 2.0 else 52.0
    ann_vol = period_vol * np.sqrt(periods_per_year)
    mean_price = float(df["value"].mean()) or 1.0
    cv = (float(df["value"].std(ddof=1)) / mean_price) * 100.0

    rolling_vol = rets.rolling(8).std(ddof=1) * 100.0
    valid_vols = rolling_vol.dropna()
    med_vol = float(valid_vols.median()) if not valid_vols.empty else period_vol * 100.0

    rolling_list = []
    high_vol_periods = []
    for idx, v in rolling_vol.items():
        d_str = df["date"].iloc[idx].strftime("%Y-%m-%d")
        is_hv = bool(pd.notnull(v) and float(v) > med_vol * 1.45)
        val_clean = round(float(v), 2) if pd.notnull(v) else None
        rolling_list.append({"date": d_str, "volPct": val_clean, "isHighVol": is_hv})
        if is_hv and val_clean is not None:
            high_vol_periods.append({"date": d_str, "volPct": val_clean})

    return {
        "periodVolatilityPct": round(period_vol * 100.0, 2),
        "annualizedVolatilityPct": round(ann_vol * 100.0, 2),
        "coefficientOfVariationPct": round(cv, 2),
        "rollingVolatility": rolling_list,
        "highVolatilityPeriods": high_vol_periods,
    }


def detect_anomalies_ml(df: pd.DataFrame, z_threshold: float = 2.4) -> list[dict]:
    if len(df) < 8:
        return []
    work = df.copy()
    work["ret"] = work["value"].pct_change().fillna(0.0)
    work["roll_med"] = work["value"].rolling(5, center=True, min_periods=1).median()
    work["local_dev"] = (work["value"] - work["roll_med"]).abs() / work["roll_med"].replace(0, np.nan)
    work["local_dev"] = work["local_dev"].fillna(0.0)

    # 1. Statistical Z-score on returns
    ret_std = float(work["ret"].std(ddof=1)) or 0.01
    ret_mean = float(work["ret"].mean())
    work["z_score"] = ((work["ret"] - ret_mean) / ret_std).abs()

    # 2. IQR Fence
    q1 = float(work["value"].quantile(0.25))
    q3 = float(work["value"].quantile(0.75))
    iqr = q3 - q1
    lower_f = q1 - 1.5 * iqr
    upper_f = q3 + 1.5 * iqr

    # 3. Scikit-learn Isolation Forest on [return, local_dev]
    features = work[["ret", "local_dev"]].to_numpy()
    iso = IsolationForest(contamination=0.06, random_state=42)
    preds = iso.fit_predict(features)
    scores = -iso.decision_function(features)

    anomalies: list[dict] = []
    for i in range(1, len(work)):
        row = work.iloc[i]
        z_val = float(row["z_score"])
        iqr_flag = bool(iqr > 0 and (row["value"] < lower_f or row["value"] > upper_f))
        iso_flag = bool(preds[i] == -1)

        if z_val >= z_threshold or (iso_flag and z_val >= 1.5) or (iqr_flag and z_val >= 1.6):
            methods = []
            if z_val >= z_threshold:
                methods.append("Z-Score")
            if iso_flag:
                methods.append("IsolationForest")
            if iqr_flag:
                methods.append("IQR")
            direction = "spike" if float(row["ret"]) >= 0 else "drop"
            anomalies.append(
                {
                    "date": row["date"].strftime("%Y-%m-%d"),
                    "price": round(float(row["value"]), 4),
                    "zScore": round(z_val, 2),
                    "iqrFlag": iqr_flag,
                    "isolationScore": round(float(scores[i]), 3),
                    "method": " + ".join(methods),
                    "reason": f"Unusual period {direction} ({float(row['ret']) * 100:.2f}%, z={z_val:.2f}) detected via {' & '.join(methods)}.",
                }
            )
    return anomalies


def detect_market_regimes(df: pd.DataFrame) -> list[dict]:
    if len(df) < 4:
        return [{"date": d.strftime("%Y-%m-%d"), "price": float(v), "regime": "stable"} for d, v in zip(df["date"], df["value"])]
    vol = compute_volatility_analysis(df)
    hv_dates = {p["date"] for p in (vol["highVolatilityPeriods"] if vol else [])}
    chg_4 = df["value"].pct_change(4) * 100.0

    out = []
    for idx, (d, v) in enumerate(zip(df["date"], df["value"])):
        d_str = d.strftime("%Y-%m-%d")
        if d_str in hv_dates:
            regime = "high_volatility"
        else:
            c = chg_4.iloc[idx]
            if pd.notnull(c) and c > 2.0:
                regime = "rising"
            elif pd.notnull(c) and c < -2.0:
                regime = "falling"
            else:
                regime = "stable"
        out.append({"date": d_str, "price": round(float(v), 4), "regime": regime})
    return out


def compute_correlations_scipy(df_a: pd.DataFrame, df_b: pd.DataFrame) -> dict:
    if df_a.empty or df_b.empty:
        return {
            "alignedObservations": 0,
            "pearson": 0.0,
            "spearman": 0.0,
            "kendall": 0.0,
            "interpretation": "Insufficient overlapping observations to compute correlation.",
        }

    a = df_a.rename(columns={"value": "a"}).sort_values("date")
    b = df_b.rename(columns={"value": "b"}).sort_values("date")
    merged = pd.merge_asof(a, b, on="date", tolerance=pd.Timedelta("4D"), direction="nearest").dropna()

    if len(merged) < 4:
        return {
            "alignedObservations": int(len(merged)),
            "pearson": 0.0,
            "spearman": 0.0,
            "kendall": 0.0,
            "interpretation": "Insufficient date-aligned observations (<4) to compute correlation.",
        }

    x = merged["a"].to_numpy()
    y = merged["b"].to_numpy()
    pr = float(stats.pearsonr(x, y).statistic)
    sr = float(stats.spearmanr(x, y).statistic)
    kr = float(stats.kendalltau(x, y).statistic)
    for val_name, val in [("pr", pr), ("sr", sr), ("kr", kr)]:
        if np.isnan(val):
            if val_name == "pr":
                pr = 0.0
            elif val_name == "sr":
                sr = 0.0
            else:
                kr = 0.0

    abs_r = abs(pr)
    strength = "strong" if abs_r >= 0.75 else "moderate" if abs_r >= 0.45 else "weak"
    co_dir = "positive co-movement" if pr >= 0 else "inverse co-movement"

    return {
        "alignedObservations": int(len(merged)),
        "pearson": round(pr, 3),
        "spearman": round(sr, 3),
        "kendall": round(kr, 3),
        "interpretation": (
            f"Observed {strength} {co_dir} (Pearson r={pr:.2f}, Spearman ρ={sr:.2f}, Kendall τ={kr:.2f}) "
            f"across {len(merged)} date-aligned observations. Correlation reflects shared macro drivers and does not imply direct causation."
        ),
    }


def _skeuo_plotly_layout(title: str, yaxis_title: str) -> dict:
    return dict(
        title=dict(text=title, font=dict(family="Plus Jakarta Sans, sans-serif", size=14, color="#241d18")),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="#f7f3ea",
        font=dict(family="IBM Plex Mono, monospace", size=11, color="#4a3f36"),
        margin=dict(l=52, r=20, t=44, b=40),
        xaxis=dict(gridcolor="#e2dacb", zeroline=False),
        yaxis=dict(title=yaxis_title, gridcolor="#e2dacb", zeroline=False),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        hovermode="x unified",
    )


def build_monitor_plotly_charts(
    observations: list[dict],
    latest_snapshots: list[dict],
    currency: str,
    unit: str,
) -> dict:
    palette = ["#9a5b1f", "#2b4c7e", "#15803d", "#7c3aed", "#b91c1c", "#0f766e"]
    fig_ts = go.Figure()
    if observations:
        df = pd.DataFrame(observations)
        df["series_key"] = df["country_code"] + " · " + df["product_code"] + " (" + df["price_type"] + ")"
        for idx, (label, grp) in enumerate(df.groupby("series_key")):
            if idx >= 6:
                break
            g = grp.sort_values("observation_date").tail(70)
            fig_ts.add_trace(
                go.Scatter(
                    x=g["observation_date"].tolist(),
                    y=g["normalized_price"].tolist(),
                    mode="lines",
                    name=str(label),
                    line=dict(color=palette[idx % len(palette)], width=2.2),
                )
            )
    fig_ts.update_layout(**_skeuo_plotly_layout("Historical Price Movement", f"{currency}/{unit}"))

    fig_bar = go.Figure()
    if latest_snapshots:
        top = latest_snapshots[:10]
        labels = [f"{s['country_code']} · {s['product_code']} ({s['price_type']})" for s in top]
        vals = [s["normalized_price"] for s in top]
        fig_bar.add_trace(
            go.Bar(
                y=labels,
                x=vals,
                orientation="h",
                marker_color=[palette[i % len(palette)] for i in range(len(top))],
            )
        )
    fig_bar.update_layout(**_skeuo_plotly_layout("Latest Normalized Country Comparison", "Country · Product"))
    fig_bar.update_layout(xaxis_title=f"{currency}/{unit}", yaxis_title="", margin=dict(l=140, r=20, t=44, b=40))

    return {
        "timeSeriesFigure": json.loads(fig_ts.to_json()),
        "comparisonFigure": json.loads(fig_bar.to_json()),
    }


def run_market_intelligence(
    db: Session,
    market: str,
    country: str,
    product: str,
    price_type: str,
    compare_market: str,
    compare_country: str,
    compare_price_type: str,
    currency: str,
    unit: str,
) -> dict:
    primary = query_normalized_market_prices(
        db,
        markets=[market],
        countries=[country],
        products=[product],
        price_types=[price_type],
        target_currency=currency,
        target_unit=unit,
    )
    secondary = query_normalized_market_prices(
        db,
        markets=[compare_market],
        countries=[compare_country],
        products=[product],
        price_types=[compare_price_type],
        target_currency=currency,
        target_unit=unit,
    )
    gas_res = query_normalized_market_prices(
        db, markets=[market], countries=[country], products=["gasoline"], price_types=[price_type], target_currency=currency, target_unit=unit
    )
    diesel_res = query_normalized_market_prices(
        db, markets=[market], countries=[country], products=["diesel"], price_types=[price_type], target_currency=currency, target_unit=unit
    )

    df_p = _series_df(primary["observations"])
    df_s = _series_df(secondary["observations"])
    df_g = _series_df(gas_res["observations"])
    df_d = _series_df(diesel_res["observations"])

    desc = compute_descriptive_stats(df_p)
    trend = compute_trend_analysis(df_p)
    vol = compute_volatility_analysis(df_p)
    anomalies = detect_anomalies_ml(df_p)
    regimes = detect_market_regimes(df_p)
    cross_corr = compute_correlations_scipy(df_p, df_s)
    fuel_corr = compute_correlations_scipy(df_g, df_d)

    comp_desc = compute_descriptive_stats(df_s)
    comp_vol = compute_volatility_analysis(df_s)

    mismatch_warning = (
        f"Basis notice: Primary series is {price_type.upper()} while comparison series is {compare_price_type.upper()}. Spread reflects tax, duty, and market tier differences."
        if price_type != compare_price_type
        else None
    )

    # Build Plotly Intelligence Figure (Primary + 12-Period SMA + Benchmark + Anomalies)
    fig = go.Figure()
    if not df_p.empty:
        fig.add_trace(
            go.Scatter(
                x=df_p["date"].dt.strftime("%Y-%m-%d").tolist(),
                y=df_p["value"].round(4).tolist(),
                mode="lines",
                name=f"{country} {product} ({price_type})",
                line=dict(color="#9a5b1f", width=2.4),
            )
        )
    if trend:
        sma12 = [p for p in trend["smaMedium"] if p["value"] is not None]
        if sma12:
            fig.add_trace(
                go.Scatter(
                    x=[p["date"] for p in sma12],
                    y=[p["value"] for p in sma12],
                    mode="lines",
                    name="12-Period SMA",
                    line=dict(color="#15803d", width=1.8, dash="dash"),
                )
            )
    if not df_s.empty:
        fig.add_trace(
            go.Scatter(
                x=df_s["date"].dt.strftime("%Y-%m-%d").tolist(),
                y=df_s["value"].round(4).tolist(),
                mode="lines",
                name=f"{compare_country} {product} ({compare_price_type})",
                line=dict(color="#2b4c7e", width=2.0),
            )
        )
    if anomalies:
        fig.add_trace(
            go.Scatter(
                x=[a["date"] for a in anomalies],
                y=[a["price"] for a in anomalies],
                mode="markers",
                name="Detected Anomaly",
                marker=dict(color="#b91c1c", size=9, line=dict(color="#faf7f1", width=1.5)),
            )
        )

    fig.update_layout(**_skeuo_plotly_layout(f"{country} {product.title()} vs {compare_country} Intelligence", f"{currency}/{unit}"))

    return {
        "context": primary["context"],
        "primaryMeta": {"market": market, "country": country, "product": product, "priceType": price_type},
        "compareMeta": {"market": compare_market, "country": compare_country, "product": product, "priceType": compare_price_type},
        "priceTypeMismatchWarning": mismatch_warning,
        "descriptive": desc,
        "trend": trend,
        "volatility": vol,
        "anomalies": anomalies,
        "regimes": regimes,
        "comparison": {
            "primaryLatest": desc["latestPrice"] if desc else None,
            "compareLatest": comp_desc["latestPrice"] if comp_desc else None,
            "spread": round(desc["latestPrice"] - comp_desc["latestPrice"], 4) if (desc and comp_desc) else None,
            "primaryVolatilityPct": vol["annualizedVolatilityPct"] if vol else None,
            "compareVolatilityPct": comp_vol["annualizedVolatilityPct"] if comp_vol else None,
            "crossCorrelation": cross_corr,
            "fuelCorrelation": fuel_corr,
        },
        "plotlyFigure": json.loads(fig.to_json()),
    }
