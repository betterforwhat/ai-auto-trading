"""
tests: 창구(가상 · 모의 · 실전) 시험. 네트워크로 나가지 않고, 진짜 키도 필요 없다. 몇 초면 끝난다.

  python -m unittest discover -s tests -v        (python check_all.py 가 마지막에 같이 돌린다)

증권사 서버 대신 가짜 서버(FakeServer)가 답한다. 요청이 어느 주소로, 어떤 키와 거래 ID 로 나갔는지 적어 두고 그것을 확인한다.

확인하는 것
  · 창구 표: 가상 · 모의 · 실전의 이름, 보여 주는 이름, 필요한 줄
  · 모의와 실전은 서버 주소 · 거래 ID · 키만 다르고, 보내는 내용과 읽는 방법은 같다 (키움 · 한국투자)
  · 실전 창구는 실전 스위치 세 줄이 없으면 검문소에서 막히고, 그때 실전 서버로는 주문 요청이 한 건도 나가지 않는다
  · 주문은 한 번만 보낸다. 답이 없어도 다시 보내지 않는다
  · 연결 시험(1주 사고팔기)은 모의 창구에서만 한다
  · 키 값은 어디에도 출력되지 않는다

여기서 알 수 없는 것
  · 실제 증권사 서버가 이 요청을 받아 주는가. 그것은 키를 넣고 python broker.py 창구이름 (조회만)으로 직접 본다.
"""
import contextlib
import datetime as dt
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# 시험용 가짜 키. 진짜 .env 에 무엇이 있든 이 값이 쓰인다 (먼저 넣어 두면 .env 가 덮어쓰지 않는다).
FAKE_KEYS = {
    "KIWOOM_APP_KEY": "FAKE-KIWOOM-MOCK-KEY", "KIWOOM_APP_SECRET": "FAKE-KIWOOM-MOCK-SECRET",
    "KIWOOM_LIVE_APP_KEY": "FAKE-KIWOOM-LIVE-KEY", "KIWOOM_LIVE_APP_SECRET": "FAKE-KIWOOM-LIVE-SECRET",
    "KIS_APP_KEY": "FAKE-KIS-MOCK-KEY", "KIS_APP_SECRET": "FAKE-KIS-MOCK-SECRET", "KIS_ACCOUNT": "11111111-01",
    "KIS_LIVE_APP_KEY": "FAKE-KIS-LIVE-KEY", "KIS_LIVE_APP_SECRET": "FAKE-KIS-LIVE-SECRET", "KIS_LIVE_ACCOUNT": "22222222-01",
    "KB_APP_KEY": "FAKE-KB-KEY", "KB_APP_SECRET": "FAKE-KB-SECRET", "KIS_ENV": "demo",
}
os.environ.update(FAKE_KEYS)

import requests  # noqa: E402

import broker as B  # noqa: E402
import guard  # noqa: E402
import order as O  # noqa: E402
import settings  # noqa: E402
import test_order as T  # noqa: E402
from ledger import Ledger  # noqa: E402

KIWOOM = {"mockapi.kiwoom.com": "모의", "api.kiwoom.com": "실전"}
KIS = {"openapivts.koreainvestment.com:29443": "모의", "openapi.koreainvestment.com:9443": "실전"}
CODE = "005930"


class FakeResponse:
    def __init__(self, data: dict, status: int = 200):
        self._data, self.status_code, self.headers = data, status, {}

    def json(self) -> dict:
        return self._data


class FakeServer:
    """증권사 서버 대신 답한다. 받은 요청은 calls 에 적어 둔다. 모르는 주소로 나가려 하면 시험을 멈춘다."""

    def __init__(self):
        self.calls: list[dict] = []
        self.silent_orders = False          # True 면 주문을 받고도 답하지 않는다 (응답 없음)

    def orders(self) -> list[dict]:
        return [c for c in self.calls if c["what"] in ("kt10000", "kt10001") or c["path"].endswith("/order-cash")]

    def handle(self, method: str, url: str, headers: dict | None = None, json: dict | None = None,
               params: dict | None = None, **_) -> FakeResponse:
        u = urlsplit(url)
        headers, body = headers or {}, json or params or {}
        call = {"host": u.netloc, "path": u.path, "method": method, "headers": headers, "body": body,
                "what": headers.get("api-id") or headers.get("tr_id") or "token"}
        self.calls.append(call)
        if u.netloc in KIWOOM:
            return FakeResponse(self._kiwoom(call))
        if u.netloc in KIS:
            return FakeResponse(self._kis(call))
        raise AssertionError(f"시험이 모르는 주소로 나가려 했습니다: {url}")

    def _kiwoom(self, c: dict) -> dict:
        if c["path"] == "/oauth2/token":
            return {"return_code": 0, "token": "TOKEN-" + c["body"]["appkey"], "expires_dt": "20991231235959"}
        if c["what"] in ("kt10000", "kt10001"):
            if self.silent_orders:
                raise requests.Timeout("가짜 서버: 답하지 않음")
            return {"return_code": 0, "ord_no": "0000123"}
        return {"return_code": 0,
                "ord_alow_amt": "000001000000",                                              # kt00001 예수금
                "acnt_evlt_remn_indv_tot": [],                                               # kt00018 보유 없음
                "cur_prc": "+70000",                                                         # ka10001 현재가
                "cntr": [{"ord_no": "0000123", "cntr_qty": "3", "cntr_pric": "70000", "oso_qty": "0",
                          "tdy_trde_cmsn": "30", "tdy_trde_tax": "0"}]}                      # ka10076 체결

    def _kis(self, c: dict) -> dict:
        if c["path"] == "/oauth2/tokenP":
            return {"access_token": "TOKEN-" + c["body"]["appkey"], "expires_in": 86400}
        if c["path"].endswith("/order-cash"):
            if self.silent_orders:
                raise requests.Timeout("가짜 서버: 답하지 않음")
            return {"rt_cd": "0", "output": {"ODNO": "0000456"}}
        return {"rt_cd": "0",
                "output1": [] if c["path"].endswith("/inquire-balance") else
                           [{"odno": "0000456", "tot_ccld_qty": "3", "rmn_qty": "0", "avg_prvs": "70000", "sll_buy_dvsn_cd": "02"}],
                "output2": [{"prvs_rcdl_excc_amt": "1000000"}],                              # 잔고의 예수금
                "output": {"stck_prpr": "70000"}}                                            # 현재가


class BrokerTest(unittest.TestCase):
    """시험마다 가짜 서버 하나, 임시 폴더 하나. 진짜 out 폴더 · STOP 파일 · 설정은 건드리지 않는다."""

    def setUp(self):
        self.server = FakeServer()
        self.tmp = Path(tempfile.mkdtemp(prefix="broker_test_"))
        patches = [
            mock.patch.dict(os.environ, FAKE_KEYS),
            mock.patch("requests.post", lambda url, **kw: self.server.handle("POST", url, **kw)),
            mock.patch("requests.request", lambda method, url, **kw: self.server.handle(method, url, **kw)),
            mock.patch("requests.Session.post", lambda _self, url, **kw: self.server.handle("POST", url, **kw)),
            mock.patch("time.sleep", lambda _s: None),                       # 호출 사이의 쉬는 시간은 건너뛴다
            mock.patch.object(settings, "OUT", self.tmp),                    # 토큰 파일 · 연습 계좌는 임시 폴더에
            mock.patch.object(settings, "STOP_FILE", self.tmp / "STOP"),
            mock.patch.object(settings, "PAPER_ACCOUNT", self.tmp / "paper_account.json"),
            mock.patch.object(settings, "MAX_ORDER_KRW", 1_000_000),
            mock.patch.object(settings, "MAX_ORDERS_PER_DAY", 6),
            mock.patch.object(settings, "MAX_DATA_AGE_DAYS", 10),
            mock.patch.object(settings, "PRICE_BAND", 0.15),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.switch(False)

    def switch(self, on: bool, order_limit: int = 500_000, loss_limit: int = 100_000) -> None:
        """실전 스위치 세 줄을 켜거나 끈다 (.env 대신 settings 의 값을 바꾼다)."""
        for name, value in (("LIVE_TRADING", on), ("LIVE_MAX_ORDER_KRW", order_limit if on else 0),
                            ("LIVE_MAX_DAILY_LOSS_KRW", loss_limit if on else 0), ("LIVE_READY", on)):
            p = mock.patch.object(settings, name, value)
            p.start()
            self.addCleanup(p.stop)

    def five(self, b) -> dict:
        """다섯 가지(cash · positions · price · send · status)를 한 번씩 부른다."""
        out = {"cash": b.cash(), "positions": b.positions(), "price": b.price(CODE)}
        out["buy"] = b.send("BUY", CODE, 3)
        out["status"] = b.status(out["buy"], CODE)
        out["sell"] = b.send("SELL", CODE, 3)
        return out

    def a_plan(self, day: dt.date) -> tuple[dict, dt.datetime, str]:
        """삼성전자 3주를 사는 계획서 한 장 (평일 09:05 라고 친다)."""
        last_bar = (day - dt.timedelta(days=1)).isoformat()
        o = {"date": day.isoformat(), "symbol": CODE, "name": "삼성전자", "side": "BUY", "qty": 3, "ref_price": 70000.0,
             "amount": 210000.0, "reason": "시험", "signal_date": last_bar}
        return {"date": day.isoformat(), "signal_date": last_bar, "orders": [o]}, dt.datetime.combine(day, dt.time(9, 5)), last_bar

    def run_plan(self, b, name: str = "ledger") -> tuple[list[dict], Ledger]:
        plan, now, last_bar = self.a_plan(dt.date(2026, 9, 29))               # 화요일
        ledger = Ledger(self.tmp / f"{name}.sqlite")
        results = O.execute(plan, b, ledger, now, approve=lambda text: True, last_close={CODE: 70000.0},
                            quiet=True, verify_file=False, last_bar=last_bar, poll=1, poll_gap=0)
        return results, ledger


class 창구_표(BrokerTest):
    def test_가상_모의_실전이_모두_표에_있다(self):
        kinds = {name: spec.kind for name, spec in B.SPECS.items()}
        self.assertEqual(kinds, {"paper": "가상", "paper2": "가상", "kiwoom": "모의", "kis": "모의",
                                 "kiwoom_live": "실전", "kis_live": "실전", "kb": "실전", "fakelive": "실전"})
        self.assertEqual(set(B.LIVE), {"kiwoom_live", "kis_live"})            # 실제 돈으로 주문이 나가는 창구는 이 둘뿐
        self.assertEqual(set(B.LOCAL), {"paper", "paper2", "fakelive"})       # 내 컴퓨터 안에서만 움직이는 창구
        self.assertEqual(B.READ_ONLY, ("kb",))
        self.assertEqual(B.MENU, ("paper", "kiwoom", "kis", "kiwoom_live", "kis_live"))   # 화면에 처음부터 나오는 창구: 가상 · 모의 · 실전

    def test_보여_주는_이름(self):
        want = {"paper": "연습 계좌", "paper2": "연습 계좌 2", "kiwoom": "키움증권 (모의)", "kis": "한국투자증권 (모의)",
                "kiwoom_live": "키움증권 (실전)", "kis_live": "한국투자증권 (실전)", "kb": "KB증권 (조회만)", "fakelive": "가짜 실전 (시험용)"}
        self.assertEqual({n: B.label(n) for n in B.NAMES}, want)
        self.assertEqual(B.label("kiwoom", True), "키움증권 (모의)")          # 예전 코드처럼 mock 을 같이 넘겨도 같은 이름
        self.assertEqual(B.label("없는창구"), "없는창구")

    def test_없는_창구_이름은_이유를_말하고_멈춘다(self):
        with self.assertRaises(SystemExit) as e:
            B.get_broker("kiwoom-live")                                       # 밑줄이 아니라 붙임표로 잘못 적음
        self.assertIn("kiwoom_live", str(e.exception))

    def test_키가_없으면_어느_줄이_비었는지_말한다(self):
        for name, spec in B.SPECS.items():
            with mock.patch.dict(os.environ, {n: "" for n in spec.needs}):
                self.assertEqual(B.missing(name), list(spec.needs))
                if spec.needs:
                    with self.assertRaises(B.BrokerError) as e:
                        B.get_broker(name)
                    self.assertIn(spec.needs[0], str(e.exception))
        self.assertEqual(self.server.calls, [])                               # 키가 없으면 서버에 묻지도 않는다

    def test_가상_창구는_키도_네트워크도_쓰지_않는다(self):
        b = B.get_broker("paper", as_of="2026-09-28")
        self.assertTrue(b.is_mock)
        no = b.send("BUY", CODE, 1)
        self.assertEqual(b.status(no)["status"], "FILLED")
        self.assertEqual(b.positions(), {CODE: 1})
        self.assertEqual(self.server.calls, [])


class 키움증권(BrokerTest):
    def test_모의와_실전은_서버와_키만_다르다(self):
        seen = {}
        for name, host, key in (("kiwoom", "mockapi.kiwoom.com", "FAKE-KIWOOM-MOCK-KEY"),
                                ("kiwoom_live", "api.kiwoom.com", "FAKE-KIWOOM-LIVE-KEY")):
            self.server.calls.clear()
            b = B.get_broker(name)
            self.assertEqual((b.name, b.is_mock), (name, name == "kiwoom"))
            got = self.five(b)
            calls = self.server.calls
            self.assertEqual({c["host"] for c in calls}, {host})                       # 한 서버로만 나간다
            token = next(c for c in calls if c["what"] == "token")
            self.assertEqual(token["body"]["appkey"], key)                             # 그 서버의 키로 토큰을 받는다
            self.assertTrue(all(c["headers"]["authorization"] == f"Bearer TOKEN-{key}" for c in calls if c["what"] != "token"))
            seen[name] = (got, [(c["path"], c["what"], c["body"]) for c in calls if c["what"] != "token"])
        self.assertEqual(seen["kiwoom"], seen["kiwoom_live"])                           # 보내는 내용과 읽은 결과는 같다
        got, sent = seen["kiwoom_live"]
        self.assertEqual((got["cash"], got["price"], got["buy"]), (1_000_000.0, 70000.0, "0000123"))
        self.assertEqual(got["status"]["status"], "FILLED")
        buy = next(body for path, what, body in sent if what == "kt10000")
        self.assertEqual(buy, {"dmst_stex_tp": "KRX", "stk_cd": CODE, "ord_qty": "3", "ord_uv": "", "trde_tp": "3", "cond_uv": ""})
        self.assertEqual([what for _, what, _ in sent if what in ("kt10000", "kt10001")], ["kt10000", "kt10001"])

    def test_일봉은_모의_키가_있으면_모의_서버에서_없으면_실전_서버에서(self):
        import kiwoom_client as kc
        self.assertEqual(kc.data_client().base_url, kc.MOCK_URL)
        with mock.patch.dict(os.environ, {"KIWOOM_APP_KEY": "", "KIWOOM_APP_SECRET": ""}):
            self.assertEqual(kc.data_client().base_url, kc.LIVE_URL)
            with mock.patch.dict(os.environ, {"KIWOOM_LIVE_APP_KEY": ""}), self.assertRaises(kc.KiwoomError):
                kc.data_client()


class 한국투자증권(BrokerTest):
    def test_모의와_실전은_서버와_거래_ID와_키만_다르다(self):
        seen = {}
        for name, host, key, acct, first in (("kis", "openapivts.koreainvestment.com:29443", "FAKE-KIS-MOCK-KEY", "11111111", "V"),
                                             ("kis_live", "openapi.koreainvestment.com:9443", "FAKE-KIS-LIVE-KEY", "22222222", "T")):
            self.server.calls.clear()
            b = B.get_broker(name)
            self.assertEqual((b.name, b.is_mock), (name, name == "kis"))
            got = self.five(b)
            calls = self.server.calls
            self.assertEqual({c["host"] for c in calls}, {host})
            self.assertEqual(sum(c["what"] == "token" for c in calls), 1)              # 토큰은 한 번만 받고 다시 쓴다
            rest = [c for c in calls if c["what"] != "token"]
            self.assertTrue(all(c["headers"]["appkey"] == key and c["headers"]["authorization"] == f"Bearer TOKEN-{key}" for c in rest))
            trading = [c for c in rest if "/trading/" in c["path"]]
            self.assertTrue(all(c["what"].startswith(first) and c["body"]["CANO"] == acct for c in trading))   # V 모의 · T 실전
            self.assertEqual({c["what"][1:] for c in trading}, {"TTC0012U", "TTC0011U", "TTC8434R", "TTC0081R"})
            self.assertEqual({c["what"] for c in rest if "/quotations/" in c["path"]}, {"FHKST01010100"})
            strip = lambda body: {k: v for k, v in body.items() if k != "CANO"}        # 계좌번호만 빼고 견준다
            seen[name] = (got, [(c["method"], c["path"], c["what"][1:], strip(c["body"])) for c in rest])
        self.assertEqual(seen["kis"], seen["kis_live"])                                 # 보내는 내용과 읽은 결과는 같다
        got, sent = seen["kis_live"]
        self.assertEqual((got["cash"], got["price"], got["buy"]), (1_000_000.0, 70000.0, "0000456"))
        buy = next(body for _, path, what, body in sent if what == "TTC0012U")
        self.assertEqual(buy, {"ACNT_PRDT_CD": "01", "PDNO": CODE, "ORD_DVSN": "01", "ORD_QTY": "3", "ORD_UNPR": "0",
                               "EXCG_ID_DVSN_CD": "KRX"})                        # 시장가 · 한국거래소
        fills = next(body for _, path, what, body in sent if what == "TTC0081R")
        self.assertEqual((fills["EXCG_ID_DVSN_CD"], fills["ODNO"]), ("KRX", "0000456"))   # 체결 조회에는 거래소 구분이 꼭 있어야 한다 (KIS 문서)

    def test_호출_사이를_1초_넘게_띄운다(self):
        """모의투자는 1초에 1건까지다 (KIS 공지 2026.04.20 기준). 조회 뒤에 바로 주문을 보내면 주문이 거절될 수 있다."""
        clock, slept = {"t": 1000.0}, []

        def sleep(sec):
            slept.append(sec)
            clock["t"] += sec

        with mock.patch("time.sleep", sleep), mock.patch("time.monotonic", lambda: clock["t"]):
            for name in ("kis", "kis_live"):
                slept.clear()
                b = B.get_broker(name)
                b.cash(), b.price(CODE), b.send("BUY", CODE, 1)
                self.assertEqual(len(slept), 2, name)                               # 첫 호출은 바로, 그 뒤로는 기다렸다가
                self.assertTrue(all(sec > 1.0 for sec in slept), (name, slept))

    def test_토큰_파일은_모의와_실전을_따로_쓴다(self):
        B.get_broker("kis").cash()
        B.get_broker("kis_live").cash()
        self.assertEqual(sorted(p.name for p in self.tmp.glob("kis*token.json")), ["kis_live_token.json", "kis_token.json"])
        self.assertIn("FAKE-KIS-LIVE-KEY", (self.tmp / "kis_live_token.json").read_text(encoding="utf-8"))   # 가짜 토큰 = TOKEN-키
        self.assertNotIn("FAKE-KIS-LIVE-KEY", (self.tmp / "kis_token.json").read_text(encoding="utf-8"))


class 실전_안전장치(BrokerTest):
    LIVE_ORDER_HOSTS = ("api.kiwoom.com", "openapi.koreainvestment.com:9443")

    def test_스위치가_꺼져_있으면_실전_서버로_주문이_한_건도_나가지_않는다(self):
        for name in B.LIVE:
            self.server.calls.clear()
            results, ledger = self.run_plan(B.get_broker(name), name)
            self.assertEqual(results[0]["status"], "BLOCKED")
            self.assertIn("MOCK", results[0]["why"])
            self.assertEqual(self.server.orders(), [])
            self.assertEqual(ledger.get_order(ledger.order_key("2026-09-29", CODE, "BUY"))["status"], "BLOCKED")

    def test_세_줄_가운데_하나라도_없으면_막힌다(self):
        b = B.get_broker("kis_live")
        for trading, order_limit, loss_limit, want in ((False, 0, 0, False), (True, 0, 0, False), (True, 500_000, 0, False),
                                                       (True, 0, 100_000, False), (True, 500_000, 100_000, True)):
            with mock.patch.object(settings, "LIVE_TRADING", trading), mock.patch.object(settings, "LIVE_MAX_ORDER_KRW", order_limit), \
                    mock.patch.object(settings, "LIVE_MAX_DAILY_LOSS_KRW", loss_limit):
                self.assertEqual(guard.mode_check(b)[1], want, (trading, order_limit, loss_limit))
        self.assertTrue(guard.mode_check(B.get_broker("kis"))[1])                       # 모의 창구는 스위치와 상관없이 통과

    def test_스위치가_켜져_있으면_실전_서버로_한_번만_나간다(self):
        self.switch(True)
        for name, host, what in (("kiwoom_live", "api.kiwoom.com", "kt10000"), ("kis_live", "openapi.koreainvestment.com:9443", "TTTC0012U")):
            self.server.calls.clear()
            results, ledger = self.run_plan(B.get_broker(name), name)
            self.assertEqual(results[0]["status"], "FILLED", results)
            self.assertEqual([(c["host"], c["what"]) for c in self.server.orders()], [(host, what)])
            row = ledger.get_order(ledger.order_key("2026-09-29", CODE, "BUY"))
            self.assertEqual((row["status"], row["broker"], row["fill_qty"]), ("FILLED", name, 3))

    def test_한_건_한도를_넘는_주문은_실전에서_막힌다(self):
        self.switch(True, order_limit=100_000)                                          # 주문은 210,000원어치
        with mock.patch.object(settings, "MAX_ORDER_KRW", 100_000):                     # settings.py 가 실전 한도 안으로 줄여 둔 값
            results, _ = self.run_plan(B.get_broker("kis_live"))
        self.assertEqual(results[0]["status"], "BLOCKED")
        self.assertIn("SIZE", results[0]["why"])
        self.assertEqual(self.server.orders(), [])

    def test_STOP_파일이_있으면_스위치가_켜져_있어도_나가지_않는다(self):
        self.switch(True)
        settings.STOP_FILE.touch()
        results, _ = self.run_plan(B.get_broker("kiwoom_live"))
        self.assertEqual(results[0]["status"], "BLOCKED")
        self.assertEqual(self.server.orders(), [])

    def test_답이_없어도_주문을_다시_보내지_않는다(self):
        self.switch(True)
        self.server.silent_orders = True
        for name in ("kiwoom", "kis", "kiwoom_live", "kis_live"):
            self.server.calls.clear()
            b = B.get_broker(name)
            plan, now, last_bar = self.a_plan(dt.date(2026, 9, 29))
            ledger = Ledger(self.tmp / f"silent_{name}.sqlite")
            for _ in range(2):                                                          # 같은 계획을 두 번 돌려도
                O.execute(plan, b, ledger, now, approve=lambda text: True, last_close={CODE: 70000.0},
                          quiet=True, verify_file=False, last_bar=last_bar, poll=1, poll_gap=0)
            self.assertEqual(len(self.server.orders()), 1, name)                        # 서버로 나간 주문은 한 건
            self.assertEqual(ledger.get_order(ledger.order_key("2026-09-29", CODE, "BUY"))["status"], "UNKNOWN")

    def test_연결_시험은_증권사_모의_창구에서만_한다(self):
        self.assertIsNone(T.refuse_name("kiwoom"))
        self.assertIsNone(T.refuse_name("kis"))
        for name in ("paper", "paper2", "kiwoom_live", "kis_live", "kb", "fakelive"):
            self.assertTrue(T.refuse_name(name), name)

    def test_장부는_창구마다_하나이고_어떤_길로_골라도_같은_파일이다(self):
        import brokers
        self.assertEqual(settings.ledger_name("paper"), "ledger.sqlite")
        self.assertEqual(settings.ledger_name("kiwoom"), "ledger_kiwoom.sqlite")
        self.assertEqual(settings.ledger_name("kiwoom_live"), "ledger_kiwoom_live.sqlite")
        self.assertEqual(settings.ledger_name("kis_live"), "ledger_kis_live.sqlite")
        files = [settings.ledger_name(n) for n in B.NAMES]
        self.assertEqual(len(set(files)), len(files))                                   # 두 창구가 한 장부를 같이 쓰지 않는다
        for main in B.NAMES:                                                            # ORDER_BROKER 가 무엇이든
            with mock.patch.object(settings, "ORDER_BROKER", main):
                for name in B.NAMES:
                    self.assertEqual(brokers.ledger_path(name), settings.OUT / settings.ledger_name(name))
                    with brokers.use(name):                                             # --all 이 창구를 바꿔 가며 돌 때도
                        self.assertEqual(settings.LEDGER_DB, settings.OUT / settings.ledger_name(name))


class 설정_점검(BrokerTest):
    def test_설정_점검은_네트워크로_나가지_않고_키_값을_보여_주지_않는다(self):
        import doctor
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            doctor.setup()
        text = out.getvalue()
        self.assertEqual(self.server.calls, [])
        for value in FAKE_KEYS.values():
            if value != "demo":
                self.assertNotIn(value, text)
        for name in B.NAMES:
            self.assertIn(name, text)                                                   # 창구가 전부 표에 나온다
        self.assertIn("실전 스위치  꺼짐", text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
