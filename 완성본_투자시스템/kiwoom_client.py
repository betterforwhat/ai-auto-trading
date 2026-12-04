"""
키움 REST API 클라이언트: 일봉 받기 + 창구(broker.py)가 쓰는 공통 호출

서버는 둘 가운데 하나다. 기본은 모의투자.
  모의투자  https://mockapi.kiwoom.com   .env 의 KIWOOM_APP_KEY · KIWOOM_APP_SECRET            KiwoomClient()
  실전      https://api.kiwoom.com       .env 의 KIWOOM_LIVE_APP_KEY · KIWOOM_LIVE_APP_SECRET  KiwoomClient(live=True)
두 서버의 api-id · 주소 뒷부분 · 본문은 같다. 다른 것은 서버 주소와 읽는 키 이름뿐이다.
모의투자 키로는 실전 서버를 부를 수 없고, 실전 키로는 모의투자 서버를 부를 수 없다 (서버가 거절한다).

명세:
  - 접근토큰 발급   au10001  POST /oauth2/token        body: grant_type, appkey, secretkey  -> token, expires_dt
  - 주식일봉차트조회 ka10081  POST /api/dostk/chart     header: api-id, authorization, cont-yn, next-key
                                                        body: stk_cd, base_dt, upd_stkpc_tp
                                                        resp: stk_dt_pole_chart_qry[ dt, open_pric, high_pric, low_pric, cur_prc, trde_qty ]
                                                        resp header: cont-yn, next-key
출력: symbol, date, open, high, low, close, volume  (DataFrame)
"""
from __future__ import annotations

import os
import time
import datetime as _dt

import pandas as pd
import requests
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")     # 이 폴더의 .env 만 읽는다 (위쪽 폴더의 .env 는 읽지 않는다)

MOCK_URL = "https://mockapi.kiwoom.com"           # 모의투자 서버
LIVE_URL = "https://api.kiwoom.com"               # 실전 서버. 실제 돈이 움직인다
BASE_URL = MOCK_URL                               # 예전 이름 (= 모의투자 주소). 새 코드는 client.base_url 을 읽는다
KEYS = {False: ("KIWOOM_APP_KEY", "KIWOOM_APP_SECRET"),            # 모의투자 키를 적는 줄
        True: ("KIWOOM_LIVE_APP_KEY", "KIWOOM_LIVE_APP_SECRET")}   # 실전 키를 적는 줄
TOKEN_URL = "/oauth2/token"                       # au10001
DAILY_URL = "/api/dostk/chart"                    # ka10081
DAILY_API_ID = "ka10081"
LIST_KEY = "stk_dt_pole_chart_qry"
COLUMNS = ["symbol", "date", "open", "high", "low", "close", "volume"]

PAGE_DELAY_SEC = 1.0      # 연속조회 호출 사이 대기
RETRY_429_MAX = 5         # 429 재시도 횟수
TIMEOUT = 10


class KiwoomError(RuntimeError):
    pass


def _num(v) -> int:
    """'+217000' / '-84700' 처럼 등락 부호가 붙은 가격 문자열 -> 부호 떼고 정수."""
    s = str(v).strip().replace(",", "")
    if s.startswith(("+", "-")):
        s = s[1:]
    return int(s) if s else 0


class KiwoomClient:
    def __init__(self, session: requests.Session | None = None, live: bool = False):
        self.live = bool(live)
        self.base_url = LIVE_URL if self.live else MOCK_URL
        key_name, secret_name = KEYS[self.live]
        key, secret = os.getenv(key_name), os.getenv(secret_name)
        if not key or not secret:
            raise KiwoomError(f"{key_name} / {secret_name} 가 .env 에 없습니다.")
        self._key, self._secret = key, secret
        self._session = session or requests.Session()
        self._token: str | None = None
        self.token_expires: str | None = None
        self.last_call_at: float = 0.0

    # ── au10001 ───────────────────────────────────────────
    def get_token(self, force: bool = False) -> str:
        if self._token and not force:
            return self._token
        r = self._post_with_retry(
            self.base_url + TOKEN_URL,
            headers={"Content-Type": "application/json;charset=UTF-8"},
            json={"grant_type": "client_credentials", "appkey": self._key, "secretkey": self._secret},
        )
        data = r.json()
        if r.status_code != 200 or not data.get("token"):
            raise KiwoomError(f"토큰 발급 실패 HTTP {r.status_code} return_code={data.get('return_code')} {data.get('return_msg')}")
        self._token = data["token"]
        self.token_expires = data.get("expires_dt")
        return self._token

    # ── 공통 POST (429 재시도) ─────────────────────────────
    def _post_with_retry(self, url: str, **kw) -> requests.Response:
        for attempt in range(RETRY_429_MAX + 1):
            r = self._session.post(url, timeout=TIMEOUT, **kw)
            self.last_call_at = time.monotonic()
            if r.status_code != 429:
                return r
            wait = float(r.headers.get("Retry-After") or PAGE_DELAY_SEC * (attempt + 1))
            time.sleep(wait)
        raise KiwoomError(f"429 Too Many Requests: {RETRY_429_MAX}회 재시도 후 실패 ({url})")

    def _call(self, api_id: str, path: str, body: dict, cont_yn: str | None = None, next_key: str | None = None):
        headers = {
            "Content-Type": "application/json;charset=UTF-8",
            "api-id": api_id,
            "authorization": f"Bearer {self.get_token()}",
        }
        if cont_yn:
            headers["cont-yn"] = cont_yn
        if next_key:
            headers["next-key"] = next_key
        r = self._post_with_retry(self.base_url + path, headers=headers, json=body)
        if r.status_code == 401:                      # 토큰 만료 -> 1회 재발급
            headers["authorization"] = f"Bearer {self.get_token(force=True)}"
            r = self._post_with_retry(self.base_url + path, headers=headers, json=body)
        data = r.json()
        if r.status_code != 200 or str(data.get("return_code")) != "0":
            raise KiwoomError(f"{api_id} 실패 HTTP {r.status_code} return_code={data.get('return_code')} {data.get('return_msg')}")
        return data, r.headers

    # ── ka10081 ───────────────────────────────────────────
    def get_daily(
        self,
        symbol: str,
        base_dt: str | None = None,
        upd_stkpc_tp: str = "1",
        max_pages: int = 1,
        start: str | None = None,
    ) -> pd.DataFrame:
        """
        일봉 조회. base_dt(YYYYMMDD, 기본 오늘)부터 과거 방향으로 받는다.
        max_pages: 연속조회 최대 페이지(0 = cont-yn 이 Y인 동안 계속)
        start:     YYYYMMDD. 이 날짜까지 받으면 중단
        반환: symbol, date(YYYY-MM-DD), open, high, low, close, volume  / date 오름차순
        """
        base_dt = base_dt or _dt.date.today().strftime("%Y%m%d")
        body = {"stk_cd": symbol, "base_dt": base_dt, "upd_stkpc_tp": upd_stkpc_tp}

        rows: list[dict] = []
        cont_yn = next_key = None
        page = 0
        while True:
            if page > 0:
                elapsed = time.monotonic() - self.last_call_at
                if elapsed < PAGE_DELAY_SEC:
                    time.sleep(PAGE_DELAY_SEC - elapsed)
            data, hdr = self._call(DAILY_API_ID, DAILY_URL, body, cont_yn, next_key)
            for rec in data.get(LIST_KEY, []) or []:
                rows.append({
                    "symbol": symbol,
                    "date": _dt.datetime.strptime(rec["dt"], "%Y%m%d").date().isoformat(),
                    "open": _num(rec["open_pric"]),
                    "high": _num(rec["high_pric"]),
                    "low": _num(rec["low_pric"]),
                    "close": _num(rec["cur_prc"]),
                    "volume": _num(rec["trde_qty"]),
                })
            page += 1
            cont_yn = hdr.get("cont-yn") or hdr.get("Cont-Yn")
            next_key = hdr.get("next-key") or hdr.get("Next-Key")
            if cont_yn != "Y" or not next_key:
                break
            if max_pages and page >= max_pages:
                break
            if start and rows and rows[-1]["date"].replace("-", "") <= start:
                break

        df = pd.DataFrame(rows, columns=COLUMNS)
        if start:
            df = df[df["date"].str.replace("-", "") >= start]
        df = df.drop_duplicates("date").sort_values("date").reset_index(drop=True)
        return df


def data_client(session: requests.Session | None = None) -> KiwoomClient:
    """일봉을 받을 때 쓰는 클라이언트. 모의투자 키가 있으면 모의투자 서버에서 받는다.
    모의투자 키가 없고 실전 키만 있으면 실전 서버에서 받는다 (일봉 조회만 한다. 주문 · 계좌와는 상관없다)."""
    has = lambda live: all(os.getenv(n) for n in KEYS[live])
    return KiwoomClient(session, live=not has(False) and has(True))


if __name__ == "__main__":
    import sys
    sym = sys.argv[1] if len(sys.argv) > 1 else "005930"
    df = data_client().get_daily(sym, max_pages=1)
    print(df.tail(10).to_string(index=False))
    print(f"... {len(df)} rows")
