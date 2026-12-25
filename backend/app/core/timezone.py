"""The timezone the canteens live in.

Taiwan does not use daylight saving, so a fixed offset is exact -- and it
keeps the opening hours and the pickup slots in the same clock, whatever the
server's own timezone is.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

#: Taiwan, UTC+8 all year round.
TAIPEI = timezone(timedelta(hours=8), name="Asia/Taipei")


def local_now() -> datetime:
    """The current time in Taiwan, as a naive datetime.

    The slots are stored naive, so everything here is naive too -- a
    timezone-aware value would not compare equal to the stored one.
    """
    return datetime.now(TAIPEI).replace(tzinfo=None)
