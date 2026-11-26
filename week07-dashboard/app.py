"""
app: 나만의 운영 화면. 시세·신호·주문·기록을 한 화면에서 보고, 거래마다 판단을 되짚어 적는다.

  오늘        자산 세 숫자 · 보유 종목 · 종목별 오늘의 판단과 이유 · 시스템 상태(검문소, 마지막 실행, 키 만료일)
  기록        주문 장부(상태별) · 자산 곡선
  시크릿 노트  거래 한 건씩 복기: 정해 둔 조건 / 판단한 날의 숫자 / 체결 / 그 뒤 결과 / 규칙을 지켰나 / 내 메모
  과거 시험    백테스트 성적표 (규칙 vs 그냥 보유)

실행  streamlit run app.py      (화면은 읽기 전용. 주문은 여기서 내지 않는다. 메모만 장부에 저장한다)
"""
from __future__ import annotations

import datetime as dt
import os

import pandas as pd
import streamlit as st

import backtest
import guard
import rule as R
import settings
from broker import PaperBroker, get_broker
from ledger import Ledger

st.set_page_config(page_title="MY TRADING SYSTEM", layout="wide")
st.markdown("""<style>
.block-container {padding-top: 2.2rem; max-width: 1180px;}
[data-testid="stMetricValue"] {font-size: 2.0rem; font-weight: 800;}
[data-testid="stMetricLabel"] {color: #9AA1C2;}
h1 {font-size: 1.5rem !important; letter-spacing: .04em;} h3 {font-size: 1.05rem !important; color: #A9B4FF !important;}
.small {color:#9AA1C2; font-size:.85rem;} .ok {color:#8FE6B5; font-weight:700;} .fail {color:#F08C8C; font-weight:700;}
</style>""", unsafe_allow_html=True)

REAL, REH = "실제 장부 (out/ledger.sqlite)", "리허설 장부 (out/rehearsal/)"
STATUS_KO = {"PLANNED": "계획", "BLOCKED": "검문소에서 막힘", "DECLINED": "승인 거절", "SUBMITTED": "접수(체결 미확인)",
             "FILLED": "체결", "FAILED": "실패", "UNKNOWN": "응답 못 받음"}


@st.cache_data(ttl=60)
def load_prices():
    return R.load_prices()


with st.sidebar:
    st.markdown("### 어느 장부를 볼까요")
    have_reh = (settings.OUT / "rehearsal" / "ledger.sqlite").exists()
    which = st.radio("장부", [REAL, REH] if have_reh else [REAL], label_visibility="collapsed")
    st.markdown('<p class="small">리허설 장부는 python rehearsal.py 가 지난 날들을 하루씩 다시 살아 본 기록입니다. 화면을 미리 익힐 때 씁니다.</p>',
                unsafe_allow_html=True)
    st.markdown("### 규칙")
    st.markdown(f"**{R.RULE['name']}**  \n사는 조건: 직전 {R.RULE['entry_days']}거래일 고가 돌파  \n파는 조건: 산 뒤 최고 종가 대비 -{R.RULE['stop_drop']:.0%}")
    st.markdown(f'<p class="small">시작 자금 {settings.SEED:,}원 · 수수료 {settings.FEE_RATE:.3%} · 매도세 {settings.SELL_TAX_RATE:.2%}</p>',
                unsafe_allow_html=True)

prices, names = load_prices(), R.load_watchlist()
last_bar = prices["date"].max()
last_close = {c: float(g["close"].iloc[-1]) for c, g in prices.groupby("symbol")}
rehearsal = which == REH
if rehearsal:
    ledger = Ledger(settings.OUT / "rehearsal" / "ledger.sqlite")
    broker = PaperBroker(settings.OUT / "rehearsal" / "paper_account.json")
else:
    ledger = Ledger()
    try:
        broker = get_broker()
    except Exception as e:                                # 창구 연결이 안 돼도 화면은 뜬다
        st.warning(f"창구에 연결하지 못해 가상 증권사 계좌로 보여 드립니다: {e}")
        broker = PaperBroker()
slot = settings.SEED // len(names)
seed = settings.SEED

st.title("MY TRADING SYSTEM")
st.markdown(f'<p class="small">모의 운용 · 창구 {broker.name} · 마지막 일봉 {last_bar} · {"리허설 장부" if rehearsal else "실제 장부"}</p>',
            unsafe_allow_html=True)

tab_today, tab_log, tab_note, tab_bt = st.tabs(["오늘", "기록", "시크릿 노트", "과거 시험"])

# ── 오늘 ───────────────────────────────────────────────────
with tab_today:
    cash = sum(ledger.slot_cash(c, slot) for c in names)
    pos = {c: ledger.position(c) for c in names}
    stock = sum(q * last_close[c] for c, q in pos.items())
    total = cash + stock
    a, b, c_ = st.columns(3)
    a.metric("총 평가액", f"{total:,.0f}원", f"{total / seed - 1:+.2%} (시작 {seed:,}원 대비)")
    b.metric("현금", f"{cash:,.0f}원")
    c_.metric("주식 평가액", f"{stock:,.0f}원")
    st.markdown(f'<p class="small">주식 평가액 = 보유 수량 × 마지막 일봉 종가({last_bar}). 아직 팔지 않은 주식의 평가이며 확정된 현금 수익과 다릅니다.</p>',
                unsafe_allow_html=True)

    st.markdown("### 종목별 오늘의 판단")
    rows = []
    for code, name in names.items():
        g = prices[prices["symbol"] == code].reset_index(drop=True)
        entry = ledger.entry_date(code)
        act, why = R.decide(g, entry)
        rows.append({"종목": f"{name}({code})", "보유": f"{pos[code]}주", "산 날": entry or "-",
                     "종가": f"{last_close[code]:,.0f}", "다음 거래일에 할 일": {"BUY": "산다", "SELL": "판다", "STAY": "그대로"}[act],
                     "이유": why})
    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)

    st.markdown("### 시스템 상태")
    now = dt.datetime.now()
    left, right = st.columns([3, 2])
    with left:
        try:
            checks = guard.check(None, broker, ledger, now, last_bar, verify_file=not rehearsal)
        except Exception as e:
            checks = [("GUARD", False, f"점검 실패: {e}")]
        label = {"STOP": "비상 정지", "MOCK": "모의 창구", "DATA": "일봉 데이터", "TIME": "주문 시간", "BOOK": "장부 = 잔고"}
        for n, ok, detail in checks:
            st.markdown(f'<span class="{"ok" if ok else "fail"}">{"OK" if ok else "FAIL"}</span> &nbsp; **{label.get(n, n)}** &nbsp; '
                        f'<span class="small">{detail}</span>', unsafe_allow_html=True)
        st.markdown('<p class="small">FAIL 이 하나라도 있으면 그 순간의 주문은 나가지 않습니다. 장 시간 밖에서는 "주문 시간"이 FAIL 인 것이 정상입니다.</p>',
                    unsafe_allow_html=True)
    with right:
        runs = ledger.table("runs")
        if len(runs):
            r = runs.iloc[-1]
            st.markdown(f"**마지막 하루 루틴** &nbsp; {r['started']}  \n{r['status']} · {r['message'] or ''}")
        else:
            st.markdown("**마지막 하루 루틴** &nbsp; 아직 돌린 적 없음")
        exp = os.getenv("KIWOOM_KEY_EXPIRES")
        if exp:
            left_days = (dt.date.fromisoformat(exp) - dt.date.today()).days
            cls = "ok" if left_days > 7 else "fail"
            st.markdown(f'**모의투자 키 만료일** &nbsp; {exp} &nbsp; <span class="{cls}">{left_days}일 남음</span>', unsafe_allow_html=True)
        else:
            st.markdown('**모의투자 키 만료일** &nbsp; <span class="small">.env 에 KIWOOM_KEY_EXPIRES=YYYY-MM-DD 를 적으면 남은 날을 보여 줍니다 (키움 모의 키는 한 달)</span>',
                        unsafe_allow_html=True)
        st.markdown(f"**비상 정지** &nbsp; {'STOP 파일 있음 (모든 주문 정지)' if settings.STOP_FILE.exists() else '폴더에 STOP 이라는 빈 파일을 만들면 모든 주문이 멈춥니다'}")

# ── 기록 ───────────────────────────────────────────────────
with tab_log:
    orders = ledger.table("orders")
    eq = ledger.table("equity")
    if len(eq) > 1:
        st.markdown("### 자산 곡선")
        e = eq.set_index(pd.to_datetime(eq["date"]))[["total"]].rename(columns={"total": "이 시스템"})
        parts = []
        for code in names:                                   # 같은 날 같은 돈으로 그냥 사서 들고 있었다면
            g = prices[(prices["symbol"] == code) & (prices["date"] >= eq["date"].iloc[0])].set_index("date")["close"]
            if len(g):
                parts.append(slot * g / g.iloc[0])
        if parts:
            hold = sum(parts); hold.index = pd.to_datetime(hold.index)
            e["그냥 보유"] = hold.reindex(e.index).ffill()
        st.line_chart(e, color=["#A9B4FF", "#E0B23C"][: len(e.columns)], height=320)
        st.markdown('<p class="small">그냥 보유 = 첫날 종가에 세 종목을 같은 금액씩 사서 들고 있었다고 가정한 값(비용 제외, 단순 비교용).</p>', unsafe_allow_html=True)
    st.markdown("### 주문 장부")
    if orders.empty:
        st.info("아직 주문 기록이 없습니다. python run_daily.py 또는 python rehearsal.py 를 먼저 돌려 보세요.")
    else:
        counts = orders["status"].map(STATUS_KO).value_counts()
        st.markdown(" · ".join(f"**{k}** {v}건" for k, v in counts.items()))
        view = orders.sort_values(["date", "created_at"], ascending=False).assign(
            상태=lambda d: d["status"].map(STATUS_KO), 방향=lambda d: d["side"].map({"BUY": "매수", "SELL": "매도"}),
            금액=lambda d: (d["fill_qty"] * d["fill_price"]).round(0))
        st.dataframe(view[["date", "name", "방향", "qty", "상태", "order_no", "fill_qty", "fill_price", "금액", "fee", "tax", "reason", "note"]]
                     .rename(columns={"date": "날짜", "name": "종목", "qty": "주문 수량", "order_no": "주문번호", "fill_qty": "체결 수량",
                                      "fill_price": "체결가", "fee": "수수료", "tax": "세금", "reason": "판단 이유", "note": "비고"}),
                     hide_index=True, use_container_width=True, height=420,
                     column_config={"체결가": st.column_config.NumberColumn(format="%.0f"), "금액": st.column_config.NumberColumn(format="%.0f"),
                                    "수수료": st.column_config.NumberColumn(format="%.0f"), "세금": st.column_config.NumberColumn(format="%.0f")})
        st.markdown('<p class="small">접수 ≠ 체결. 자산과 보유 수량은 "체결" 상태만 셉니다.</p>', unsafe_allow_html=True)

# ── 시크릿 노트 ─────────────────────────────────────────────
with tab_note:
    fills = pd.DataFrame([dict(r) for r in ledger.fills()])
    if fills.empty:
        st.info("체결된 거래가 생기면 여기서 한 건씩 되짚어 봅니다.")
    else:
        trips = []                                           # 매수 → 매도를 한 판으로 묶는다
        for code in names:
            buy = None
            for r in fills[fills["symbol"] == code].itertuples():
                if r.side == "BUY":
                    buy = r
                elif buy is not None:
                    trips.append((buy, r)); buy = None
            if buy is not None:
                trips.append((buy, None))
        trips.sort(key=lambda t: t[0].date, reverse=True)
        labels = [f"{b.date}  {b.name}  {'→ ' + s.date if s else '보유 중'}" for b, s in trips]
        st.markdown("### 어느 판을 되짚어 볼까요")
        i = st.selectbox("판", range(len(trips)), format_func=lambda k: labels[k], label_visibility="collapsed")
        b, s = trips[i]
        g = prices[prices["symbol"] == b.symbol].reset_index(drop=True)
        end_px = s.fill_price if s else last_close[b.symbol]
        buy_out = b.fill_qty * b.fill_price + b.fee
        sell_in = (s.fill_qty * s.fill_price - s.fee - s.tax) if s else b.fill_qty * end_px
        pnl = sell_in - buy_out
        l, r_ = st.columns(2)
        with l:
            st.markdown("### 그날 남긴 기록")
            st.markdown(f"**정해 둔 조건** &nbsp; 직전 {R.RULE['entry_days']}거래일 고가를 종가가 넘으면 다음 거래일에 산다  \n"
                        f"**판단한 날의 숫자** &nbsp; {b.signal_date} · {b.reason}  \n"
                        f"**체결** &nbsp; {b.date} · {b.fill_qty}주 × {b.fill_price:,.0f}원 (수수료 {b.fee:,.0f}원)")
            if s:
                st.markdown(f"**파는 판단** &nbsp; {s.signal_date} · {s.reason}  \n"
                            f"**매도 체결** &nbsp; {s.date} · {s.fill_qty}주 × {s.fill_price:,.0f}원 (수수료 {s.fee:,.0f} · 세금 {s.tax:,.0f}원)")
            st.markdown(f"**{'확정 손익' if s else '평가 손익'}** &nbsp; {pnl:+,.0f}원 ({pnl / buy_out:+.1%})"
                        + ("" if s else f" &nbsp; <span class='small'>마지막 종가 {end_px:,.0f}원 기준, 아직 팔지 않음</span>"), unsafe_allow_html=True)
        with r_:
            st.markdown("### 되짚어 볼 부분")
            seen = g[g["date"] <= b.signal_date]
            kept_buy = bool(R.signal(seen)) and b.signal_date < b.date
            st.markdown(f'<span class="{"ok" if kept_buy else "fail"}">{"OK" if kept_buy else "FAIL"}</span> &nbsp; 조건이 충족된 뒤에 샀는가 (판단일 {b.signal_date} < 체결일 {b.date})',
                        unsafe_allow_html=True)
            if s:
                held = g[(g["date"] >= b.date) & (g["date"] <= s.signal_date)]
                drop = held["close"].iloc[-1] / held["close"].max() - 1
                kept_sell = R.should_stop(drop)
                st.markdown(f'<span class="{"ok" if kept_sell else "fail"}">{"OK" if kept_sell else "FAIL"}</span> &nbsp; 파는 조건이 충족된 뒤에 팔았는가 (최고 종가 대비 {drop:+.1%})',
                            unsafe_allow_html=True)
                after = g[g["date"] > s.date].head(20)
                if len(after):
                    ch = after["close"].iloc[-1] / s.fill_price - 1
                    st.markdown(f'<span class="small">판 뒤 {len(after)}거래일 동안 주가는 {ch:+.1%}. 결과가 아쉬워도, 규칙을 지켰는지가 먼저입니다.</span>', unsafe_allow_html=True)
            period = g[(g["date"] >= b.signal_date) & (g["date"] <= (s.date if s else last_bar))].set_index("date")[["close"]]
            period.index = pd.to_datetime(period.index)
            st.line_chart(period.rename(columns={"close": "종가"}), color="#A9B4FF", height=180)
        st.markdown("### 내 메모 (다음에 고칠 것)")
        notes = ledger.table("notes")
        mine = notes[(notes["symbol"] == b.symbol) & (notes["date"] == b.date)]
        for n in mine.itertuples():
            st.markdown(f"- {n.text} &nbsp; <span class='small'>{n.created_at}</span>", unsafe_allow_html=True)
        with st.form(f"note_{b.symbol}_{b.date}", clear_on_submit=True):
            text = st.text_input("한 줄로 적습니다", placeholder="예: 돌파 다음 날 시가가 이미 3% 올라 있었다. 시가 갭이 클 때는 건너뛰는 조건을 실험해 볼 것")
            if st.form_submit_button("장부에 저장") and text.strip():
                ledger.add_note(b.date, b.symbol, text.strip())
                st.rerun()

# ── 과거 시험 ───────────────────────────────────────────────
with tab_bt:
    @st.cache_data(ttl=600)
    def bt(rule_key):
        res = backtest.run(load_prices(), R.load_watchlist(), R.RULE)
        return res.equity, res.by_symbol, len(res.trades)
    eq_bt, by, n_tr = bt(str(R.RULE))
    sr, sh = backtest.stats(eq_bt["rule"], eq_bt["date"], seed), backtest.stats(eq_bt["hold"], eq_bt["date"], seed)
    st.markdown(f"### {eq_bt['date'].iloc[0]} ~ {eq_bt['date'].iloc[-1]} · 같은 {seed:,}원으로 출발 · 수수료·세금 포함")
    a, b_, c_, d = st.columns(4)
    a.metric("규칙 · 총수익률", f"{sr['total']:+.1%}")
    b_.metric("규칙 · 최대 낙폭", f"{sr['mdd']:.1%}")
    c_.metric("그냥 보유 · 총수익률", f"{sh['total']:+.1%}")
    d.metric("그냥 보유 · 최대 낙폭", f"{sh['mdd']:.1%}")
    e = eq_bt.set_index(pd.to_datetime(eq_bt["date"]))[["rule", "hold"]].rename(columns={"rule": "규칙", "hold": "그냥 보유"})
    st.line_chart(e, color=["#A9B4FF", "#E0B23C"], height=340)
    show = by.assign(종목=by["name"], 규칙=by["rule_total"].map("{:+.1%}".format), 그냥보유=by["hold_total"].map("{:+.1%}".format),
                     규칙낙폭=by["rule_mdd"].map("{:.1%}".format), 보유낙폭=by["hold_mdd"].map("{:.1%}".format),
                     이긴판=by["wins"].astype(str) + "/" + by["rounds"].astype(str), 주식든날=by["days_in"].map("{:.0%}".format))
    st.dataframe(show[["종목", "규칙", "그냥보유", "규칙낙폭", "보유낙폭", "trades", "이긴판", "주식든날"]].rename(
        columns={"그냥보유": "그냥 보유", "규칙낙폭": "규칙 최대 낙폭", "보유낙폭": "보유 최대 낙폭", "trades": "거래", "이긴판": "이긴 판", "주식든날": "주식 든 날"}),
        hide_index=True, use_container_width=True)
    st.markdown(f'<p class="small">거래 {n_tr}건. 과거 성과는 미래 수익을 보장하지 않습니다. 숫자를 바꿔 본 결과는 python backtest.py --grid, '
                '앞 기간에서 고른 숫자를 뒤 기간에서 확인하려면 python backtest.py --split 2025-06-30</p>', unsafe_allow_html=True)
