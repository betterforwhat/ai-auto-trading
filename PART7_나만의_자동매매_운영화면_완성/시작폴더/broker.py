"""
broker: 주문 창구. 어느 창구든 같은 다섯 가지만 한다.

  cash()               주문에 쓸 수 있는 현금
  positions()          {종목코드: 보유 수량}
  price(code)          지금 가격
  send(side, code, qty)  시장가 주문 → 주문번호 (접수)
  status(order_no, code) 그 주문이 어떻게 됐나 → {status, fill_qty, fill_price, fee, tax}  (체결)

창구는 셋
  PaperBroker   내 컴퓨터 안의 연습 계좌. 키·돈 없이 연습. 주문하면 바로 체결된 것으로 적는다.
  KiwoomBroker  키움 모의투자 서버(mockapi.kiwoom.com). kt10000 매수 / kt10001 매도 / ka10076 체결 / kt00018 잔고 / kt00001 예수금
  KisBroker     한국투자증권 모의투자 서버(openapivts.koreainvestment.com:29443).
                VTTC0012U 매수 / VTTC0011U 매도 / VTTC0081R 체결 / VTTC8434R 잔고 / FHKST01010100 현재가

.env 의 ORDER_BROKER=paper|kiwoom|kis 한 줄로 고른다. 실전 서버로 가는 길은 이 파일에 없다.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Callable

import cost
import settings


class BrokerError(RuntimeError):
    pass


class BrokerTimeout(BrokerError):
    """주문을 보냈는데 답을 못 받았다. 접수됐는지 모른다 → 다시 보내지 말고 상태부터 조회."""


# ── 연습 계좌 ─────────────────────────────────────────────
class PaperBroker:
    name, is_mock = "paper", True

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


# ── 키움 모의투자 ───────────────────────────────────────────
class KiwoomBroker:
    name = "kiwoom"
    ORDER_URL, ACNT_URL, INFO_URL = "/api/dostk/ordr", "/api/dostk/acnt", "/api/dostk/stkinfo"

    def __init__(self):
        import kiwoom_client as kc
        self.kc, self.cli = kc, kc.KiwoomClient()
        self.is_mock = "mockapi" in kc.BASE_URL          # 모의 서버가 아니면 guard 가 주문을 막는다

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


# ── 한국투자증권 모의투자 ─────────────────────────────────────
class KisBroker:
    """한국투자증권 KIS Developers 의 모의투자 서버. 키는 .env 에서만 읽고 어디에도 출력하지 않는다.

    .env 에 필요한 줄 (PART 2 와 같은 이름 + 계좌번호 한 줄)
      KIS_APP_KEY=…   KIS_APP_SECRET=…   KIS_ENV=demo
      KIS_ACCOUNT=12345678-01        모의계좌번호 앞 8자리와 뒤 2자리
    """
    name = "kis"
    BASE_URL = "https://openapivts.koreainvestment.com:29443"     # 모의투자 서버만. 실전 주소는 넣지 않는다
    TR = {"BUY": "VTTC0012U", "SELL": "VTTC0011U", "BALANCE": "VTTC8434R", "FILLS": "VTTC0081R", "PRICE": "FHKST01010100"}
    GAP_SEC = 0.6                                                    # 모의투자는 1초에 부를 수 있는 횟수가 적다

    def __init__(self):
        import os
        from dotenv import load_dotenv
        load_dotenv()
        self.key, self.secret = os.getenv("KIS_APP_KEY") or "", os.getenv("KIS_APP_SECRET") or ""
        if not self.key or not self.secret or "여기에" in self.key + self.secret:
            raise BrokerError("KIS_APP_KEY 와 KIS_APP_SECRET 이 .env 에 없습니다. "
                              "PART 2 에서 받은 한국투자 모의투자 키를 .env 에 넣고 다시 실행합니다.")
        if (os.getenv("KIS_ENV") or "demo").lower() != "demo":
            raise BrokerError("KIS_ENV 가 demo 가 아닙니다. 이 창구는 모의투자 서버만 씁니다.")
        acct = (os.getenv("KIS_ACCOUNT") or "").replace("-", "").strip()
        if len(acct) != 10 or not acct.isdigit():
            raise BrokerError("KIS_ACCOUNT 가 .env 에 없거나 모양이 다릅니다. "
                              "모의계좌번호를 KIS_ACCOUNT=12345678-01 모양으로 .env 에 넣습니다.")
        self.cano, self.prdt = acct[:8], acct[8:]
        self.is_mock = "openapivts" in self.BASE_URL                 # 모의 서버가 아니면 guard 가 주문을 막는다
        self.token_file = settings.OUT / "kis_token.json"            # 토큰은 out 폴더에 저장해 두고 하루 동안 다시 쓴다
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

    def _balance(self) -> dict:
        return self._call("GET", "/uapi/domestic-stock/v1/trading/inquire-balance", self.TR["BALANCE"], {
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
        d = self._call("GET", "/uapi/domestic-stock/v1/quotations/inquire-price", self.TR["PRICE"],
                       {"FID_COND_MRKT_DIV_CODE": "J", "FID_INPUT_ISCD": code})
        return float(d["output"]["stck_prpr"])

    def send(self, side: str, code: str, qty: int) -> str:
        import requests
        body = {"CANO": self.cano, "ACNT_PRDT_CD": self.prdt, "PDNO": code,
                "ORD_DVSN": "01", "ORD_QTY": str(qty), "ORD_UNPR": "0"}           # ORD_DVSN 01 = 시장가
        try:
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
        d = self._call("GET", "/uapi/domestic-stock/v1/trading/inquire-daily-ccld", self.TR["FILLS"], {
            "CANO": self.cano, "ACNT_PRDT_CD": self.prdt, "INQR_STRT_DT": today, "INQR_END_DT": today,
            "SLL_BUY_DVSN_CD": "00", "INQR_DVSN": "00", "PDNO": code, "CCLD_DVSN": "00", "ORD_GNO_BRNO": "",
            "ODNO": order_no, "INQR_DVSN_3": "00", "INQR_DVSN_1": "", "CTX_AREA_FK100": "", "CTX_AREA_NK100": ""})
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


# ── 보여 주는 이름 (사람이 읽는 줄에만 쓴다. .env · 장부 · 파일 이름에는 지금처럼 paper · kiwoom …) ──
LABEL = {"paper": "연습 계좌", "kiwoom": "키움증권", "kis": "한국투자증권"}


def label(name: str, mock: bool | None = None) -> str:
    """보여 주는 이름. 증권사에는 (모의)를 붙이고, 모의 서버가 아니면 (실전). 연습 계좌에는 붙이지 않는다."""
    base = LABEL.get(name, name)
    if name in ("paper",):
        return base
    if name in LABEL:
        return f"{base} ({'실전' if mock is False else '모의'})"
    return base


def get_broker(name: str | None = None, as_of: str | None = None):
    """as_of(YYYY-MM-DD)를 주면 연습 계좌가 그 날 아침 시가를 '지금 가격'으로 쓴다 (지난 날짜로 연습할 때)."""
    name = (name or settings.ORDER_BROKER).lower()
    if name == "paper":
        return PaperBroker(price_fn=open_on(as_of) if as_of else None)
    if name == "kiwoom":
        return KiwoomBroker()
    if name == "kis":
        return KisBroker()
    raise SystemExit(f"ORDER_BROKER 값이 잘못됨: {name!r} (paper | kiwoom | kis)")


if __name__ == "__main__":
    import rule as R
    names = R.load_watchlist()
    try:
        b = get_broker()
    except BrokerError as e:                                       # 키가 없거나 모양이 다를 때: 이유와 할 일만
        print(f"═══ 창구: {label(settings.ORDER_BROKER)} · 열지 못함\n  {e}")
        raise SystemExit(1)
    print(f"═══ 창구: {label(b.name, b.is_mock)}")
    print(f"  주문 가능 현금  {b.cash():>14,.0f}원")
    pos = b.positions()
    stock = 0.0
    for code, qty in pos.items():
        px = b.price(code); stock += qty * px
        print(f"  {names.get(code, code)}({code})  {qty:>5}주 × {px:>10,.0f} = {qty * px:>13,.0f}원")
    if not pos:
        print("  보유 종목 없음")
    print(f"  합계            {b.cash() + stock:>14,.0f}원")
