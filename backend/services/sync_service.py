import threading
from typing import Optional

from backend.config import EIA_API_KEY_ENV
from backend.collectors.market_collectors import (
    fetch_eia_prices,
    fetch_eu_weekly_oil_bulletin,
    fetch_exchange_rates,
)
from backend.database import Company, SessionLocal, UserSetting, utc_now_iso
from backend.notifications.notification_engine import evaluate_deterministic_notifications

_sync_lock = threading.Lock()
_sync_in_progress = False
_last_sync_check_at: Optional[str] = None
_scheduler_timer: Optional[threading.Timer] = None


def get_sync_state() -> dict:
    return {
        "syncInProgress": _sync_in_progress,
        "lastSyncCheckAt": _last_sync_check_at,
    }


def run_full_market_sync(company_id: int = 0) -> dict:
    global _sync_in_progress, _last_sync_check_at
    if not _sync_lock.acquire(blocking=False):
        return {
            "alreadyRunning": True,
            "results": [],
            "lastCheckedAt": _last_sync_check_at,
        }

    _sync_in_progress = True
    try:
        db = SessionLocal()
        try:
            fx_res = fetch_exchange_rates(db)
            eia_res = fetch_eia_prices(db, EIA_API_KEY_ENV or None)
            eu_res = fetch_eu_weekly_oil_bulletin(db)

            _last_sync_check_at = utc_now_iso()

            evaluate_deterministic_notifications(db, company_id)
            for c in db.query(Company).all():
                if c.id != company_id:
                    evaluate_deterministic_notifications(db, c.id)

            return {
                "alreadyRunning": False,
                "lastCheckedAt": _last_sync_check_at,
                "results": [fx_res, eia_res, eu_res],
            }
        finally:
            db.close()
    finally:
        _sync_in_progress = False
        _sync_lock.release()


def restart_scheduler() -> None:
    global _scheduler_timer
    if _scheduler_timer is not None:
        _scheduler_timer.cancel()

    db = SessionLocal()
    try:
        setting = db.query(UserSetting).filter(UserSetting.company_id == 0).first()
        mins = max(15, int(setting.auto_refresh_minutes if setting else 60))
    finally:
        db.close()

    def _tick():
        run_full_market_sync(0)
        restart_scheduler()

    _scheduler_timer = threading.Timer(mins * 60.0, _tick)
    _scheduler_timer.daemon = True
    _scheduler_timer.start()
