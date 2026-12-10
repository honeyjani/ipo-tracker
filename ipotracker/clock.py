"""India time, whatever the machine's clock is set to (GitHub's servers use UTC)."""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")


def now_ist(utc: datetime | None = None) -> datetime:
    utc = utc or datetime.now(timezone.utc)
    return utc.astimezone(IST).replace(tzinfo=None)
