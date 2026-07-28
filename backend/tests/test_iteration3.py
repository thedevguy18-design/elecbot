"""Iteration 3 tests: cosmic, history, candles, daily report, astro scan, expert_take."""
import os
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "").rstrip("/")
if not BASE_URL:
    with open("/app/frontend/.env") as f:
        for line in f:
            if line.startswith("REACT_APP_BACKEND_URL="):
                BASE_URL = line.split("=", 1)[1].strip().rstrip("/")

API = f"{BASE_URL}/api"


@pytest.fixture(scope="module")
def client():
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json"})
    return s


# --- /api/cosmic ------------------------------------------------------------
class TestCosmic:
    def test_cosmic_context(self, client):
        r = client.get(f"{API}/cosmic", timeout=20)
        assert r.status_code == 200, r.text
        d = r.json()
        for k in ("moon_phase", "moon_illumination_pct", "mercury_retrograde",
                  "day_of_month", "numerology_digit", "cosmic_bias", "notes"):
            assert k in d, f"missing {k}"
        assert isinstance(d["moon_phase"], str) and d["moon_phase"]
        assert isinstance(d["moon_illumination_pct"], (int, float))
        assert 0 <= d["moon_illumination_pct"] <= 100
        assert isinstance(d["mercury_retrograde"], bool)
        assert isinstance(d["day_of_month"], int) and 1 <= d["day_of_month"] <= 31
        assert isinstance(d["numerology_digit"], int) and 1 <= d["numerology_digit"] <= 9
        assert d["cosmic_bias"] in ("BULLISH", "BEARISH", "NEUTRAL")
        assert isinstance(d["notes"], list) and len(d["notes"]) >= 1


# --- /api/history -----------------------------------------------------------
class TestHistory:
    @pytest.mark.parametrize("days", [7, 14, 30, 60])
    def test_history_days(self, client, days):
        r = client.get(f"{API}/history", params={"days": days}, timeout=20)
        assert r.status_code == 200, r.text
        d = r.json()
        assert set(d.keys()) >= {"curve", "by_pair", "by_strategy"}
        assert isinstance(d["curve"], list) and len(d["curve"]) == days
        for p in d["curve"]:
            for k in ("date", "total", "wins", "losses", "win_rate"):
                assert k in p
            assert isinstance(p["date"], str) and len(p["date"]) == 10
            assert isinstance(p["total"], int)
            assert isinstance(p["wins"], int)
            assert isinstance(p["losses"], int)
            assert isinstance(p["win_rate"], (int, float))
        assert isinstance(d["by_pair"], list)
        assert isinstance(d["by_strategy"], list)

    def test_history_strategy_filter(self, client):
        r = client.get(f"{API}/history", params={"days": 14, "strategy": "ICT"}, timeout=20)
        assert r.status_code == 200
        d = r.json()
        for row in d["by_strategy"]:
            assert row["strategy"] == "ICT"

    def test_history_days_bounds(self, client):
        r = client.get(f"{API}/history", params={"days": 0}, timeout=20)
        assert r.status_code == 422
        r = client.get(f"{API}/history", params={"days": 500}, timeout=20)
        assert r.status_code == 422


# --- /api/candles/{symbol} --------------------------------------------------
class TestCandles:
    def test_candles_default(self, client):
        r = client.get(f"{API}/candles/BTCUSDT", params={"interval": "1h", "limit": 60}, timeout=30)
        assert r.status_code == 200, r.text
        arr = r.json()
        assert isinstance(arr, list) and len(arr) == 60
        c = arr[0]
        for k in ("t", "o", "h", "l", "c", "v"):
            assert k in c
        # Values should be numeric or numeric-string (Binance can return strings)
        assert float(c["o"]) > 0
        assert float(c["h"]) >= float(c["l"])

    def test_candles_limit_low_boundary(self, client):
        r = client.get(f"{API}/candles/BTCUSDT", params={"limit": 5}, timeout=30)
        assert r.status_code == 200
        assert len(r.json()) == 5

    def test_candles_limit_below_min(self, client):
        r = client.get(f"{API}/candles/BTCUSDT", params={"limit": 4}, timeout=20)
        assert r.status_code == 400

    def test_candles_limit_above_max(self, client):
        r = client.get(f"{API}/candles/BTCUSDT", params={"limit": 501}, timeout=20)
        assert r.status_code == 400


# --- /api/reports/daily/preview --------------------------------------------
class TestDailyReport:
    def test_daily_report_preview(self, client):
        r = client.get(f"{API}/reports/daily/preview", timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert "summary" in d and "text" in d
        s = d["summary"]
        for k in ("total", "resolved", "wins", "losses", "active", "win_rate", "by_strategy"):
            assert k in s
        # 'best_pair' may be None but must exist
        assert "best_pair" in s
        assert isinstance(d["text"], str) and "Daily Report" in d["text"]

    def test_daily_report_send(self, client):
        """Actually broadcasts — should still succeed with sent int (0 if no enabled subs)."""
        r = client.post(f"{API}/reports/daily/send", timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert "sent" in d and isinstance(d["sent"], int)
        assert "summary" in d


# --- /api/signals/scan/astro ------------------------------------------------
class TestAstroScan:
    def test_astro_scan(self, client):
        r = client.post(f"{API}/signals/scan/astro", timeout=180)
        assert r.status_code == 200, r.text
        d = r.json()
        assert "generated" in d and "signals" in d
        assert d["generated"] == len(d["signals"])
        assert d["generated"] >= 0
        for s in d["signals"]:
            assert s["strategy"] == "ASTRO"
            assert s["risk_reward_3"] == 6.0
            labels = {c["name"] for c in s["concepts"]}
            # ZAKA + MOON + NUM should always be appended (MRX only during retrograde)
            assert "ZAKA" in labels
            assert "MOON" in labels
            assert "NUM" in labels

    def test_signals_astro_filter(self, client):
        r = client.get(f"{API}/signals", params={"strategy": "ASTRO"}, timeout=20)
        assert r.status_code == 200
        for s in r.json():
            assert s["strategy"] == "ASTRO"


# --- /api/stats astro_active ------------------------------------------------
class TestStatsAstro:
    def test_stats_has_astro_active(self, client):
        r = client.get(f"{API}/stats", timeout=20)
        assert r.status_code == 200
        d = r.json()
        assert "astro_active" in d
        assert isinstance(d["astro_active"], int) and d["astro_active"] >= 0
        assert d["ict_active"] + d["premium_active"] + d["astro_active"] <= d["active_count"]


# --- expert_take field ------------------------------------------------------
class TestExpertTake:
    def test_signal_model_has_expert_take_field(self, client):
        r = client.get(f"{API}/signals", timeout=20)
        assert r.status_code == 200
        arr = r.json()
        if not arr:
            pytest.skip("no signals")
        s = arr[0]
        assert "expert_take" in s  # may be null or string
        if s["expert_take"] is not None:
            assert isinstance(s["expert_take"], str)
