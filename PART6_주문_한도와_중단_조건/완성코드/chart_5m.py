"""
5분봉 캔들 차트 이미지 (ka10080) — 다크 배경, 상승=빨강 / 하락=파랑, 아래 거래량 막대
사용: python chart_5m.py [종목코드] [YYYYMMDD]
"""
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.ticker import FuncFormatter
import pandas as pd

import kiwoom_client as kc
import loop2

SYMBOL = sys.argv[1] if len(sys.argv) > 1 else "005930"
DATE = sys.argv[2] if len(sys.argv) > 2 else "20261016"
NAME = {"005930": "삼성전자", "000660": "SK하이닉스", "005380": "현대차"}.get(SYMBOL, SYMBOL)

BG, PANEL, GRID, INK, MUTED = "#0b1224", "#0f172a", "#1f2a44", "#e5e7eb", "#94a3b8"
UP, DOWN, VOL = "#f05252", "#3b82f6", "#7c8cf0"      # 국내 관례: 상승 빨강, 하락 파랑

plt.rcParams["font.family"] = "Apple SD Gothic Neo"
plt.rcParams["axes.unicode_minus"] = False


def render(df: pd.DataFrame, out: str) -> str:
    df = df.copy()
    df["t"] = mdates.date2num(df["time"])
    width = 5 / (24 * 60) * 0.7                         # 봉 폭 = 5분의 70%

    fig, (ax, axv) = plt.subplots(2, 1, figsize=(15.5, 8.6), dpi=100, sharex=True,
                                  gridspec_kw={"height_ratios": [3.2, 1], "hspace": 0.08})
    fig.patch.set_facecolor(BG)
    for a in (ax, axv):
        a.set_facecolor(PANEL)
        a.grid(True, color=GRID, linewidth=0.6, alpha=0.6)
        a.set_axisbelow(True)
        for s in a.spines.values():
            s.set_color(GRID)
        a.tick_params(colors=MUTED, labelsize=10)

    # 캔들
    for _, r in df.iterrows():
        up = r["close"] >= r["open"]
        c = UP if up else DOWN
        ax.vlines(r["t"], r["low"], r["high"], color=c, linewidth=1.0)           # 심지
        body_lo, body_h = min(r["open"], r["close"]), abs(r["close"] - r["open"])
        ax.bar(r["t"], body_h if body_h else r["high"] * 0.0004, width, bottom=body_lo,
               color=c, edgecolor=c, linewidth=0.6, align="center")              # 몸통(보합은 가는 선)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.set_ylabel("가격(원)", color=MUTED, fontsize=10)
    ax.set_title(f"{NAME} 5분봉 {DATE[:4]}-{DATE[4:6]}-{DATE[6:]} (ka10080) · 한 봉 = 5분의 시가·고가·저가·종가",
                 color=INK, fontsize=13, pad=12)
    ax.margins(x=0.01)

    # 거래량
    axv.bar(df["t"], df["volume"], width, color=VOL, alpha=0.9)
    axv.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v/1e6:.1f}M" if v else "0"))
    axv.set_ylabel("거래량", color=MUTED, fontsize=10)

    # 시간축
    axv.xaxis.set_major_locator(mdates.MinuteLocator(byminute=[0, 15, 30, 45], interval=1))
    axv.xaxis.set_major_locator(mdates.HourLocator(byhour=range(9, 21), interval=1))
    axv.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
    # 정규장 종료선
    close_t = mdates.date2num(pd.Timestamp(f"{DATE[:4]}-{DATE[4:6]}-{DATE[6:]} 15:30"))
    if df["t"].max() > close_t:
        for a in (ax, axv):
            a.axvline(close_t, color=MUTED, linewidth=0.8, linestyle="--", alpha=0.6)
        ax.text(close_t, ax.get_ylim()[1], " 15:30 정규장 종료 →", color=MUTED, fontsize=9, va="top", ha="left")

    o, h, l, c = df["open"].iloc[0], df["high"].max(), df["low"].min(), df["close"].iloc[-1]
    fig.text(0.5, 0.015, f"시가 {o:,}  고가 {h:,}  저가 {l:,}  최종가 {c:,}  거래량 {df['volume'].sum():,}   (모의투자 데이터)",
             ha="center", color=MUTED, fontsize=10)
    fig.savefig(out, facecolor=BG, bbox_inches="tight", pad_inches=0.3)
    return out


if __name__ == "__main__":
    loop2.SYMBOL, loop2.DATE = SYMBOL, DATE
    loop2.BODY.update(stk_cd=SYMBOL, base_dt=DATE)
    _, full, pages, codes = loop2.fetch_minutes(kc.KiwoomClient())
    if full.empty:
        sys.exit(f"분봉 없음 (return_code={codes})")
    out = render(full, f"data/kiwoom_{SYMBOL}_{DATE}_5m.png")
    print(f"저장: {out}  ({len(full)}봉, {full['time'].iloc[0]:%H:%M}~{full['time'].iloc[-1]:%H:%M})")
