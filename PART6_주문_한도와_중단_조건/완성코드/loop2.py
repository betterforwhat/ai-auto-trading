"""
loop2: "10월 16일 하루 어떻게 움직였어? 5분 단위로 그려줘"

① 창구   ka10080 주식분봉차트조회요청 · POST https://mockapi.kiwoom.com/api/dostk/chart (모의)
② 입력   stk_cd=005930 · tic_scope=5 · base_dt=20261016 · upd_stkpc_tp=1 / cont-yn=Y면 next-key 이어받기(1초 간격)
③ 출력   stk_min_pole_chart_qry[cntr_tm open_pric high_pric low_pric cur_prc trde_qty] → 10/16 행만 time·open·high·low·close·volume
④ 보여주기 09:00~15:30 5분봉 종가 선 + 거래량 막대, OHLC·전일대비 요약 한 줄
⑤ 검산   return_code=0 · 부호 제거 · 행 수 78±1 · 날짜 전부 20261016 · 첫 open=일봉 시가 · 마지막 close=일봉 종가
"""
import sys
import time
import datetime as dt

import pandas as pd

import kiwoom_client as kc

# ── ① 창구 / ② 입력 ─────────────────────────────────────
API_ID, URL = "ka10080", kc.DAILY_URL          # /api/dostk/chart
SYMBOL, DATE, TIC = "005930", "20261016", "5"
BODY = {"stk_cd": SYMBOL, "tic_scope": TIC, "base_dt": DATE, "upd_stkpc_tp": "1"}
LIST_KEY = "stk_min_pole_chart_qry"
MAX_PAGES = 5


def fetch_minutes(cli: kc.KiwoomClient) -> tuple[pd.DataFrame, int, list[str]]:
    rows, cont_yn, next_key, pages, codes = [], None, None, 0, []
    while True:
        if pages:
            time.sleep(max(0.0, kc.PAGE_DELAY_SEC - (time.monotonic() - cli.last_call_at)))
        data, hdr = cli._call(API_ID, URL, BODY, cont_yn, next_key)
        codes.append(str(data.get("return_code")))
        recs = data.get(LIST_KEY, []) or []
        rows += recs
        pages += 1
        cont_yn, next_key = hdr.get("cont-yn"), hdr.get("next-key")
        oldest = min((r["cntr_tm"] for r in recs), default="")
        # 10/16 09:00 이전 데이터까지 받았거나, 더 없거나, 페이지 한도면 중단
        if oldest and oldest < DATE + "090000" or cont_yn != "Y" or not next_key or pages >= MAX_PAGES:
            break
    # ── ③ 출력 정리 ──
    df = pd.DataFrame([{
        "time": dt.datetime.strptime(r["cntr_tm"], "%Y%m%d%H%M%S"),
        "open": kc._num(r["open_pric"]), "high": kc._num(r["high_pric"]),
        "low": kc._num(r["low_pric"]), "close": kc._num(r["cur_prc"]),
        "volume": kc._num(r["trde_qty"]),
    } for r in rows if r["cntr_tm"].startswith(DATE)])
    df = df.drop_duplicates("time").sort_values("time").reset_index(drop=True)
    # 정규장 09:00~15:30 만 (모의 서버는 NXT 애프터마켓 15:40~20:00 분봉도 함께 보냄)
    in_session = (df["time"].dt.time >= dt.time(9, 0)) & (df["time"].dt.time <= dt.time(15, 30))
    dropped = int((~in_session).sum())
    if dropped:
        print(f"[출력] 장외(15:30 이후) 분봉 {dropped}개 제외")
    return df[in_session].reset_index(drop=True), df, pages, codes


# ── ④ 보여주기 (터미널 그래프) ─────────────────────────────
def draw(df: pd.DataFrame, height: int = 14, vol_h: int = 4) -> None:
    closes, vols = df["close"].tolist(), df["volume"].tolist()
    lo, hi = min(df["low"]), max(df["high"])
    n = len(closes)
    canvas = [[" "] * n for _ in range(height)]
    def row(p): return height - 1 - round((p - lo) / (hi - lo) * (height - 1)) if hi > lo else 0
    for i, c in enumerate(closes):
        canvas[row(c)][i] = "●" if i in (0, n - 1) else "•"
        # 고가~저가 심지
        for r in range(row(df["high"][i]), row(df["low"][i]) + 1):
            if canvas[r][i] == " ":
                canvas[r][i] = "│"
    step = (hi - lo) / (height - 1) if hi > lo else 1
    print(f"  ▲ 가격(원)   {SYMBOL} {DATE[:4]}-{DATE[4:6]}-{DATE[6:]}  5분봉 {n}개  (│=고저 범위, •=종가)")
    for r, line in enumerate(canvas):
        label = hi - r * step
        print(f"{label:>9,.0f} ┤{''.join(line)}")
    print(f"{'':>9} └{'─' * n}")
    # 시간 눈금
    ticks = {t.strftime("%H:%M") for t in df["time"] if t.minute == 0}
    axis = [" "] * n
    for i, t in enumerate(df["time"]):
        if t.minute == 0 and i + 5 <= n:
            s = t.strftime("%H:%M")
            axis[i:i + 5] = list(s)
    print(f"{'':>10} {''.join(axis)}")
    # 거래량 막대
    vmax = max(vols) or 1
    print(f"  ▲ 거래량     최대 {vmax:,}")
    for r in range(vol_h, 0, -1):
        print(f"{'':>9} ┤{''.join('█' if v / vmax * vol_h >= r - 0.5 else ' ' for v in vols)}")
    print(f"{'':>9} └{'─' * n}")


def main():
    cli = kc.KiwoomClient()
    print(f"[창구] {API_ID} POST {kc.BASE_URL}{URL}")
    print(f"[입력] {BODY}")
    df, full, pages, codes = fetch_minutes(cli)
    if df.empty:
        sys.exit(f"[검산 실패] {DATE} 분봉 없음 (return_code={codes})")

    o, h, l, c = df["open"].iloc[0], df["high"].max(), df["low"].min(), df["close"].iloc[-1]
    daily = cli.get_daily(SYMBOL, base_dt=DATE, max_pages=1)
    d = daily[daily["date"] == f"{DATE[:4]}-{DATE[4:6]}-{DATE[6:]}"]
    prev = daily[daily["date"] < f"{DATE[:4]}-{DATE[4:6]}-{DATE[6:]}"].iloc[-1]["close"]
    d_open, d_close = int(d["open"].iloc[0]), int(d["close"].iloc[0])

    print()
    draw(df)
    print()
    last_all = int(full["close"].iloc[-1])
    print(f"■ 요약  정규장 09:00~15:30  시가 {o:,}  고가 {h:,}  저가 {l:,}  종가 {c:,}  전일대비 {c - prev:+,} ({(c - prev) / prev * 100:+.2f}%)  거래량 {df['volume'].sum():,}")
    print(f"        장외 포함 최종가 {last_all:,} ({full['time'].iloc[-1]:%H:%M}, 일봉 종가와 동일 기준)")

    # ── ⑤ 검산 ──
    print()
    print("■ 검산")
    checks = [
        ("return_code=0 (전 페이지)", all(x == "0" for x in codes), f"{pages}페이지 codes={codes}"),
        ("부호 제거·정수 변환", all(str(df[k].dtype).startswith("int") for k in ["open", "high", "low", "close", "volume"])
                              and bool((df[["open", "high", "low", "close"]] > 0).all().all()), "int형·양수"),
        ("행 수 78±1", 77 <= len(df) <= 79, f"{len(df)}행"),
        ("날짜 전부 20261016", bool((df["time"].dt.strftime("%Y%m%d") == DATE).all()), ""),
        ("첫 봉 open = 일봉 시가", o == d_open, f"{o:,} vs {d_open:,}"),
        ("하루 마지막 봉(장외 포함) close = 일봉 종가", last_all == d_close, f"{last_all:,} vs {d_close:,} (정규장 종가 {c:,})"),
    ]
    ok_all = True
    for name, ok, detail in checks:
        ok_all &= ok
        print(f"  {name:<30} ... {'OK' if ok else 'FAIL'}  {detail}")
    df.to_csv(f"data/kiwoom_{SYMBOL}_{DATE}_5m.csv", index=False)
    sys.exit(0 if ok_all else 1)


if __name__ == "__main__":
    main()
