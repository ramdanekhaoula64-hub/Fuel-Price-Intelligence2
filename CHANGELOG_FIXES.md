# Fixes applied to the supplied project

## Preserved
- Existing HTML/CSS/vanilla JavaScript interface.
- Python FastAPI backend and modular Python analysis modules.
- Existing market collection, analysis, forecasting, financial, risk, decision, notification, and report features.
- Existing page design and multilingual interface.

## Updated
1. Removed generated project artifacts and unrelated Node/React package manifests and lockfile. The project is now clearly Python backend + static HTML/CSS/JavaScript frontend.
2. Added `/api/health` for a simple backend health check.
3. Corrected the FX provider attribution to ExchangeRate-API, matching the configured `open.er-api.com` endpoint.
4. Updated existing database source metadata during initialization so an old local database does not retain the incorrect FX provider label.
5. Changed the 30-day weekly forecast to return only native weekly forecast dates inside the requested calendar horizon. A weekly dataset normally returns day 7, 14, 21, and 28 instead of extending to day 35.
6. Added `requestedHorizonDays` and `actualForecastDays` to successful forecast responses.
7. If the source cadence is longer than the requested horizon, the forecast now returns a clear limitation instead of creating a point outside the horizon.
8. Added browser notification polling every 30 seconds. The unread badge is refreshed, new unread alerts are surfaced as in-app toast messages, and the Notification Center refreshes when it is open.
9. Removed the EIA API key field from application settings because the previous implementation stored the key in SQLite without encryption. The key is now read only from the local `.env` environment configuration.
10. Added Windows startup instructions and `run_windows.bat`.

## Validation performed
- Python backend compilation passed.
- JavaScript syntax checks passed for all frontend JS files.
- FastAPI smoke tests passed for `/api/health`, `/`, `/api/bootstrap`, `/docs`, `/js/app.js`, and `/css/styles.css`.
- Bootstrap catalog checks passed for Europe, USA, Africa, gasoline, and diesel.
- A synthetic weekly-series forecast check returned 4 weekly points over 28 days for a 30-calendar-day horizon.

## Known limitations retained and documented
- Africa market prices currently rely on user-verified CSV/Excel imports; no unified official automatic Africa collector is implemented.
- Argus and S&P Global feeds require licensed subscriptions and are not connected.
- Notification display polls every 30 seconds; it is not a streaming real-time connection.
- Full user authentication, role-based access control, and production multi-company authorization are not implemented. This build is intended for local academic demonstration, not public deployment with confidential company data.
