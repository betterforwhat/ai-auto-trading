"""
broker: 주문 창구. 어느 창구든 같은 다섯 가지만 한다.

  cash()               주문에 쓸 수 있는 현금
  positions()          {종목코드: 보유 수량}
  price(code)          지금 가격
  send(side, code, qty)  시장가 주문 → 주문번호 (접수)
  status(order_no, code) 그 주문이 어떻게 됐나 → {status, fill_qty, fill_price, fee, tax}  (체결)

창구는 세 종류: 가상 · 모의 · 실전. .env 의 ORDER_BROKER 한 줄로 고른다 (이름과 종류는 맨 아래 '창구 표').
  가상  paper · paper2   PaperBroker     내 컴퓨터 안의 연습 계좌. 키 · 돈 없이 연습. 주문하면 바로 체결된 것으로 적는다.
  모의  kiwoom           KiwoomBroker    키움증권 모의투자 서버 (mockapi.kiwoom.com)
        kis              KisBroker       한국투자증권 모의투자 서버 (openapivts.koreainvestment.com:29443)
  실전  kiwoom_live      KiwoomBroker    키움증권 실전 서버 (api.kiwoom.com). 실제 돈이 움직인다
        kis_live         KisBroker       한국투자증권 실전 서버 (openapi.koreainvestment.com:9443). 실제 돈이 움직인다
        kb               KbBroker        KB증권 Open API (developer.kbsec.com:32484). 모의투자가 없는 실제 계좌라 조회만. 주문은 거절
  시험  fakelive         FakeLiveBroker  가짜 실전. 내 컴퓨터 안에서만 움직이고 네트워크로 나가지 않지만 '실전'으로 표시된다.
                                         실전 스위치와 검문소가 제대로 막고 여는지 돈 없이 시험하는 용도.

모의와 실전은 같은 코드다. 다른 것은 서버 주소 · 거래 ID · 읽는 키 이름뿐이다 (kiwoom_client.py 의 KEYS, KisBroker 의 SERVERS).
  키움      kt10000 매수 / kt10001 매도 / ka10076 체결 / kt00018 잔고 / kt00001 예수금 / ka10001 현재가  (모의 · 실전 같음)
  한국투자  모의 VTTC0012U 매수 / VTTC0011U 매도 / VTTC0081R 체결 / VTTC8434R 잔고
            실전 TTTC0012U 매수 / TTTC0011U 매도 / TTTC0081R 체결 / TTTC8434R 잔고      현재가 FHKST01010100 은 같음

실전 창구로 주문이 나가려면 세 가지가 모두 있어야 한다. 하나라도 없으면 주문은 나가지 않는다.
  ① ORDER_BROKER(또는 화면의 '창구 고르기')가 실전 창구  ② 그 창구의 실전 키  ③ 실전 스위치 세 줄 (settings.py · 검문소 [2])
실전 창구에서는 승인 건너뛰기(--yes)를 쓸 수 없고, 연결 시험(test_order.py)도 하지 않는다.

여러 창구를 한 번에 보려면 BROKERS=paper,kiwoom,kiwoom_live (brokers.py).
창구를 하나 더 붙이려면 다섯 가지를 가진 클래스를 만들고 '창구 표'에 한 줄을 더한다 (docs/창구_하나_더_붙이기.md).

실행  python broker.py              ORDER_BROKER 창구의 현금 · 보유를 조회만 한다 (주문 없음)
      python broker.py kiwoom_live  이름을 주면 그 창구를 조회한다 (키를 넣은 뒤 연결 확인용)
"""
from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import cost
import settings


class BrokerError(RuntimeError):
    pass


class BrokerTimeout(BrokerError):
    """주문을 보냈는데 답을 못 받았다. 접수됐는지 모른다 → 다시 보내지 말고 상태부터 조회."""


def ask_again(call: Callable[[], dict], tr_id: str, retry: int = 2, gap: float = 1.0) -> dict:
    """조회 한 건을 부른다. 실패하면 gap 초 쉬고 retry 번까지 다시 묻는다. 조회 전용 (주문에는 쓰지 않는다)."""
    import requests
    for i in range(retry + 1):
        try:
            return call()
        except (BrokerError, requests.RequestException, ValueError) as e:
            why = str(e) if isinstance(e, BrokerError) else f"{tr_id} 실패: {type(e).__name__}"
            if i < retry:
                time.sleep(gap)
    raise BrokerError(f"{why} ({gap:.0f}초 간격으로 {retry + 1}번 물어도 같음)")


# ── 연습 계좌 ─────────────────────────────────────────────
class PaperBroker:
    name, is_mock = "paper", True
    local = True                     # 내 컴퓨터 안에서만 움직이는 창구 → 지난 날짜로 연습해도 된다

    def __init__(self, path: Path | str | None = None, price_fn: Callable[[str], float] | None = None,
                 seed: int | None = None):
        self.path = Path(path or settings.PAPER_ACCOUNT)
        self.price_fn = price_fn or _last_close
        if self.path.exists():
            self.acct = json.loads(self.path.read_text(encoding="utf-8"))
        else:
            self.acct = {"cash": float(seed or settings.SEED), "positions": {}, "orders": {}, "seq": 0}
            self._save()

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.acct, ensure_ascii=False, indent=2), encoding="utf-8")

    def cash(self) -> float:
        return self.acct["cash"]

    def positions(self) -> dict[str, int]:
        return {c: q for c, q in self.acct["positions"].items() if q}

    def price(self, code: str) -> float:
        return float(self.price_fn(code))

    def send(self, side: str, code: str, qty: int) -> str:
        px = cost.fill_price(side, self.price(code))
        if side == "BUY":
            out, fee = cost.buy(qty, px)
            if out > self.acct["cash"] + 1e-6:
                raise BrokerError(f"현금 부족: 필요 {out:,.0f}원 / 보유 {self.acct['cash']:,.0f}원")
            self.acct["cash"] -= out
            self.acct["positions"][code] = self.acct["positions"].get(code, 0) + qty
            tax = 0.0
        else:
            if qty > self.acct["positions"].get(code, 0):
                raise BrokerError(f"보유 수량 부족: 주문 {qty}주 / 보유 {self.acct['positions'].get(code, 0)}주")
            inn, fee, tax = cost.sell(qty, px)
            self.acct["cash"] += inn
            self.acct["positions"][code] -= qty
        self.acct["seq"] += 1
        no = f"P{self.acct['seq']:06d}"
        self.acct["orders"][no] = {"side": side, "code": code, "qty": qty, "status": "FILLED",
                                   "fill_qty": qty, "fill_price": px, "fee": fee, "tax": tax}
        self._save()
        return no

    def status(self, order_no: str, code: str = "") -> dict:
        o = self.acct["orders"].get(order_no)
        return dict(o) if o else {"status": "UNKNOWN", "fill_qty": 0, "fill_price": 0.0, "fee": 0.0, "tax": 0.0}


def open_on(date: str) -> Callable[[str], float]:
    """연습용 '지금 가격': 그 날의 시가. 그 날 일봉이 없으면 그 전 마지막 종가."""
    import sqlite3

    def fn(code: str) -> float:
        con = sqlite3.connect(settings.PRICES_DB)
        row = con.execute("SELECT open FROM prices WHERE symbol=? AND date=?", (code, date)).fetchone() or \
            con.execute("SELECT close FROM prices WHERE symbol=? AND date<? ORDER BY date DESC LIMIT 1", (code, date)).fetchone()
        con.close()
        if not row:
            raise BrokerError(f"{code}: {date} 이전 가격이 없습니다")
        return float(row[0])
    return fn


def _last_close(code: str) -> float:
    """연습 계좌의 기본 '지금 가격' = 일봉 창고의 마지막 종가"""
    import sqlite3
    con = sqlite3.connect(settings.PRICES_DB)
    row = con.execute("SELECT close FROM prices WHERE symbol=? ORDER BY date DESC LIMIT 1", (code,)).fetchone()
    con.close()
    if not row:
        raise BrokerError(f"{code}: 일봉 창고에 가격이 없습니다")
    return float(row[0])


# ── 시험용 가짜 실전 창구 ─────────────────────────────────────
class FakeLiveBroker(PaperBroker):
    """연습 계좌와 같은 계산, 같은 파일 방식. 네트워크로는 절대 나가지 않는다.
    다른 점은 둘뿐: 이름이 fakelive 이고, 모의가 아닌 실전 창구(is_mock=False)로 표시된다. 계좌 파일도 따로 쓴다."""
    name, is_mock = "fakelive", False

    def __init__(self, path: Path | str | None = None, price_fn: Callable[[str], float] | None = None,
                 seed: int | None = None):
        super().__init__(path or settings.OUT / "fakelive_account.json", price_fn, seed)


# ── 키움증권 (모의 · 실전) ──────────────────────────────────────
class KiwoomBroker:
    """키움증권 REST API. 모의투자 서버와 실전 서버를 같은 코드로 쓴다 (live=True 면 실전).
    서버 주소와 읽는 키 이름은 kiwoom_client.py 가 정한다. 키는 .env 에서만 읽고 어디에도 출력하지 않는다.

    .env 에 필요한 줄
      모의  KIWOOM_APP_KEY=…       KIWOOM_APP_SECRET=…
      실전  KIWOOM_LIVE_APP_KEY=…  KIWOOM_LIVE_APP_SECRET=…
    """
    name = "kiwoom"
    ORDER_URL, ACNT_URL, INFO_URL = "/api/dostk/ordr", "/api/dostk/acnt", "/api/dostk/stkinfo"

    def __init__(self, live: bool = False):
        import kiwoom_client as kc
        try:
            self.kc, self.cli = kc, kc.KiwoomClient(live=live)
        except kc.KiwoomError as e:                       # 키가 없을 때: 파이썬 오류 대신 이유 한 줄
            raise BrokerError(f"{e} 키움증권 {'실전' if live else '모의투자'} 키를 .env 에 넣고 다시 실행합니다.") from e
        self.name = "kiwoom_live" if live else "kiwoom"
        self.is_mock = "mockapi" in self.cli.base_url     # 모의 서버가 아니면 검문소 [2] 가 실전 스위치를 묻는다

    def _wait(self) -> None:
        gap = time.monotonic() - self.cli.last_call_at
        if gap < self.kc.PAGE_DELAY_SEC:
            time.sleep(self.kc.PAGE_DELAY_SEC - gap)

    def _call(self, api_id: str, url: str, body: dict) -> dict:
        self._wait()
        data, _ = self.cli._call(api_id, url, body)
        return data

    def cash(self) -> float:
        return float(self.kc._num(self._call("kt00001", self.ACNT_URL, {"qry_tp": "2"})["ord_alow_amt"]))

    def positions(self) -> dict[str, int]:
        d = self._call("kt00018", self.ACNT_URL, {"qry_tp": "1", "dmst_stex_tp": "KRX"})
        out = {}
        for r in d.get("acnt_evlt_remn_indv_tot", []) or []:
            q = int(self.kc._num(r["rmnd_qty"]))
            if q:
                out[r["stk_cd"].replace("A", "")] = q
        return out

    def price(self, code: str) -> float:
        return float(self.kc._num(self._call("ka10001", self.INFO_URL, {"stk_cd": code})["cur_prc"]))

    def send(self, side: str, code: str, qty: int) -> str:
        import requests
        api_id = "kt10000" if side == "BUY" else "kt10001"
        body = {"dmst_stex_tp": "KRX", "stk_cd": code, "ord_qty": str(qty), "ord_uv": "", "trde_tp": "3", "cond_uv": ""}
        try:
            d = self._call(api_id, self.ORDER_URL, body)        # trde_tp 3 = 시장가
        except (requests.Timeout, requests.ConnectionError) as e:
            raise BrokerTimeout(f"{api_id} 응답 없음: {type(e).__name__}") from e
        except self.kc.KiwoomError as e:
            raise BrokerError(str(e)) from e
        if not d.get("ord_no"):
            raise BrokerError(f"{api_id} 주문번호 없음: {d.get('return_msg')}")
        return str(d["ord_no"])

    def status(self, order_no: str, code: str = "") -> dict:
        """ka10076 체결요청에서 이 주문번호의 체결 수량·가격을 모은다."""
        d = self._call("ka10076", self.ACNT_URL, {"qry_tp": "1" if code else "0", "sell_tp": "0", "stex_tp": "0",
                                                  "stk_cd": code, "ord_no": ""})
        rows = [r for r in d.get("cntr", []) or [] if str(r.get("ord_no", "")).lstrip("0") == str(order_no).lstrip("0")]
        if not rows:
            return {"status": "SUBMITTED", "fill_qty": 0, "fill_price": 0.0, "fee": 0.0, "tax": 0.0}
        n = self.kc._num
        fq = sum(int(n(r.get("cntr_qty") or 0)) for r in rows)
        amount = sum(int(n(r.get("cntr_qty") or 0)) * float(n(r.get("cntr_pric") or 0)) for r in rows)
        left = min(int(n(r.get("oso_qty") or 0)) for r in rows)
        return {"status": "FILLED" if fq and left == 0 else ("PARTIAL" if fq else "SUBMITTED"),
                "fill_qty": fq, "fill_price": amount / fq if fq else 0.0,
                "fee": sum(float(n(r.get("tdy_trde_cmsn") or 0)) for r in rows),
                "tax": sum(float(n(r.get("tdy_trde_tax") or 0)) for r in rows)}


# ── 한국투자증권 (모의 · 실전) ─────────────────────────────────────
class KisBroker:
    """한국투자증권 KIS Developers. 모의투자 서버와 실전 서버를 같은 코드로 쓴다 (live=True 면 실전).
    키는 .env 에서만 읽고 어디에도 출력하지 않는다.

    .env 에 필요한 줄 (계좌번호는 앞 8자리-뒤 2자리)
      모의  KIS_APP_KEY=…       KIS_APP_SECRET=…       KIS_ACCOUNT=12345678-01
      실전  KIS_LIVE_APP_KEY=…  KIS_LIVE_APP_SECRET=…  KIS_LIVE_ACCOUNT=12345678-01
    """
    name = "kis"
    # 모의와 실전이 다른 것은 이 표가 전부다: 서버 주소 · 거래 ID 의 첫 글자(V 모의 / T 실전) · 읽는 키 이름 · 토큰 파일
    SERVERS = {
        False: {"url": "https://openapivts.koreainvestment.com:29443", "env": "KIS", "token": "kis_token.json",
                "tr": {"BUY": "VTTC0012U", "SELL": "VTTC0011U", "BALANCE": "VTTC8434R", "FILLS": "VTTC0081R", "PRICE": "FHKST01010100"}},
        True: {"url": "https://openapi.koreainvestment.com:9443", "env": "KIS_LIVE", "token": "kis_live_token.json",
               "tr": {"BUY": "TTTC0012U", "SELL": "TTTC0011U", "BALANCE": "TTTC8434R", "FILLS": "TTTC0081R", "PRICE": "FHKST01010100"}},
    }
    BASE_URL, TR = SERVERS[False]["url"], SERVERS[False]["tr"]       # 예전 이름 (= 모의투자). 창구를 열면 그 창구의 값으로 바뀐다
    GAP_SEC = 1.1                                                    # 부르는 간격(초). 모의투자는 1초에 1건, 실전은 1초에 18건까지 (KIS 공지 2026.04.20 기준).
    #                                                                  실전에서도 같은 간격으로 천천히 부른다 (하루 한 번 도는 시스템이라 빠를 필요가 없다)
    QUERY_RETRY, RETRY_GAP_SEC = 2, 1.0                              # 조회가 실패하면 1초 쉬고 두 번까지 다시 묻는다 (주문은 다시 보내지 않는다)
    EXCHANGE = "KRX"                                                 # 거래소 구분(EXCG_ID_DVSN_CD). 한국거래소만 쓴다. 모의투자는 KRX 만 된다

    def __init__(self, live: bool = False):
        server = self.SERVERS[bool(live)]
        env, kind = server["env"], ("실전" if live else "모의투자")
        self.live, self.name = bool(live), ("kis_live" if live else "kis")
        self.BASE_URL, self.TR = server["url"], server["tr"]
        self.key, self.secret = os.getenv(f"{env}_APP_KEY") or "", os.getenv(f"{env}_APP_SECRET") or ""
        if not self.key or not self.secret or "여기에" in self.key + self.secret:
            raise BrokerError(f"{env}_APP_KEY 와 {env}_APP_SECRET 이 .env 에 없습니다. "
                              f"한국투자증권 {kind} 키를 .env 에 넣고 다시 실행합니다.")
        if not live and (os.getenv("KIS_ENV") or "demo").lower() != "demo":
            raise BrokerError("KIS_ENV 가 demo 가 아닙니다. kis 창구는 모의투자 서버만 씁니다. "
                              "실전은 ORDER_BROKER=kis_live 로 고르고 실전 키는 KIS_LIVE_ 로 시작하는 줄에 넣습니다.")
        acct = (os.getenv(f"{env}_ACCOUNT") or "").replace("-", "").strip()
        if len(acct) != 10 or not acct.isdigit():
            raise BrokerError(f"{env}_ACCOUNT 가 .env 에 없거나 모양이 다릅니다. "
                              f"{kind} 계좌번호를 {env}_ACCOUNT=12345678-01 모양으로 .env 에 넣습니다.")
        self.cano, self.prdt = acct[:8], acct[8:]
        self.is_mock = "openapivts" in self.BASE_URL                 # 모의 서버가 아니면 검문소 [2] 가 실전 스위치를 묻는다
        self.token_file = settings.OUT / server["token"]             # 토큰은 out 폴더에 저장해 두고 하루 동안 다시 쓴다 (모의 · 실전 따로)
        #   (한국투자는 토큰을 새로 받을 때마다 알림톡을 보낸다. 유효기간 1일)
        self.last_call_at = 0.0

    # ── 토큰과 호출 ──
    def _token(self) -> str:
        import requests
        if self.token_file.exists():
            t = json.loads(self.token_file.read_text(encoding="utf-8"))
            if t.get("expires_at", 0) > time.time() + 300:
                return t["access_token"]
        r = requests.post(self.BASE_URL + "/oauth2/tokenP", timeout=10,
                          json={"grant_type": "client_credentials", "appkey": self.key, "appsecret": self.secret})
        d = r.json()
        if "access_token" not in d:
            raise BrokerError(f"토큰을 받지 못했습니다: {d.get('error_description') or d.get('msg1') or r.status_code}")
        self.token_file.write_text(json.dumps({"access_token": d["access_token"],
                                               "expires_at": time.time() + int(d.get("expires_in") or 86400)}), encoding="utf-8")
        return d["access_token"]

    def _headers(self, tr_id: str) -> dict:
        return {"content-type": "application/json; charset=utf-8", "authorization": f"Bearer {self._token()}",
                "appkey": self.key, "appsecret": self.secret, "tr_id": tr_id, "custtype": "P"}

    def _call(self, method: str, path: str, tr_id: str, params: dict) -> dict:
        import requests
        gap = time.monotonic() - self.last_call_at
        if gap < self.GAP_SEC:
            time.sleep(self.GAP_SEC - gap)
        kw = {"params": params} if method == "GET" else {"json": params}
        r = requests.request(method, self.BASE_URL + path, headers=self._headers(tr_id), timeout=10, **kw)
        self.last_call_at = time.monotonic()
        d = r.json()
        if str(d.get("rt_cd")) != "0":
            raise BrokerError(f"{tr_id} 실패: {d.get('msg1') or r.status_code}")
        return d

    def _query(self, path: str, tr_id: str, params: dict) -> dict:
        """조회(잔고 · 현금 · 현재가 · 체결)만 쓰는 길. 실패하면 1초 쉬고 두 번까지 다시 묻는다.
        모의투자 서버는 같은 조회에 '호출 후처리(MCI전송) 오류' 를 자주 돌려주고, 잠깐 뒤에 다시 물으면 답한다.
        조회는 몇 번 물어도 계좌가 바뀌지 않는다. 주문(send)은 이 길을 쓰지 않는다."""
        import requests
        try:
            self._token()                                            # 토큰 발급 실패는 다시 묻지 않는다 (새로 받을 때마다 알림톡이 온다)
        except requests.RequestException as e:
            raise BrokerError(f"토큰을 받지 못했습니다: {type(e).__name__}") from e
        return ask_again(lambda: self._call("GET", path, tr_id, params), tr_id, self.QUERY_RETRY, self.RETRY_GAP_SEC)

    def _balance(self) -> dict:
        return self._query("/uapi/domestic-stock/v1/trading/inquire-balance", self.TR["BALANCE"], {
            "CANO": self.cano, "ACNT_PRDT_CD": self.prdt, "AFHR_FLPR_YN": "N", "OFL_YN": "", "INQR_DVSN": "02",
            "UNPR_DVSN": "01", "FUND_STTL_ICLD_YN": "N", "FNCG_AMT_AUTO_RDPT_YN": "N", "PRCS_DVSN": "00",
            "CTX_AREA_FK100": "", "CTX_AREA_NK100": ""})

    # ── 다섯 동작 ──
    def cash(self) -> float:
        """D+2 예수금(결제가 끝난 뒤 남는 현금)을 주문에 쓸 수 있는 현금으로 본다."""
        return float(self._balance()["output2"][0]["prvs_rcdl_excc_amt"])

    def positions(self) -> dict[str, int]:
        out = {}
        for r in self._balance().get("output1", []) or []:
            q = int(float(r.get("hldg_qty") or 0))
            if q:
                out[r["pdno"]] = q
        return out

    def price(self, code: str) -> float:
        d = self._query("/uapi/domestic-stock/v1/quotations/inquire-price", self.TR["PRICE"],
                       {"FID_COND_MRKT_DIV_CODE": "J", "FID_INPUT_ISCD": code})
        return float(d["output"]["stck_prpr"])

    def send(self, side: str, code: str, qty: int) -> str:
        import requests
        body = {"CANO": self.cano, "ACNT_PRDT_CD": self.prdt, "PDNO": code,
                "ORD_DVSN": "01", "ORD_QTY": str(qty), "ORD_UNPR": "0",           # ORD_DVSN 01 = 시장가 (단가는 "0")
                "EXCG_ID_DVSN_CD": self.EXCHANGE}
        try:                                                                       # 주문은 한 번만 보낸다. 실패해도 다시 보내지 않는다
            d = self._call("POST", "/uapi/domestic-stock/v1/trading/order-cash", self.TR[side], body)
        except (requests.Timeout, requests.ConnectionError) as e:
            raise BrokerTimeout(f"{self.TR[side]} 응답 없음: {type(e).__name__}") from e
        no = (d.get("output") or {}).get("ODNO")
        if not no:
            raise BrokerError(f"{self.TR[side]} 주문번호 없음: {d.get('msg1')}")
        return str(no)

    def status(self, order_no: str, code: str = "") -> dict:
        """오늘의 주문 체결 조회에서 이 주문번호의 체결 수량 · 평균가를 읽는다. 수수료 · 세금은 settings 의 비율로 계산."""
        today = time.strftime("%Y%m%d")
        d = self._query("/uapi/domestic-stock/v1/trading/inquire-daily-ccld", self.TR["FILLS"], {
            "CANO": self.cano, "ACNT_PRDT_CD": self.prdt, "INQR_STRT_DT": today, "INQR_END_DT": today,
            "SLL_BUY_DVSN_CD": "00", "INQR_DVSN": "00", "PDNO": code, "CCLD_DVSN": "00", "ORD_GNO_BRNO": "",
            "ODNO": order_no, "INQR_DVSN_3": "00", "INQR_DVSN_1": "", "CTX_AREA_FK100": "", "CTX_AREA_NK100": "",
            "EXCG_ID_DVSN_CD": self.EXCHANGE})
        rows = [r for r in d.get("output1", []) or [] if str(r.get("odno", "")).lstrip("0") == str(order_no).lstrip("0")]
        if not rows:
            return {"status": "SUBMITTED", "fill_qty": 0, "fill_price": 0.0, "fee": 0.0, "tax": 0.0}
        r = rows[0]
        fq, left = int(float(r.get("tot_ccld_qty") or 0)), int(float(r.get("rmn_qty") or 0))
        px = float(r.get("avg_prvs") or 0)
        sell = str(r.get("sll_buy_dvsn_cd")) == "01"                    # 01 매도 · 02 매수
        fee = fq * px * settings.FEE_RATE
        tax = fq * px * settings.SELL_TAX_RATE if sell else 0.0
        return {"status": "FILLED" if fq and left == 0 else ("PARTIAL" if fq else "SUBMITTED"),
                "fill_qty": fq, "fill_price": px, "fee": fee, "tax": tax}


# ── KB증권 (조회만) ─────────────────────────────────────────
class KbBroker:
    """KB증권 Open API. **조회만 한다.** KB증권은 모의투자가 없어 이 창구는 실제 계좌다. 주문(send)과 체결 조회(status)는 만들지 않았다.

    명세: KB증권 Open API 포털(openapi.kbsec.com) 개발가이드 · API 문서 (2026-11-28 에 읽은 것)
      접속 주소   https://developer.kbsec.com:32484  (운영 하나뿐. 해외 IP · VPN 은 막힌다)
      본문        {"dataHeader": {"ipAddr", "macAddr"}, "dataBody": {...}}  → 응답 dataHeader.resultCode "200" 이 성공
      토큰        POST /oauth2/token  dataBody {appKey, appSecret, grantType}  → access_token · expires_in
      현금        SSQM1802  POST /api/v1/ssqm1802  → ordr_psbl_csh (주문가능현금, 0 으로 채운 18자리 글자)
      보유        SSQM1801  POST /api/v1/ssqm1801  → Record1[] is_no("A005930") · gnrl_q(일반수량), 다음 쪽은 nxt_key
      현재가      IVU10140  POST /api/v1/ivu10140  → now_prc
    **실제 KB 서버의 응답으로는 한 번도 대 보지 못했다.** 내 컴퓨터 안의 가짜 서버로만 시험했다.
    요청에 계좌번호가 없다(앱키를 신청한 계좌에 묶인다). .env 에는 두 줄: KB_APP_KEY=…  KB_APP_SECRET=…
    """
    name, is_mock, read_only = "kb", False, True
    BASE_URL = "https://developer.kbsec.com:32484"
    TR = {"CASH": "SSQM1802", "HOLD": "SSQM1801", "PRICE": "IVU10140"}
    GAP_SEC = 0.6                                                   # 부를 수 있는 횟수는 문서에서 확인하지 못했다. 천천히 부른다
    QUERY_RETRY, RETRY_GAP_SEC = 2, 1.0                             # 프롬프트 A 와 같은 다시 묻기 (ask_again)
    REFUSE = "KB 창구는 조회만 합니다. 실제 계좌라 주문은 만들지 않았습니다."

    def __init__(self):
        self.key, self.secret = os.getenv("KB_APP_KEY") or "", os.getenv("KB_APP_SECRET") or ""
        if not self.key or not self.secret:
            raise BrokerError("KB_APP_KEY 와 KB_APP_SECRET 이 .env 에 없습니다. "
                              "KB증권 Open API 에서 받은 앱키와 시크릿을 .env 에 두 줄로 넣고 다시 실행합니다.")
        self.token_file = settings.OUT / "kb_token.json"             # 토큰은 out 폴더에 저장해 두고 하루 동안 다시 쓴다
        self.last_call_at = 0.0

    @staticmethod
    def _body(data: dict) -> dict:
        # dataHeader 의 ipAddr · macAddr 에 무엇을 넣어야 하는지는 문서에서 확인하지 못해 빈 값으로 보낸다.
        # 실제 서버가 이것 때문에 거절하면 여기부터 고친다.
        return {"dataHeader": {"ipAddr": "", "macAddr": ""}, "dataBody": data}

    def _token(self) -> str:
        import requests
        if self.token_file.exists():
            t = json.loads(self.token_file.read_text(encoding="utf-8"))
            if t.get("expires_at", 0) > time.time() + 300:
                return t["access_token"]
        try:
            r = requests.post(self.BASE_URL + "/oauth2/token", timeout=10, headers={"Content-Type": "application/json"},
                              json=self._body({"appKey": self.key, "appSecret": self.secret, "grantType": "client_credentials"}))
            d = r.json()
        except (requests.RequestException, ValueError) as e:
            raise BrokerError(f"토큰을 받지 못했습니다: {type(e).__name__}") from e
        body = d.get("dataBody") or {}
        if "access_token" not in body:
            raise BrokerError(f"토큰을 받지 못했습니다: {(d.get('dataHeader') or {}).get('resultMessage') or r.status_code}")
        self.token_file.write_text(json.dumps({"access_token": body["access_token"],
                                               "expires_at": time.time() + int(body.get("expires_in") or 86400)}), encoding="utf-8")
        return body["access_token"]

    def _call(self, path: str, tr_id: str, data: dict) -> dict:
        import requests
        gap = time.monotonic() - self.last_call_at
        if gap < self.GAP_SEC:
            time.sleep(self.GAP_SEC - gap)
        r = requests.post(self.BASE_URL + path, timeout=10, json=self._body(data),
                          headers={"Content-Type": "application/json", "Authorization": f"Bearer {self._token()}"})
        self.last_call_at = time.monotonic()
        d = r.json()
        head = d.get("dataHeader") or {}
        if str(head.get("resultCode")) != "200":
            raise BrokerError(f"{tr_id} 실패: {head.get('resultMessage') or r.status_code}")
        return d.get("dataBody") or {}

    def _query(self, path: str, tr_id: str, data: dict) -> dict:
        self._token()                                                # 토큰 받기는 다시 묻지 않는다
        return ask_again(lambda: self._call(path, tr_id, data), tr_id, self.QUERY_RETRY, self.RETRY_GAP_SEC)

    @staticmethod
    def _num(v) -> float:
        """'000000000500000000' 같은 금액 글자 → 숫자 (앞의 0 을 뗀다)"""
        s = str(v or "").strip().replace(",", "")
        return float(s) if s else 0.0

    # ── 되는 것: 조회 셋 ──
    def cash(self) -> float:
        return self._num(self._query("/api/v1/ssqm1802", self.TR["CASH"], {"is_no": ""}).get("ordr_psbl_csh"))

    def positions(self) -> dict[str, int]:
        out, nxt = {}, ""
        for _ in range(20):                                         # 다음 쪽(nxt_key)이 있으면 이어서. 최대 20쪽
            # inq_clsf: 문서 설명은 0 현금주식매도 · 1 현금주식예약 …, 공식 샘플은 "1" 을 썼다.
            # 보유 수량을 보려는 것이라 "0" 으로 두었다. 어느 값이 맞는지 실제 계좌로는 확인하지 못했다.
            d = self._query("/api/v1/ssqm1801", self.TR["HOLD"], {"inq_clsf": "0", "is_no": "", "mkt_tm_ccd": "1", "nxt_key": nxt})
            for r in d.get("Record1") or []:
                q = int(self._num(r.get("gnrl_q")))
                if q:
                    code = str(r.get("is_no", "")).strip().lstrip("A")
                    out[code] = out.get(code, 0) + q
            nxt = str(d.get("nxt_key") or "").strip()
            if not nxt:
                break
        return out

    def price(self, code: str) -> float:
        return self._num(self._query("/api/v1/ivu10140", self.TR["PRICE"], {"excg_clsf": "1", "shrt_cd": code}).get("now_prc"))

    # ── 안 되는 것: 주문 · 체결 조회 ──
    def send(self, side: str, code: str, qty: int) -> str:
        raise BrokerError(self.REFUSE)

    def status(self, order_no: str, code: str = "") -> dict:
        raise BrokerError(self.REFUSE)


# ── 창구 표 ─────────────────────────────────────────────────
# 만든 창구는 전부 이 표에 있다. 창구를 하나 더 만들면 여기에 한 줄만 더한다.
# 화면의 '창구 고르기' · 점검표 · 하루 루틴 · 설정 점검(python doctor.py)이 모두 이 표를 읽는다.
@dataclass(frozen=True)
class Spec:
    label: str                         # 보여 주는 이름 (사람이 읽는 줄에만 쓴다. .env · 장부 · 파일 이름에는 paper · kiwoom …)
    kind: str                          # 가상 = 내 컴퓨터 안 · 모의 = 증권사 모의투자 서버 · 실전 = 실제 계좌의 서버
    open: Callable                     # 창구를 여는 함수: open(as_of) → 다섯 가지(cash · positions · price · send · status)를 가진 것
    needs: tuple[str, ...] = ()        # .env 에 있어야 하는 줄의 이름 (값은 보지 않고 있는지만 본다)
    read_only: bool = False            # 조회만 하는 창구 (주문 코드가 없다)
    local: bool = False                # 내 컴퓨터 안에서만 움직이는 창구 = 지난 날짜로 연습해도 되는 창구
    note: str = ""                     # 설정 점검에 보여 줄 한마디
    menu: bool = True                  # 화면의 '창구 고르기'에 처음부터 나오는가 (연습용 · 시험용 · 조회만 하는 창구는 BROKERS 에 적을 때만)


def _paper(as_of):
    return PaperBroker(price_fn=open_on(as_of) if as_of else None)


def _paper2(as_of):
    b = PaperBroker(settings.OUT / "paper2_account.json", price_fn=open_on(as_of) if as_of else None)
    b.name = "paper2"
    return b


def _fakelive(as_of):
    return FakeLiveBroker(price_fn=open_on(as_of) if as_of else None)


SPECS: dict[str, Spec] = {
    "paper":       Spec("연습 계좌", "가상", _paper, local=True, note="키 필요 없음"),
    "paper2":      Spec("연습 계좌 2", "가상", _paper2, local=True, note="키 필요 없음", menu=False),
    "kiwoom":      Spec("키움증권", "모의", lambda as_of: KiwoomBroker(), ("KIWOOM_APP_KEY", "KIWOOM_APP_SECRET")),
    "kis":         Spec("한국투자증권", "모의", lambda as_of: KisBroker(), ("KIS_APP_KEY", "KIS_APP_SECRET", "KIS_ACCOUNT")),
    "kiwoom_live": Spec("키움증권", "실전", lambda as_of: KiwoomBroker(live=True), ("KIWOOM_LIVE_APP_KEY", "KIWOOM_LIVE_APP_SECRET")),
    "kis_live":    Spec("한국투자증권", "실전", lambda as_of: KisBroker(live=True),
                        ("KIS_LIVE_APP_KEY", "KIS_LIVE_APP_SECRET", "KIS_LIVE_ACCOUNT")),
    "kb":          Spec("KB증권", "실전", lambda as_of: KbBroker(), ("KB_APP_KEY", "KB_APP_SECRET"), read_only=True, note="조회만", menu=False),
    "fakelive":    Spec("가짜 실전", "실전", _fakelive, local=True, note="시험용 · 실제 돈은 움직이지 않음", menu=False),
}
NAMES = tuple(SPECS)                                               # 만든 창구
READ_ONLY = tuple(n for n, s in SPECS.items() if s.read_only)      # 조회만 하는 창구 (주문 코드가 없다)
LOCAL = tuple(n for n, s in SPECS.items() if s.local)              # 내 컴퓨터 안에서만 움직이는 창구
LIVE = tuple(n for n, s in SPECS.items() if s.kind == "실전" and not s.read_only and not s.local)   # 실제 돈으로 주문이 나가는 창구
MENU = tuple(n for n, s in SPECS.items() if s.menu)                # 화면의 '창구 고르기'에 처음부터 나오는 창구: 가상 하나 · 모의 둘 · 실전 둘
LABEL = {n: s.label for n, s in SPECS.items()}


def label(name: str, mock: bool | None = None) -> str:
    """보여 주는 이름. 증권사에는 (모의) · (실전) · (조회만)을 붙인다. 연습 계좌에는 붙이지 않는다.
    종류는 창구 표에 적힌 대로다 (mock 은 예전 코드와 맞추려고 받기만 한다)."""
    spec = SPECS.get(name)
    if spec is None:
        return name
    if name == "fakelive":
        return f"{spec.label} (시험용)"
    if spec.kind == "가상":
        return spec.label
    if spec.read_only:
        return f"{spec.label} (조회만)"
    return f"{spec.label} ({spec.kind})"


def missing(name: str) -> list[str]:
    """그 창구를 열 때 .env 에 있어야 하는데 비어 있는 줄의 이름. 값은 돌려주지 않는다."""
    return [n for n in SPECS[name].needs if not (os.getenv(n) or "").strip()]


def get_broker(name: str | None = None, as_of: str | None = None):
    """as_of(YYYY-MM-DD)를 주면 연습 계좌가 그 날 아침 시가를 '지금 가격'으로 쓴다 (지난 날짜로 연습할 때)."""
    name = (name or settings.ORDER_BROKER).lower()
    spec = SPECS.get(name)
    if spec is None:
        raise SystemExit(f"ORDER_BROKER 값이 잘못됨: {name!r} ({' | '.join(NAMES)})")
    return spec.open(as_of)


def main(argv: list[str]) -> int:
    """python broker.py [창구이름]: 그 창구의 현금 · 보유를 조회만 한다 (주문 없음). 잘 끝나면 0, 아니면 1."""
    import rule as R
    names = R.load_watchlist()
    which = argv[0].lower() if argv else settings.ORDER_BROKER
    try:
        b = get_broker(which)
    except BrokerError as e:                                       # 키가 없거나 모양이 다를 때: 이유와 할 일만
        print(f"═══ 창구: {label(which)} · 열지 못함\n  {e}")
        return 1
    print(f"═══ 창구: {label(b.name, b.is_mock)} · 조회만 합니다 (주문 없음)")
    try:                                                           # 조회가 끝내 실패하면: 무엇이 실패했는지 한 줄만
        print(f"  주문 가능 현금  {b.cash():>14,.0f}원")
        pos = b.positions()
        stock = 0.0
        for code, qty in pos.items():
            px = b.price(code); stock += qty * px
            print(f"  {names.get(code, code)}({code})  {qty:>5}주 × {px:>10,.0f} = {qty * px:>13,.0f}원")
        if not pos:
            print("  보유 종목 없음")
        print(f"  합계            {b.cash() + stock:>14,.0f}원")
    except BrokerError as e:
        print(f"  조회 실패: {e}")
        return 1
    except Exception as e:                                         # 연결이 끊김 등: 파이썬 오류 대신 이유 한 줄 (키 값은 넣지 않는다)
        print(f"  조회 실패: {type(e).__name__}")
        return 1
    return 0


if __name__ == "__main__":
    import sys

    import broker                                  # 이 파일을 broker 라는 이름으로 다시 불러 그쪽의 main 을 쓴다.
    raise SystemExit(broker.main(sys.argv[1:]))    # 다른 파일에 둔 창구가 내는 BrokerError 와 같은 클래스여야 위에서 잡힌다
