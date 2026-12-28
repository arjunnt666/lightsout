"""Command line. Times you type are the clock on the wall, not UTC."""

from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime
from pathlib import Path

from lightsout.db import Log, Usage, parse_when
from lightsout.stats import format_night, render_week, week_report


def default_db() -> Path:
    env = os.environ.get("LIGHTSOUT_DB")
    if env:
        return Path(env)
    xdg = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg) if xdg else Path.home() / ".local" / "share"
    return base / "lightsout" / "nights.sqlite"


def current_time() -> datetime:
    env = os.environ.get("LIGHTSOUT_NOW")
    if env:
        return parse_when(env)
    return datetime.now().replace(microsecond=0)


def resolve_when(text: str | None) -> datetime:
    if text is None:
        return current_time()
    return parse_when(text)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="lightsout",
        description="log when you actually slept",
    )
    parser.add_argument(
        "--db",
        default=None,
        help="sqlite file (default: ~/.local/share/lightsout/nights.sqlite)",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    down = sub.add_parser("down", help="lights went out")
    down.add_argument("--at", default=None, help="2026-12-26 02:10")
    down.add_argument("--note", default="", help="why, if you want")

    up = sub.add_parser("up", help="you got up")
    up.add_argument("--at", default=None, help="2026-12-26 09:40")

    sub.add_parser("forgot", help="undo an open down you did not mean")

    listing = sub.add_parser("list", help="recent nights, newest first")
    listing.add_argument("-n", type=int, default=10)

    sub.add_parser("week", help="last 7 days: average, shortest, bedtime drift")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    path = Path(args.db) if args.db else default_db()
    log = Log(path)
    try:
        return _run(log, args)
    except Usage as exc:
        print(exc, file=sys.stderr)
        return 1
    finally:
        log.close()


def _run(log: Log, args: argparse.Namespace) -> int:
    if args.cmd == "down":
        night = log.down(resolve_when(args.at), args.note)
        stamp = night.down_at.strftime("%Y-%m-%d %H:%M")
        print(f"down {stamp}")
        return 0
    if args.cmd == "up":
        night = log.up(resolve_when(args.at))
        print(format_night(night))
        return 0
    if args.cmd == "forgot":
        night = log.forgot()
        stamp = night.down_at.strftime("%Y-%m-%d %H:%M")
        print(f"forgot the open night from {stamp}")
        return 0
    if args.cmd == "list":
        nights = log.recent(args.n)
        if not nights:
            print("no nights yet.")
            return 0
        for night in nights:
            print(format_night(night))
        return 0
    if args.cmd == "week":
        report = week_report(log.all_nights(), current_time())
        print(render_week(report))
        return 0
    print(f"unknown command {args.cmd}", file=sys.stderr)
    return 2
