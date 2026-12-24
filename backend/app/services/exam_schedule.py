from datetime import datetime, timedelta, timezone


EXAM_TIMEZONE = timezone(timedelta(hours=5, minutes=30), name="IST")


def exam_schedule_now() -> datetime:
    return datetime.now(EXAM_TIMEZONE).replace(tzinfo=None)
