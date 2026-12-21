import json
import math
import warnings
from datetime import datetime, timedelta

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sqlalchemy.orm import Session
from statsmodels.tools.sm_exceptions import ConvergenceWarning
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.holtwinters import Holt
from statsmodels.tsa.statespace.sarimax import SARIMAX
from xgboost import XGBRegressor

from backend.analysis.market_analysis import query_normalized_market_prices
from backend.database import ForecastRun, ForecastValue, ScenarioRecord


def _naive_forecast(train: np.ndarray, horizon: int) -> np.ndarray:
    return np.full(horizon, float(train[-1]), dtype=float)


def _moving_average_forecast(train: np.ndarray, horizon: int, window: int = 4) -> np.ndarray:
    avg = float(np.mean(train[-min(window, len(train)) :]))
    return np.full(horizon, avg, dtype=float)


def _holt_forecast(train: np.ndarray, horizon: int) -> np.ndarray:
    if len(train) < 4 or float(np.std(np.diff(train))) < 1e-8:
        return _naive_forecast(train, horizon)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", ConvergenceWarning)
            model = Holt(train, damped_trend=True, initialization_method="estimated").fit(optimized=True)
            preds = np.asarray(model.forecast(horizon), dtype=float)
        if np.any(~np.isfinite(preds)):
            return _naive_forecast(train, horizon)
        return np.maximum(0.01, preds)
    except Exception:
        return _naive_forecast(train, horizon)


def _arima_forecast(train: np.ndarray, horizon: int) -> np.ndarray:
    if len(train) < 8 or float(np.std(np.diff(train))) < 1e-8:
        return _naive_forecast(train, horizon)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", ConvergenceWarning)
            fitted = ARIMA(
                train,
                order=(2, 1, 0),
                enforce_stationarity=False,
                enforce_invertibility=False,
            ).fit(method_kwargs={"maxiter": 300})
            if not fitted.mle_retvals.get("converged", True):
                fitted = ARIMA(
                    train,
                    order=(1, 1, 0),
                    enforce_stationarity=False,
                    enforce_invertibility=False,
                ).fit(method_kwargs={"maxiter": 300})
            preds = np.asarray(fitted.forecast(steps=horizon), dtype=float)
        if np.any(~np.isfinite(preds)):
            return _holt_forecast(train, horizon)
        return np.maximum(0.01, preds)
    except Exception:
        return _holt_forecast(train, horizon)


def _sarimax_forecast(train: np.ndarray, horizon: int) -> np.ndarray:
    if len(train) < 36 or float(np.std(np.diff(train))) < 1e-8:
        return _arima_forecast(train, horizon)
    try:
        # Require >= 2 full seasonal cycles before estimating seasonal lag (52w vs 12p)
        period = 52 if len(train) >= 110 else 12
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", ConvergenceWarning)
            fitted = SARIMAX(
                train,
                order=(1, 1, 0),
                seasonal_order=(1, 0, 0, period),
                enforce_stationarity=False,
                enforce_invertibility=False,
            ).fit(disp=False, maxiter=300)
            if not fitted.mle_retvals.get("converged", True):
                fitted = SARIMAX(
                    train,
                    order=(1, 1, 0),
                    seasonal_order=(1, 0, 0, period),
                    enforce_stationarity=False,
                    enforce_invertibility=False,
                ).fit(disp=False, method="powell", maxiter=400)
            preds = np.asarray(fitted.forecast(steps=horizon), dtype=float)
        if np.any(~np.isfinite(preds)):
            return _arima_forecast(train, horizon)
        return np.maximum(0.01, preds)
    except Exception:
        return _arima_forecast(train, horizon)


def _build_ml_features(series: list[float], idx: int) -> list[float]:
    p1 = series[idx - 1]
    p2 = series[idx - 2]
    p4 = series[max(0, idx - 4)]
    ma4 = float(np.mean(series[max(0, idx - 4) : idx]))
    ma8 = float(np.mean(series[max(0, idx - 8) : idx]))
    return [p1 - p2, p1 - p4, p1 - ma4, ma4 - ma8]


def _sklearn_or_xgb_forecast(train: np.ndarray, horizon: int, algo: str) -> np.ndarray:
    if len(train) < 16:
        return _holt_forecast(train, horizon)

    hist = train.tolist()
    X, y = [], []
    for i in range(8, len(hist)):
        X.append(_build_ml_features(hist, i))
        y.append(hist[i] - hist[i - 1])  # predict step delta to avoid bounded extrapolation

    X_arr = np.asarray(X, dtype=float)
    y_arr = np.asarray(y, dtype=float)

    if algo == "rf":
        reg = RandomForestRegressor(n_estimators=80, max_depth=4, random_state=42)
    elif algo == "xgb":
        reg = XGBRegressor(n_estimators=60, max_depth=3, learning_rate=0.1, random_state=42, verbosity=0)
    else:
        reg = GradientBoostingRegressor(n_estimators=60, max_depth=3, learning_rate=0.1, random_state=42)

    reg.fit(X_arr, y_arr)

    preds = []
    roll = list(hist)
    for _ in range(horizon):
        feat = np.asarray([_build_ml_features(roll, len(roll))], dtype=float)
        delta = float(reg.predict(feat)[0])
        nxt = max(0.01, roll[-1] + delta)
        preds.append(nxt)
        roll.append(nxt)
    return np.asarray(preds, dtype=float)


def run_forecast_engine(
    db: Session,
    market_code: str,
    country_code: str,
    product_code: str,
    price_type: str,
    target_currency: str,
    target_unit: str,
    horizon_days: int = 30,
) -> dict:
    res = query_normalized_market_prices(
        db,
        markets=[market_code],
        countries=[country_code],
        products=[product_code],
        price_types=[price_type],
        target_currency=target_currency,
        target_unit=target_unit,
    )
    obs = res["observations"]
    if not obs:
        return {
            "sufficientData": False,
            "limitationMessage": "No historical observations found for the selected market, country, product, and price type. Sync official data or upload CSV/Excel records first.",
            "marketCode": market_code,
            "countryCode": country_code,
            "productCode": product_code,
            "priceType": price_type,
            "currency": target_currency,
            "unit": target_unit,
            "dataFrequency": "irregular",
            "observationsUsed": 0,
            "selectedModel": "None",
            "selectionReason": "Insufficient historical data.",
            "validationMethod": "Walk-forward expanding window (not executed)",
            "bestMetrics": None,
            "candidateModels": [],
            "historical": [],
            "forecast": [],
            "scenarios": [],
            "plotlyFigure": None,
        }

    df = pd.DataFrame([{"date": o["observation_date"], "price": float(o["normalized_price"])} for o in obs])
    df["dt"] = pd.to_datetime(df["date"])
    df = df.sort_values("dt").drop_duplicates(subset=["date"], keep="last").reset_index(drop=True)

    if len(df) < 8:
        return {
            "sufficientData": False,
            "limitationMessage": f"Insufficient historical observations ({len(df)} found; at least 8 chronological points are required for walk-forward validation and 30-day forecasting).",
            "marketCode": market_code,
            "countryCode": country_code,
            "productCode": product_code,
            "priceType": price_type,
            "currency": target_currency,
            "unit": target_unit,
            "dataFrequency": "irregular",
            "observationsUsed": len(df),
            "selectedModel": "None (Insufficient Data)",
            "selectionReason": "Minimum 8 observations required to avoid unreliable extrapolation.",
            "validationMethod": "Walk-forward expanding window (not executed)",
            "bestMetrics": None,
            "candidateModels": [],
            "historical": [{"date": r["date"], "price": r["price"]} for _, r in df.iterrows()],
            "forecast": [],
            "scenarios": [],
            "plotlyFigure": None,
        }

    avg_days = max(1.0, (df["dt"].iloc[-1] - df["dt"].iloc[0]).days / max(1, len(df) - 1))
    data_freq = "daily" if avg_days <= 2.2 else "weekly" if avg_days <= 9.5 else "irregular"
    step_days = 1 if data_freq == "daily" else 7 if data_freq == "weekly" else int(round(avg_days))
    # Keep forecast timestamps inside the requested calendar horizon.
    # Weekly observations therefore produce 4 points for 30 days (days 7, 14, 21, 28),
    # rather than extending the forecast to day 35.
    steps_for_horizon = math.floor(horizon_days / step_days)
    if steps_for_horizon < 1:
        return {
            "sufficientData": False,
            "limitationMessage": (
                f"The observed data cadence is approximately {step_days} days, which is longer than "
                f"the requested {horizon_days}-day horizon. No forecast point can be produced inside "
                "the requested horizon without inventing a higher-frequency price series."
            ),
            "marketCode": market_code,
            "countryCode": country_code,
            "productCode": product_code,
            "priceType": price_type,
            "currency": target_currency,
            "unit": target_unit,
            "dataFrequency": data_freq,
            "requestedHorizonDays": int(horizon_days),
            "actualForecastDays": 0,
            "observationsUsed": int(len(df)),
            "selectedModel": "None (Observation cadence too sparse)",
            "selectionReason": "The native observation cadence exceeds the requested forecast horizon.",
            "validationMethod": "Walk-forward expanding window (not executed)",
            "bestMetrics": None,
            "candidateModels": [],
            "historical": [{"date": r["date"], "price": round(float(r["price"]), 4)} for _, r in df.iterrows()],
            "forecast": [],
            "scenarios": [],
            "plotlyFigure": None,
        }

    values = df["price"].to_numpy(dtype=float)

    candidates = [
        ("Naive Baseline", 8, _naive_forecast),
        ("Moving Average (4-Period)", 8, lambda tr, h: _moving_average_forecast(tr, h, 4)),
        ("Holt Exponential Smoothing (Statsmodels)", 10, _holt_forecast),
        ("ARIMA (2,1,0) (Statsmodels)", 14, _arima_forecast),
        ("SARIMAX Seasonal (Statsmodels)", 56, _sarimax_forecast),
        ("Random Forest Regressor (Scikit-learn)", 16, lambda tr, h: _sklearn_or_xgb_forecast(tr, h, "rf")),
        ("XGBoost Regressor", 16, lambda tr, h: _sklearn_or_xgb_forecast(tr, h, "xgb")),
        ("Gradient Boosting Regressor (Scikit-learn)", 16, lambda tr, h: _sklearn_or_xgb_forecast(tr, h, "gbr")),
    ]

    # Chronological Walk-Forward Validation (NO random split, ZERO data leakage)
    eval_window = min(max(4, int(len(values) * 0.2)), 12)
    min_train = len(values) - eval_window
    candidate_metrics: list[dict] = []
    residuals_map: dict[str, list[float]] = {}

    for name, min_obs, fn in candidates:
        if len(values) < min_obs:
            candidate_metrics.append(
                {
                    "modelName": name,
                    "mae": 0.0,
                    "rmse": 0.0,
                    "mape": 0.0,
                    "eligible": False,
                    "reason": f"Requires >= {min_obs} observations ({len(values)} available).",
                }
            )
            continue

        errs = []
        pct_errs = []
        for split in range(min_train, len(values)):
            tr = values[:split]
            actual = float(values[split])
            pred = float(fn(tr, 1)[0])
            diff = actual - pred
            errs.append(diff)
            if actual > 0:
                pct_errs.append((abs(diff) / actual) * 100.0)

        errs_arr = np.asarray(errs, dtype=float)
        mae = float(np.mean(np.abs(errs_arr)))
        rmse = float(np.sqrt(np.mean(errs_arr**2)))
        mape = float(np.mean(pct_errs)) if pct_errs else 0.0
        residuals_map[name] = errs
        candidate_metrics.append(
            {
                "modelName": name,
                "mae": round(mae, 4),
                "rmse": round(rmse, 4),
                "mape": round(mape, 2),
                "eligible": True,
                "reason": f"Walk-forward backtested on {len(errs)} out-of-sample steps.",
            }
        )

    eligible = sorted([m for m in candidate_metrics if m["eligible"]], key=lambda x: x["rmse"])
    best = eligible[0]
    winner_fn = next(fn for name, _, fn in candidates if name == best["modelName"])

    raw_preds = winner_fn(values, steps_for_horizon)
    winner_res = np.asarray(residuals_map.get(best["modelName"], [best["rmse"]]), dtype=float)
    step_std = max(float(best["rmse"]), float(np.std(winner_res, ddof=1)) if len(winner_res) > 1 else float(best["rmse"]))

    # 500-path Monte Carlo simulation around empirical residual standard deviation
    rng = np.random.default_rng(seed=int(round(values[-1] * 1000)) + len(values) * 37)
    shocks = rng.normal(loc=0.0, scale=step_std * 0.85, size=(500, steps_for_horizon))
    cum_shocks = np.cumsum(shocks, axis=1)
    mc_paths = np.maximum(0.01, raw_preds[None, :] + cum_shocks)

    last_dt = df["dt"].iloc[-1].to_pydatetime()
    forecast_points: list[dict] = []
    for s in range(steps_for_horizon):
        col = mc_paths[:, s]
        dt_str = (last_dt + timedelta(days=(s + 1) * step_days)).strftime("%Y-%m-%d")
        forecast_points.append(
            {
                "date": dt_str,
                "predicted": round(float(raw_preds[s]), 4),
                "lower": round(float(np.percentile(col, 10)), 4),
                "upper": round(float(np.percentile(col, 90)), 4),
                "bullish": round(float(np.percentile(col, 85)), 4),
                "bearish": round(float(np.percentile(col, 15)), 4),
            }
        )

    latest_price = float(values[-1])
    last_fc = forecast_points[-1]
    pct_chg = lambda v: round(((v - latest_price) / latest_price) * 100.0, 2) if latest_price > 0 else 0.0

    scenarios = [
        {
            "type": "bullish",
            "expectedMin": round(min(p["predicted"] for p in forecast_points), 4),
            "expectedMax": round(max(p["bullish"] for p in forecast_points), 4),
            "endPrice": last_fc["bullish"],
            "pctChange": pct_chg(last_fc["bullish"]),
            "marketImpact": "Supply tightening or upstream crude gains push regional prices toward the 85th percentile Monte Carlo path.",
            "potentialBenefit": "Existing unhedged inventory appreciates in replacement value; early procurement secures lower acquisition basis.",
            "potentialRisk": "Working capital strain and potential buyer demand elasticity at higher prices.",
            "invalidationConditions": f"Invalidated if spot/benchmark prices break below {last_fc['predicted']:.3f} {target_currency}/{target_unit}.",
        },
        {
            "type": "base",
            "expectedMin": round(min(p["predicted"] for p in forecast_points), 4),
            "expectedMax": round(max(p["predicted"] for p in forecast_points), 4),
            "endPrice": last_fc["predicted"],
            "pctChange": pct_chg(last_fc["predicted"]),
            "marketImpact": f"Central path generated by {best['modelName']} ({data_freq} cadence, RMSE {best['rmse']} {target_currency}/{target_unit}).",
            "potentialBenefit": "Supports disciplined gross-to-net margin capture when supplier offers sit below landed break-even.",
            "potentialRisk": f"Out-of-sample estimation error (±{best['mape']:.2f}% historical MAPE) and geopolitical shocks.",
            "invalidationConditions": f"Invalidated by single-period shocks exceeding {step_std * 2:.3f} {target_currency}/{target_unit}.",
        },
        {
            "type": "bearish",
            "expectedMin": round(min(p["bearish"] for p in forecast_points), 4),
            "expectedMax": round(max(p["predicted"] for p in forecast_points), 4),
            "endPrice": last_fc["bearish"],
            "pctChange": pct_chg(last_fc["bearish"]),
            "marketImpact": "Refinery oversupply, demand contraction, or crude pullback drives prices toward the 15th percentile downside path.",
            "potentialBenefit": "Deferring discretionary purchases enables restocking at lower replacement prices.",
            "potentialRisk": "Mark-to-market inventory write-downs on uncontracted physical stock.",
            "invalidationConditions": f"Invalidated if supply disruptions lift prices above {last_fc['predicted']:.3f} {target_currency}/{target_unit}.",
        },
    ]

    selection_reason = (
        f"{best['modelName']} achieved the lowest chronological walk-forward RMSE "
        f"({best['rmse']:.4f} {target_currency}/{target_unit}, MAPE {best['mape']:.2f}%) across {eval_window} out-of-sample validation steps. "
        + (
            "Official source publishes weekly observations; the 30-day projection reflects native weekly intervals without fabricating synthetic daily observations."
            if data_freq == "weekly"
            else ""
        )
    )

    # Persist ForecastRun, ForecastValues, and Scenarios in SQLite
    run = ForecastRun(
        market_code=market_code,
        country_code=country_code,
        product_code=product_code,
        price_type=price_type,
        target_currency=target_currency,
        target_unit=target_unit,
        selected_model=best["modelName"],
        selection_reason=selection_reason,
        data_frequency=data_freq,
        observations_used=int(len(values)),
        horizon_days=horizon_days,
        mae=best["mae"],
        rmse=best["rmse"],
        mape=best["mape"],
        model_metrics_json=json.dumps(candidate_metrics),
    )
    db.add(run)
    db.flush()

    for pt in forecast_points:
        db.add(
            ForecastValue(
                run_id=run.id,
                forecast_date=pt["date"],
                predicted_price=pt["predicted"],
                lower_bound=pt["lower"],
                upper_bound=pt["upper"],
                scenario_type="base",
            )
        )
    for sc in scenarios:
        db.add(
            ScenarioRecord(
                run_id=run.id,
                scenario_type=sc["type"],
                expected_min_price=sc["expectedMin"],
                expected_max_price=sc["expectedMax"],
                pct_change=sc["pctChange"],
                market_impact=sc["marketImpact"],
                potential_benefit=sc["potentialBenefit"],
                potential_risk=sc["potentialRisk"],
                invalidation_conditions=sc["invalidationConditions"],
            )
        )
    db.commit()

    # Build Plotly Forecast Chart with Monte Carlo P10-P90 uncertainty band
    hist_tail = df.tail(52)
    fc_dates = [p["date"] for p in forecast_points]
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=fc_dates + fc_dates[::-1],
            y=[p["upper"] for p in forecast_points] + [p["lower"] for p in forecast_points][::-1],
            fill="toself",
            fillcolor="rgba(154, 91, 31, 0.16)",
            line=dict(color="rgba(255,255,255,0)"),
            name="P10–P90 Uncertainty Band",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=hist_tail["date"].tolist(),
            y=hist_tail["price"].round(4).tolist(),
            mode="lines",
            name="Observed History",
            line=dict(color="#241d18", width=2.4),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=fc_dates,
            y=[p["predicted"] for p in forecast_points],
            mode="lines+markers",
            name="Base Forecast",
            line=dict(color="#9a5b1f", width=2.3, dash="dash"),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=fc_dates,
            y=[p["bullish"] for p in forecast_points],
            mode="lines",
            name="Bullish (P85)",
            line=dict(color="#b91c1c", width=1.6, dash="dot"),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=fc_dates,
            y=[p["bearish"] for p in forecast_points],
            mode="lines",
            name="Bearish (P15)",
            line=dict(color="#15803d", width=1.6, dash="dot"),
        )
    )
    fig.update_layout(
        title=dict(text=f"Historical vs {horizon_days}-Day Forecast ({best['modelName']})", font=dict(size=14, color="#241d18")),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="#f7f3ea",
        font=dict(family="IBM Plex Mono, monospace", size=11, color="#4a3f36"),
        margin=dict(l=52, r=20, t=44, b=40),
        xaxis=dict(gridcolor="#e2dacb", zeroline=False),
        yaxis=dict(title=f"{target_currency}/{target_unit}", gridcolor="#e2dacb", zeroline=False),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        hovermode="x unified",
    )

    return {
        "sufficientData": True,
        "limitationMessage": (
            "Source publishes weekly observations; weekly forecast points are shown only when their dates fall within the requested calendar horizon."
            if data_freq == "weekly"
            else None
        ),
        "marketCode": market_code,
        "countryCode": country_code,
        "productCode": product_code,
        "priceType": price_type,
        "currency": target_currency,
        "unit": target_unit,
        "dataFrequency": data_freq,
        "requestedHorizonDays": int(horizon_days),
        "actualForecastDays": int((datetime.strptime(forecast_points[-1]["date"], "%Y-%m-%d") - last_dt).days),
        "observationsUsed": int(len(values)),
        "selectedModel": best["modelName"],
        "selectionReason": selection_reason,
        "validationMethod": f"Expanding-window chronological walk-forward validation ({eval_window} out-of-sample steps, zero leakage)",
        "bestMetrics": {"mae": best["mae"], "rmse": best["rmse"], "mape": best["mape"]},
        "candidateModels": candidate_metrics,
        "historical": [{"date": r["date"], "price": round(float(r["price"]), 4)} for _, r in hist_tail.iterrows()],
        "forecast": forecast_points,
        "scenarios": scenarios,
        "plotlyFigure": json.loads(fig.to_json()),
    }
