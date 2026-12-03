"""
loop3: "요즘 누가 팔고 있어? 외국인·기관·개인으로"

① 창구   ka10059 종목별투자자기관별요청 · POST /api/dostk/stkinfo (모의)
② 입력   stk_cd=005930 · dt=20261016 · amt_qty_tp=2(수량) · trde_tp=0(순매수) · unit_tp=1(단주) · cont-yn=Y면 next-key로 100거래일
③ 출력   stk_invsr_orgn[dt cur_prc ind_invsr frgnr_invsr orgn etc_corp natfor] → 날짜·종가·개인·외국인·기관 (부호 유지)
④ 보여주기 외국인·기관·개인 누적/최근 20일 요약 + 누적 순매수 선(좌) · 종가 선(우) 차트 charts/investors.png
⑤ 검산   마지막 날 개인+외국인+기관+기타법인+내외국인 = 0 · 마지막 날 외국인 값이 응답 원본과 같은가
"""
import sys
import time
import datetime as dt

import pandas as pd

import kiwoom_client as kc

SYMBOL, NAME, BASE_DT, DAYS = "005930", "삼성전자", "20261016", 100
URL, API_ID = "/api/dostk/stkinfo", "ka10059"
BODY = {"dt": BASE_DT, "stk_cd": SYMBOL, "amt_qty_tp": "2", "trde_tp": "0", "unit_tp": "1"}
ACTORS = {"frgnr_invsr": "외국인", "orgn": "기관", "ind_invsr": "개인"}
OTHERS = {"etc_corp": "기타법인", "natfor": "내외국인"}
MAX_PAGES = 10
OUT_PNG = "charts/investors.png"


def snum(v) -> int:
    """'+907616' / '-28228082' / '--28228082' → 부호 유지 정수 ('-'가 하나라도 있으면 음수)"""
    s = str(v).strip().replace(",", "")
    sign = -1 if "-" in s else 1
    digits = s.lstrip("+-")
    return sign * int(float(digits)) if digits else 0


def fetch(cli):
    raw, cont_yn, next_key, pages = [], None, None, 0
    while True:
        if pages:
            time.sleep(max(0.0, kc.PAGE_DELAY_SEC - (time.monotonic() - cli.last_call_at)))
        data, hdr = cli._call(API_ID, URL, BODY, cont_yn, next_key)
        raw += data.get("stk_invsr_orgn", []) or []
        pages += 1
        cont_yn, next_key = hdr.get("cont-yn"), hdr.get("next-key")
        if len(raw) >= DAYS or cont_yn != "Y" or not next_key or pages >= MAX_PAGES:
            break
    raw = {r["dt"]: r for r in raw}                       # 중복 제거 (원본 보관)
    df = pd.DataFrame([{
        "date": dt.datetime.strptime(d, "%Y%m%d").date(),
        "close": kc._num(r["cur_prc"]),
        **{k: snum(r[k]) for k in list(ACTORS) + list(OTHERS)},
    } for d, r in raw.items()])
    df = df.sort_values("date", ascending=False).head(DAYS).sort_values("date").reset_index(drop=True)
    return df, raw


def chart(df):
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.dates as mdates
    from matplotlib.ticker import FuncFormatter
    plt.rcParams["font.family"] = "Apple SD Gothic Neo"; plt.rcParams["axes.unicode_minus"] = False
    BG, PANEL, GRID, INK, MUTED = "#0b1224", "#0f172a", "#1f2a44", "#e5e7eb", "#94a3b8"
    COLORS = {"외국인": "#5b6cf0", "기관": "#2dd4bf", "개인": "#f05252"}
    fig, ax = plt.subplots(figsize=(14, 6.5), dpi=100)
    fig.patch.set_facecolor(BG); ax.set_facecolor(PANEL)
    ax.grid(True, color=GRID, linewidth=0.6, alpha=0.6); ax.set_axisbelow(True)
    for k, n in ACTORS.items():
        ax.plot(df["date"], df[k].cumsum() / 1e4, color=COLORS[n], linewidth=1.8, label=f"{n} 누적 순매수")
    ax.axhline(0, color=MUTED, linewidth=0.8)
    ax.set_ylabel("만주", color=MUTED); ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax2 = ax.twinx()
    ax2.plot(df["date"], df["close"], color="#e0b23c", linewidth=1.2, alpha=0.9, label="종가")
    ax2.set_ylabel("종가(원)", color=MUTED); ax2.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}"))
    for a in (ax, ax2):
        a.tick_params(colors=MUTED, labelsize=9)
        for s in a.spines.values(): s.set_color(GRID)
    ax.xaxis.set_major_locator(mdates.MonthLocator()); ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    ax.set_title(f"{NAME} 투자자별 누적 순매수 · 최근 {len(df)}거래일 ({API_ID}, 수량)", color=INK, fontsize=12, pad=10)
    h1, l1 = ax.get_legend_handles_labels(); h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, facecolor=PANEL, edgecolor=GRID, labelcolor=INK, loc="upper left", fontsize=9)
    fig.savefig(OUT_PNG, facecolor=BG, bbox_inches="tight", pad_inches=0.3)


def main():
    cli = kc.KiwoomClient()
    df, raw = fetch(cli)
    if df.empty:
        sys.exit("[검산 실패] 데이터 없음")
    s, e = df["date"].iloc[0], df["date"].iloc[-1]
    print(f"═══ 실습 3 · {API_ID} 투자자별(수량·순매수) · {len(df)}거래일 {s} ~ {e}")
    for k, n in ACTORS.items():
        print(f"  {n:<4} 누적 {int(df[k].sum()):>14,} 주 · 최근 20일 {int(df[k].tail(5*4).sum()):>13,} 주")

    last = df.iloc[-1]
    total = int(sum(last[k] for k in list(ACTORS) + list(OTHERS)))
    ok1 = total == 0
    print(f"검산1 {e} 개인+외국인+기관+기타법인+내외국인 = {total:,} → {'OK' if ok1 else 'FAIL'}")

    raw_last = raw[e.strftime("%Y%m%d")]["frgnr_invsr"]
    ok2 = snum(raw_last) == int(last["frgnr_invsr"])
    print(f"검산2 {e:%m-%d} 외국인 {int(last['frgnr_invsr']):,} 이 원본({raw_last!r})과 같은가 → {'OK' if ok2 else 'FAIL'}")

    chart(df)
    print(f"차트 저장 {OUT_PNG}")
    df.to_csv(f"data/kiwoom_{SYMBOL}_investors_{len(df)}d.csv", index=False)
    sys.exit(0 if ok1 and ok2 else 1)


if __name__ == "__main__":
    main()
