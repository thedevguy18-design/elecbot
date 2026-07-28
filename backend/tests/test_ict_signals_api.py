"""Backend API tests for ICT Crypto Signals AI (iteration 2)."""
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


# --- prices ---------------------------------------------------------------
class TestPrices:
    def test_prices_returns_list(self, client):
        r = client.get(f"{API}/prices", timeout=30)
        assert r.status_code == 200, r.text
        data = r.json()
        assert isinstance(data, list) and data
        p = data[0]
        for k in ("symbol", "price", "change_24h_pct", "volume_24h", "high_24h", "low_24h"):
            assert k in p
        assert isinstance(p["price"], (int, float))
        assert "BTCUSDT" in {x["symbol"] for x in data}


# --- signals list & filters + new fields ----------------------------------
class TestSignals:
    def test_list_signals_new_fields(self, client):
        r = client.get(f"{API}/signals", timeout=30)
        assert r.status_code == 200, r.text
        arr = r.json()
        assert isinstance(arr, list)
        if not arr:
            pytest.skip("no signals yet")
        s = arr[0]
        required = ("id", "symbol", "direction", "trade_type", "timeframe", "strategy",
                    "entry", "stop_loss", "tp1", "tp2", "tp3",
                    "risk_reward_1", "risk_reward_2", "risk_reward_3",
                    "risk_pct", "confidence", "concepts", "invalidation",
                    "status", "created_at",
                    "expected_duration", "suggested_leverage", "position_size_pct",
                    "current_price", "distance_to_sl_pct", "distance_to_tp1_pct",
                    "danger", "ai_grades")
        for k in required:
            assert k in s, f"missing {k}"
        assert s["strategy"] in ("ICT", "PREMIUM", "ASTRO")
        assert isinstance(s["expected_duration"], str) and s["expected_duration"]
        assert isinstance(s["suggested_leverage"], int) and 3 <= s["suggested_leverage"] <= 50
        assert isinstance(s["position_size_pct"], (int, float))
        assert isinstance(s["ai_grades"], list)
        assert s["risk_reward_1"] == 1.5 and s["risk_reward_2"] == 2.5 and s["risk_reward_3"] == 4.0
        # live augment
        if s["status"] == "ACTIVE":
            assert s["current_price"] is not None
            assert isinstance(s["distance_to_sl_pct"], (int, float))
            assert isinstance(s["distance_to_tp1_pct"], (int, float))
            assert isinstance(s["danger"], bool)

    def test_signals_live_false(self, client):
        r = client.get(f"{API}/signals?live=false", timeout=30)
        assert r.status_code == 200
        for s in r.json():
            assert s["current_price"] is None
            assert s["distance_to_sl_pct"] is None
            assert s["distance_to_tp1_pct"] is None
            assert s["danger"] is False

    def test_filter_strategy_ict(self, client):
        r = client.get(f"{API}/signals?strategy=ICT", timeout=20)
        assert r.status_code == 200
        for s in r.json():
            assert s["strategy"] == "ICT"

    def test_filter_strategy_premium(self, client):
        r = client.get(f"{API}/signals?strategy=PREMIUM", timeout=20)
        assert r.status_code == 200
        for s in r.json():
            assert s["strategy"] == "PREMIUM"
            assert len(s["ai_grades"]) == 2

    def test_filter_direction_long(self, client):
        r = client.get(f"{API}/signals?direction=LONG", timeout=20)
        assert r.status_code == 200
        for s in r.json():
            assert s["direction"] == "LONG"

    def test_filter_status_active(self, client):
        r = client.get(f"{API}/signals?status=ACTIVE", timeout=20)
        assert r.status_code == 200
        for s in r.json():
            assert s["status"] == "ACTIVE"

    def test_get_signal_by_id(self, client):
        lst = client.get(f"{API}/signals", timeout=20).json()
        if not lst:
            pytest.skip("no signals")
        sid = lst[0]["id"]
        r = client.get(f"{API}/signals/{sid}", timeout=20)
        assert r.status_code == 200
        assert r.json()["id"] == sid

    def test_get_signal_unknown(self, client):
        r = client.get(f"{API}/signals/nonexistent-id-xyz", timeout=20)
        assert r.status_code == 404


# --- stats -----------------------------------------------------------------
class TestStats:
    def test_stats_new_fields(self, client):
        r = client.get(f"{API}/stats", timeout=20)
        assert r.status_code == 200
        d = r.json()
        for k in ("total_today", "active_count", "win_rate_7d", "win_rate_30d",
                  "total_signals", "avg_rr", "ict_active", "premium_active"):
            assert k in d
        assert isinstance(d["ict_active"], int) and d["ict_active"] >= 0
        assert isinstance(d["premium_active"], int) and d["premium_active"] >= 0
        assert d["ict_active"] + d["premium_active"] <= d["active_count"]


# --- kill zone -------------------------------------------------------------
class TestKillZone:
    def test_kill_zone(self, client):
        r = client.get(f"{API}/kill-zone", timeout=20)
        assert r.status_code == 200
        d = r.json()
        for k in ("active_zone", "is_active", "utc_hour", "next_zone", "sessions"):
            assert k in d
        assert len(d["sessions"]) == 3
        assert [s["name"] for s in d["sessions"]] == ["Asian", "London", "New York"]


# --- manual scans ----------------------------------------------------------
class TestScan:
    def test_manual_scan_ict(self, client):
        r = client.post(f"{API}/signals/scan", timeout=180)
        assert r.status_code == 200, r.text
        data = r.json()
        assert "generated" in data and "signals" in data
        assert data["generated"] == len(data["signals"])

    def test_scan_no_duplicates(self, client):
        active = client.get(f"{API}/signals?status=ACTIVE&strategy=ICT", timeout=20).json()
        active_syms = {s["symbol"] for s in active}
        r = client.post(f"{API}/signals/scan", timeout=180)
        assert r.status_code == 200
        for new_sig in r.json()["signals"]:
            assert new_sig["symbol"] not in active_syms

    def test_manual_scan_premium(self, client):
        r = client.post(f"{API}/signals/scan/premium", timeout=180)
        # Premium may return 0 signals — that's valid. Just must not 5xx.
        assert r.status_code == 200, r.text
        data = r.json()
        assert "generated" in data and "signals" in data
        assert data["generated"] == len(data["signals"])
        assert data["generated"] >= 0
        for s in data["signals"]:
            assert s["strategy"] == "PREMIUM"
            assert len(s["ai_grades"]) == 2


# --- Telegram --------------------------------------------------------------
class TestTelegram:
    def test_telegram_status(self, client):
        r = client.get(f"{API}/telegram/status", timeout=20)
        assert r.status_code == 200
        d = r.json()
        assert d["bot_configured"] is True
        assert d["bot_username"] == "elix_tradingbot"
        assert isinstance(d["subscriber_count"], int)
        assert isinstance(d["subscribers"], list)

    def test_telegram_refresh(self, client):
        r = client.post(f"{API}/telegram/refresh", timeout=30)
        assert r.status_code == 200
        d = r.json()
        assert "new_subscribers" in d
        assert isinstance(d["subscribers"], list)

    def test_telegram_test_unknown_chat(self, client):
        r = client.post(f"{API}/telegram/test", json={"chat_id": "999999999999"}, timeout=30)
        assert r.status_code == 200
        assert r.json()["sent"] == 0

    def test_telegram_test_broadcast_null(self, client):
        # chat_id null => broadcast to enabled subs; may be 0 if none subscribed
        r = client.post(f"{API}/telegram/test", json={"chat_id": None}, timeout=30)
        assert r.status_code == 200
        assert "sent" in r.json()
        assert isinstance(r.json()["sent"], int)

    def test_telegram_unsubscribe_unknown(self, client):
        r = client.post(f"{API}/telegram/unsubscribe/does-not-exist", timeout=20)
        assert r.status_code == 200
        assert r.json()["deleted"] == 0
