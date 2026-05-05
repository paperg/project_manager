"""Working-day helpers shared by workload and task score clamping."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

# Fixed-date statutory holidays (month-day). Specific year-only dates can be appended below.
STATUTORY_HOLIDAY_MM_DD: set[str] = {"01-01", "05-01", "10-01", "10-02", "10-03"}
STATUTORY_HOLIDAY_DATES: set[str] = set()


def is_non_working_day(d: date) -> bool:
    if d.weekday() >= 5:
        return True
    iso = d.isoformat()
    return iso in STATUTORY_HOLIDAY_DATES or iso[5:] in STATUTORY_HOLIDAY_MM_DD


def count_working_days_inclusive(start: date, end: date) -> int:
    if start > end:
        start, end = end, start
    n = 0
    cur = start
    while cur <= end:
        if not is_non_working_day(cur):
            n += 1
        cur += timedelta(days=1)
    return n


def utc_date_from_stored(value: object) -> date | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        dt = value if value.tzinfo else value.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        s = value.replace("Z", "+00:00")
        try:
            dt = datetime.fromisoformat(s)
        except ValueError:
            return None
        return dt.astimezone(timezone.utc).date()
    return None


def clamp_person_days_for_done_task(doc: dict) -> None:
    """
    For completed tasks with start and end dates, cap score (person-days) at the number of
    working days in [start, end] when the stored score exceeds that count. Mutates doc in place.
    """
    from app.schemas.common import TaskStatus
    from app.utils.task_score import score_numeric

    status = doc.get("status")
    sval = getattr(status, "value", status)
    sl = str(sval or "").strip().lower()
    if sl != TaskStatus.DONE.value:
        return
    st = utc_date_from_stored(doc.get("start_time"))
    et = utc_date_from_stored(doc.get("end_time"))
    if not st or not et:
        return
    if st > et:
        st, et = et, st
    n_work = count_working_days_inclusive(st, et)
    if n_work < 1:
        n_work = 1
    cap = float(n_work)
    s = float(score_numeric(doc.get("score")))
    if s > cap:
        doc["score"] = cap
