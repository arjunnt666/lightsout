from datetime import datetime, timedelta
from pathlib import Path

import pytest

from lightsout.cli import main
from lightsout.db import Log, Usage, parse_when
from lightsout.stats import circle_delta, render_week, week_report


def at(text: str) -> datetime:
    return parse_when(text)


def test_night_across_midnight(tmp_path: Path):
    db = tmp_path / "nights.sqlite"
    log = Log(db)
    log.down(at("2026-12-26 23:40"), "dog")
    night = log.up(at("2026-12-27 07:10"))
    log.close()
    assert night.up_at - night.down_at == timedelta(hours=7, minutes=30)
    assert night.note == "dog"


def test_rejects_double_down_and_early_up(tmp_path: Path, capsys):
    db = str(tmp_path / "nights.sqlite")
    assert main(["--db", db, "down", "--at", "2026-12-26 02:10"]) == 0
    assert main(["--db", db, "down", "--at", "2026-12-26 03:00"]) == 1
    err = capsys.readouterr().err
    assert "already down since 2026-12-26 02:10" in err
    assert main(["--db", db, "up", "--at", "2026-12-26 02:00"]) == 1
    err = capsys.readouterr().err
    assert "not after you went down" in err


def test_up_without_down(tmp_path: Path, capsys):
    db = str(tmp_path / "nights.sqlite")
    assert main(["--db", db, "up", "--at", "2026-12-26 09:00"]) == 1
    assert "lightsout down" in capsys.readouterr().err


def test_forgot_only_drops_the_open_night(tmp_path: Path, capsys):
    db = str(tmp_path / "nights.sqlite")
    assert main(["--db", db, "down", "--at", "2026-12-25 01:00"]) == 0
    assert main(["--db", db, "up", "--at", "2026-12-25 08:00"]) == 0
    assert main(["--db", db, "down", "--at", "2026-12-26 02:00"]) == 0
    assert main(["--db", db, "forgot"]) == 0
    assert "forgot the open night from 2026-12-26 02:00" in capsys.readouterr().out
    assert main(["--db", db, "forgot"]) == 1
    log = Log(Path(db))
    nights = log.all_nights()
    log.close()
    assert len(nights) == 1
    assert nights[0].up_at is not None


def test_list_shows_open_night_and_cross_midnight(tmp_path: Path, capsys):
    db = str(tmp_path / "nights.sqlite")
    main(["--db", db, "down", "--at", "2026-12-26 23:40", "--note", "dog"])
    main(["--db", db, "up", "--at", "2026-12-27 07:10"])
    main(["--db", db, "down", "--at", "2026-12-27 03:02", "--note", "still noisy"])
    assert main(["--db", db, "list"]) == 0
    out = capsys.readouterr().out
    assert "2026-12-27  03:02  still down  still noisy" in out
    assert "2026-12-26  23:40 -> 12-27 07:10  7h 30m  dog" in out


def test_week_average_and_later_bedtime(tmp_path: Path, monkeypatch, capsys):
    db = str(tmp_path / "nights.sqlite")
    monkeypatch.setenv("LIGHTSOUT_NOW", "2026-12-27 12:00")
    main(["--db", db, "down", "--at", "2026-12-21 01:00"])
    main(["--db", db, "up", "--at", "2026-12-21 05:50"])
    main(["--db", db, "down", "--at", "2026-12-24 01:30", "--note", "ok"])
    main(["--db", db, "up", "--at", "2026-12-24 08:00"])
    main(["--db", db, "down", "--at", "2026-12-26 02:10"])
    main(["--db", db, "up", "--at", "2026-12-26 09:00"])
    # older than the window, must not count
    main(["--db", db, "down", "--at", "2026-12-19 23:00"])
    main(["--db", db, "up", "--at", "2026-12-20 07:00"])
    assert main(["--db", db, "week"]) == 0
    out = capsys.readouterr().out
    assert "3 nights in the last 7 days" in out
    assert "shortest 4h 50m (2026-12-21)" in out
    assert "bedtime moved 70m later" in out
    assert "average" in out


def test_week_empty_and_single(tmp_path: Path, monkeypatch, capsys):
    db = str(tmp_path / "nights.sqlite")
    monkeypatch.setenv("LIGHTSOUT_NOW", "2026-12-27 12:00")
    assert main(["--db", db, "week"]) == 0
    assert "no finished nights" in capsys.readouterr().out
    main(["--db", db, "down", "--at", "2026-12-26 02:10"])
    main(["--db", db, "up", "--at", "2026-12-26 08:30"])
    assert main(["--db", db, "week"]) == 0
    assert "one night, 6h 20m" in capsys.readouterr().out


def test_bedtime_held_still(tmp_path: Path, monkeypatch, capsys):
    db = str(tmp_path / "nights.sqlite")
    monkeypatch.setenv("LIGHTSOUT_NOW", "2026-12-27 12:00")
    main(["--db", db, "down", "--at", "2026-12-25 01:00"])
    main(["--db", db, "up", "--at", "2026-12-25 08:00"])
    main(["--db", db, "down", "--at", "2026-12-26 01:10"])
    main(["--db", db, "up", "--at", "2026-12-26 08:10"])
    assert main(["--db", db, "week"]) == 0
    assert "bedtime held still" in capsys.readouterr().out


def test_circle_delta_wraps_the_short_way():
    # 01:00 is 7h after 18:00. 17:00 is 23h after 18:00, which is 1h before.
    # Shortest path from 01:00 to 17:00 is 8h earlier, not 16h later.
    first = (1 * 60 - 18 * 60) % (24 * 60)
    last = (17 * 60 - 18 * 60) % (24 * 60)
    assert circle_delta(first, last) == -8 * 60


def test_bad_clock_and_direct_usage():
    with pytest.raises(Usage):
        parse_when("tuesday-ish")
    nights = []
    report = week_report(nights, at("2026-12-27 12:00"))
    assert render_week(report) == "no finished nights in the last 7 days."
