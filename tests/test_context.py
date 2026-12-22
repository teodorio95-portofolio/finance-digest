import json
from datetime import date, timedelta

import pytest

from finance import cli, movers
from finance.email import render
from finance.series import SeriesState

TODAY = date(2026, 12, 21)


def history(tmp_path, prices, ticker="SXRV"):
    state = SeriesState.load(tmp_path)
    state.merge(
        ticker, {(TODAY - timedelta(days=i)).isoformat(): p for i, p in enumerate(reversed(prices))}, TODAY
    )
    return state


def test_equity_context(tmp_path):
    row = movers.build(history(tmp_path, [100] * 366 + [80]))[0]
    ctx = row["technical"]
    assert ctx["drawdown"] == pytest.approx({"30": -20, "90": -20, "365": -20})
    assert ctx["sma50"] == 99.6
    assert ctx["sma200"] == 99.9
    assert ctx["rsi14"] == 0
    assert ctx["range52w"] == [80, 100]
    assert ctx["vol30"] == pytest.approx(20 * (252 / 30) ** 0.5)


def test_short_history(tmp_path):
    assert not movers.build(history(tmp_path, [100, 101]))[0].get("technical")
    assert not movers.build(history(tmp_path, [100] * 366, "XEON"))[0].get("technical")
    assert movers.build(history(tmp_path, [100] * 15))[0]["technical"] == {"rsi14": 50}
    assert movers.build(history(tmp_path, [*range(1, 16), 14]))[0]["technical"]["rsi14"] == pytest.approx(
        100 * 13 / 14
    )


def test_daily_context_without_ai(tmp_path):
    report = {
        "mode": "daily",
        "date": TODAY.isoformat(),
        "rows": movers.build(history(tmp_path, [100] * 366 + [80])),
    }
    digest = render.build(report, {})
    for body in (render.html(digest), render.text(digest)):
        assert "sub ambele medii" in body and "RSI(14)" in body and "−20,00%" in body
        assert "Costul așteptării" not in body
    assert json.loads(cli.prompt_data(report))["rows"][0]["technical"]["sma50"] == 99.6


def test_weekly_waiting(tmp_path):
    state = history(tmp_path, [100] * 366 + [80])
    state.merge("XEON", {TODAY.isoformat(): 101, (TODAY - timedelta(days=31)).isoformat(): 100}, TODAY)
    rows = movers.build(state, "weekly")
    digest = render.build({"date": TODAY.isoformat(), "mode": "weekly", "rows": rows}, {})
    for body in (render.html(digest), render.text(digest)):
        assert "Costul așteptării" in body and "10.000 €" in body
        assert "8.000 €" in body and "10.100 €" in body and "20.11.2026" in body
    assert rows[-1]["waiting"].keys() == {"30"}
    assert not any("waiting" in r for r in movers.build(state))
