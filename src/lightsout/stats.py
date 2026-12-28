"""Week math. Bedtime is minutes after 6pm so 2am still counts as later."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from lightsout.db import Night

DAY = 24 * 60
HALF = 12 * 60
ANCHOR = 18 * 60  # 6pm


def fmt_dur(delta: timedelta) -> str:
    minutes = int(delta.total_seconds() // 60)
    hours, mins = divmod(minutes, 60)
    if hours and mins:
        return f"{hours}h {mins}m"
    if hours:
        return f"{hours}h"
    return f"{mins}m"


def minutes_after_18(when: datetime) -> int:
    mins = when.hour * 60 + when.minute
    return (mins - ANCHOR) % DAY


def circle_delta(first: int, last: int) -> int:
    """Signed minutes from first bedtime to last, shortest way around the clock."""
    raw = (last - first) % DAY
    if raw > HALF:
        raw -= DAY
    return raw


@dataclass
class Week:
    nights: list[Night]
    average: timedelta | None
    shortest: Night | None
    drift_minutes: int | None


def week_report(nights: list[Night], end: datetime, days: int = 7) -> Week:
    start = end - timedelta(days=days)
    done = [
        n
        for n in nights
        if n.up_at is not None and start <= n.down_at <= end
    ]
    done.sort(key=lambda n: (n.down_at, n.id))
    if not done:
        return Week(nights=[], average=None, shortest=None, drift_minutes=None)
    durations = [n.up_at - n.down_at for n in done]
    average = sum(durations, timedelta()) / len(durations)
    shortest = min(done, key=lambda n: (n.up_at - n.down_at, n.down_at))
    drift = None
    if len(done) >= 2:
        drift = circle_delta(
            minutes_after_18(done[0].down_at),
            minutes_after_18(done[-1].down_at),
        )
    return Week(nights=done, average=average, shortest=shortest, drift_minutes=drift)


def render_week(report: Week) -> str:
    n = len(report.nights)
    if n == 0:
        return "no finished nights in the last 7 days."
    if n == 1:
        night = report.nights[0]
        dur = fmt_dur(night.up_at - night.down_at)
        return f"one night, {dur}. not enough to see if bedtime is sliding."
    lines = [
        f"{n} nights in the last 7 days",
        f"average {fmt_dur(report.average)}",
        (
            f"shortest {fmt_dur(report.shortest.up_at - report.shortest.down_at)}"
            f" ({report.shortest.down_at.date().isoformat()})"
        ),
    ]
    drift = report.drift_minutes or 0
    if abs(drift) <= 15:
        lines.append("bedtime held still (within 15m)")
    elif drift > 0:
        lines.append(f"bedtime moved {drift}m later")
    else:
        lines.append(f"bedtime moved {-drift}m earlier")
    return "\n".join(lines)


def format_night(night: Night) -> str:
    date = night.down_at.strftime("%Y-%m-%d")
    down = night.down_at.strftime("%H:%M")
    if night.up_at is None:
        line = f"{date}  {down}  still down"
    else:
        if night.up_at.date() != night.down_at.date():
            up = night.up_at.strftime("%m-%d %H:%M")
        else:
            up = night.up_at.strftime("%H:%M")
        dur = fmt_dur(night.up_at - night.down_at)
        line = f"{date}  {down} -> {up}  {dur}"
    if night.note:
        line += f"  {night.note}"
    return line
