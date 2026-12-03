"""
app: 브라우저로 보는 내 매매 화면.

계산은 여기서 새로 하지 않는다. plan.py 의 make_plan, broker.py, ledger.py 가 낸 값을 받아 보여 주기만 한다.
왼쪽에서 날짜를 고르면 order.py 에 날짜를 붙였을 때처럼 "그날 아침 09:05" 라고 치고 연습한다.
주문은 guard.check 의 네 묶음이 다 OK 일 때만, [주문 보내기] 버튼을 눌러야(= 내 승인) order.py 의 execute 로 나간다.
'기록' 은 장부(ledger)에 적힌 주문을 최근 것부터 보여 준다.
왼쪽의 '되짚어 볼 장부' 에서 실제 장부나 리허설 장부를 고르면 아래쪽 '자산 곡선' 과 '기록' 이 그 장부로 바뀐다.
(위쪽의 내 돈 · 준비 상태 · 오늘의 판단 · 오늘의 주문은 언제나 실제 장부를 쓴다.)
'AI 의 의견' 은 ai_opinion.py 가 계산한 참고 의견이다(고른 날짜보다 앞선 일봉만 사용). 주문을 막거나 바꾸지 않는다.
'복기 노트' 는 산 것 → 판 것을 한 판으로 묶어, 규칙을 지켰는지(rule.py 의 signal · should_stop)를 다시 확인하고 메모를 장부에 남긴다.
'준비 상태' 는 일봉 · 창구 · 텔레그램 · 비상 정지 · 한도 숫자를 한자리에 보여 준다.
[비상 정지] 버튼은 STOP 이라는 빈 파일을 만들고, [정지 풀기] 는 그 파일을 지운다. STOP 이 있는 동안에는 어떤 주문도 나가지 않는다.
왼쪽 스위치에서 '오늘' 을 고르면 날짜는 오늘, 시각은 지금, 창구는 .env 의 ORDER_BROKER 로 같은 판단 · 같은 확인 네 묶음을 거쳐 주문한다.
('지난 날짜로 해 보기' 는 연습 계좌에서만 보낸다. '오늘' 은 연습 계좌와 증권사 모의 계좌로 보낸다.)
[연결 시험] 은 test_order.py 와 같은 일을 한다: 증권사 모의 계좌에서 1주를 사고 바로 판다. 장부는 건드리지 않는다.

실행  streamlit run app.py
"""
import datetime as dt

import pandas as pd
import streamlit as st

import backtest
import ai_opinion
import guard
import notify
import order as O
import plan as P
import rule as R
import settings
import test_order as T
from broker import get_broker, label
from ledger import Ledger

st.set_page_config(page_title="내 매매 화면", layout="wide")

# ── 왼쪽: 주문하는 날 고르기 (지난 날짜로 해 보기 · 오늘), 날짜 고르기 ───────────
DAY_MODE = st.sidebar.radio("주문하는 날", ["지난 날짜로 해 보기", "오늘"], horizontal=True,
                            help="지난 날짜로 해 보기: 고른 날 아침 09:05 라고 치고, 연습 계좌에서만 보냅니다. "
                                 "오늘: 지금 시각으로 .env 의 ORDER_BROKER 창구에 보냅니다.")
live_day = DAY_MODE == "오늘"
if live_day:                                             # 오늘: 날짜는 오늘, 시각은 지금 (화면을 다시 그릴 때마다 새로 읽는다)
    now = dt.datetime.now()
    day = now.date()
else:
    day = st.sidebar.date_input("날짜", value=dt.date(2026, 9, 28), format="YYYY-MM-DD")
    now = dt.datetime.combine(day, dt.time(9, 5))        # order.py 처럼 그날 아침 09:05 라고 친다 (연습용)
today = day.isoformat()

# ── 재료: 창구 · 장부 · 오늘의 계획 (전부 기존 파일이 계산한다) ──────
broker, ledger = get_broker(as_of=None if live_day else today), Ledger()   # 오늘이면 order.py 를 날짜 없이 돌릴 때와 같은 창구
try:
    plan = P.make_plan(today, broker, ledger)
except SystemExit as e:                                  # 예: 고른 날짜 이전의 일봉이 없을 때
    st.error(str(e))
    st.stop()
st.sidebar.caption(f"오늘 {now:%Y-%m-%d %H:%M} 지금 · 판단에 쓴 마지막 일봉 {plan['signal_date']}" if live_day
                   else f"{now:%Y-%m-%d %H:%M} 라고 치는 연습 · 판단에 쓴 마지막 일봉 {plan['signal_date']}")

# ── 왼쪽: 되짚어 볼 장부 고르기 (아래쪽 자산 곡선 · 기록에만 쓴다) ─────
BOOKS = {"실제 장부": settings.LEDGER_DB, "리허설 장부": settings.OUT / "rehearsal" / "ledger.sqlite"}
book = st.sidebar.radio("되짚어 볼 장부", list(BOOKS), captions=[str(path.relative_to(settings.ROOT)) for path in BOOKS.values()])
st.sidebar.caption("고른 장부는 자산 곡선과 기록에만 씁니다. 내 돈 · 오늘의 판단 · 오늘의 주문은 언제나 실제 장부입니다.")

# ── 맨 위: 창구 이름 ──────────────────────────────────────────
WEEK = "월화수목금토일"
if live_day:                                             # 맨 위: 지금 어느 쪽인지 (창구 이름은 아래 제목이 말한다)
    st.warning(f"### 오늘 · {now:%Y-%m-%d} ({WEEK[now.weekday()]}) {now:%H:%M}")
else:
    st.info(f"### 지난 날짜로 해 보기 · {now:%Y-%m-%d %H:%M} 라고 치고")
st.title(f"창구: {label(broker.name, broker.is_mock)}")

# ── 내 돈 세 칸 ───────────────────────────────────────────────
cash = broker.cash()
stock = sum(qty * broker.price(code) for code, qty in broker.positions().items())   # broker.py 맨 아래 출력과 같은 식
money = st.container(horizontal=True)                    # 세 칸을 옆으로. 창이 좁으면 다음 줄로 넘어가 숫자가 잘리지 않는다
money.metric("현금", settings.won(cash), border=True, width="content")
money.metric("주식", settings.won(stock), border=True, width="content")
money.metric("합계", settings.won(cash + stock), border=True, width="content")

# ── 준비 상태 ─────────────────────────────────────────────────
# 값은 settings.py · notify.py · broker.py 에 있는 것을 그대로 읽는다. 준비가 안 된 줄에는 할 일을 같이 적는다.
st.subheader("준비 상태")
age = (day - dt.date.fromisoformat(plan["signal_date"])).days
stopped = settings.STOP_FILE.exists()
READY = [
    (age <= settings.MAX_DATA_AGE_DAYS, f"일봉 · {plan['signal_date']} 까지 있음 ({age}일 전)",
     f"일봉이 오래됐습니다(기한 {settings.MAX_DATA_AGE_DAYS}일). python collect2.py 로 새로 받습니다."),
    (broker.is_mock, f"창구 · {label(broker.name, broker.is_mock)}",
     "모의 창구가 아닙니다. .env 의 ORDER_BROKER 줄을 확인합니다."),
    (notify.enabled(), "텔레그램 · " + ("연결됨" if notify.enabled() else "연결 안 됨 (알림은 터미널에 표시)"),
     ".env 에 TELEGRAM_BOT_TOKEN 과 TELEGRAM_CHAT_ID 두 줄을 넣고 화면을 다시 띄웁니다."),
    (not stopped, "비상 정지 · " + ("STOP 파일 있음 (모든 주문이 멈춤)" if stopped else "STOP 파일 없음"),
     "아래 [정지 풀기] 를 누르면 STOP 파일이 지워지고 다시 주문할 수 있습니다."),
]
for ok, text, todo in READY:
    st.markdown(f":green-badge[OK] {text}" if ok else f":orange-badge[확인] {text}")
    if not ok:
        st.caption("할 일: " + todo)
st.markdown(f":blue-badge[한도] 한 건 {settings.MAX_ORDER_KRW:,}원 · 하루 {settings.MAX_ORDERS_PER_DAY}건 · "
            f"가격 폭 ±{settings.PRICE_BAND:.0%} · 일봉 기한 {settings.MAX_DATA_AGE_DAYS}일")
st.caption("한도를 바꾸려면 .env 에 같은 이름으로 적습니다. 예: MAX_ORDER_KRW=1000000")
if st.button("정지 풀기" if stopped else "비상 정지", help="STOP 이라는 빈 파일을 만들거나 지웁니다. 있는 동안에는 어떤 주문도 나가지 않습니다."):
    if stopped:
        settings.STOP_FILE.unlink(missing_ok=True)       # 정지 풀기: STOP 파일을 지운다
    else:
        settings.STOP_FILE.touch()                       # 비상 정지: STOP 이라는 빈 파일을 만든다
    st.rerun()                                           # 화면을 다시 그려 확인 네 묶음이 바로 바뀌게 한다

# [연결 시험]: test_order.py 와 같은 일 (증권사 모의 계좌에서 1주 사고 바로 팔기). 주문하는 날 스위치와 상관없이 지금 시각으로 한다
test_why = T.refuse(broker, dt.datetime.now())          # guard 의 STOP · MOCK · TIME 줄 그대로. 안 되면 버튼을 잠그고 이유를 보인다
if st.button("연결 시험", disabled=bool(test_why),
             help="증권사 모의 계좌로 주문이 정말 나가는지 봅니다. 장부는 건드리지 않고 out/test_orders.log 에 따로 남깁니다."):
    said = []
    with st.spinner("연결 시험 중… (체결을 기다리느라 1분까지 걸릴 수 있습니다)"):
        T.run(broker, T.DEFAULT_CODE, dt.datetime.now(), say=said.append)
    st.session_state["test_order"] = said
    st.rerun()
st.caption(f"연결 시험: {R.load_watchlist().get(T.DEFAULT_CODE, T.DEFAULT_CODE)} 1주를 사고 체결을 확인한 다음 바로 팝니다. "
           "증권사 모의 계좌에서 평일 장 시간에만 합니다 (python test_order.py 와 같음)")
if test_why:
    st.caption("연결 시험 잠김: " + test_why)
if st.session_state.get("test_order"):
    st.code("\n".join(st.session_state["test_order"]), language=None)

# ── 종목별 오늘의 판단 ─────────────────────────────────────────
st.subheader("종목별 오늘의 판단")
WORD = {"BUY": "산다", "SELL": "판다", "STAY": "기다린다"}
st.dataframe(pd.DataFrame([{"종목": f"{it['name']}({it['symbol']})", "판단": WORD[it["action"]], "이유": it["reason"]}
                           for it in plan["items"]]), hide_index=True)

# ── AI 의 의견 (참고만. 주문을 바꾸지 않는다) ─────────────────────────
@st.cache_data(show_spinner="AI 의 의견을 계산하는 중…")
def ai_opinions(day: str) -> dict:
    return ai_opinion.opinions(day)                      # 계산은 ai_opinion.py 가 한다 (predict.py 의 특징 · 로지스틱 회귀 그대로)


st.subheader("AI 의 의견")
ops = ai_opinions(today)
st.dataframe(pd.DataFrame([{"종목": f"{it['name']}({it['symbol']})",
                            "다음 거래일 예측": ops[it["symbol"]]["word"] if ops.get(it["symbol"]) else "-",
                            "시험 정확도": f"{ops[it['symbol']]['test_acc']:.1%}" if ops.get(it["symbol"]) else "-",
                            "기준선(무조건 오른다)": f"{ops[it['symbol']]['always_up']:.1%}" if ops.get(it["symbol"]) else "-",
                            "참고": ("참고함" if ops[it["symbol"]]["usable"] else "참고하지 않음") if ops.get(it["symbol"]) else "일봉 부족"}
                           for it in plan["items"]]), hide_index=True)
any_op = next((o for o in ops.values() if o), None)
if any_op:
    st.caption(f"로지스틱 회귀 · 앞 70% 로 배우고 뒤 30% 로 시험 · 의견에 쓴 마지막 일봉 {any_op['date']} · "
               "시험 정확도가 기준선보다 높지 않으면 참고하지 않음 · 주문을 바꾸지 않는 참고 의견")

# ── 오늘의 주문 ───────────────────────────────────────────────
st.subheader("오늘의 주문")
SIDE = {"BUY": "매수", "SELL": "매도"}
SENT = f"sent_{'오늘_' if live_day else ''}{today}"
for kind, text in st.session_state.get(SENT, []):        # 이 화면에서 방금 보낸 주문의 결과
    getattr(st, kind)(text)

# 검문소: guard.check 의 열 줄을 네 묶음으로 줄인다
GROUPS = {"① 때 (STOP·TIME·DATA)": ("STOP", "TIME", "DATA"), "② 창구와 장부 (MOCK·BOOK)": ("MOCK", "BOOK"),
          "③ 중복 (ONCE·COUNT)": ("ONCE", "COUNT"), "④ 금액 (SIZE·FUNDS·PRICE)": ("SIZE", "FUNDS", "PRICE")}
last_close = {it["symbol"]: it["last_close"] for it in plan["items"]}    # 판단에 쓴 마지막 종가 (계획서에 들어 있다)


def show_groups(checked, groups) -> bool:
    """guard 의 줄을 묶음별로 OK / FAIL 로 보이고, 전부 OK 면 True. checked = [(앞에 붙일 이름, guard 줄들), …]"""
    all_ok = True
    for title, members in groups.items():
        why = [f"{who}{name}: {detail}" for who, lines in checked for name, ok, detail in lines if name in members and not ok]
        st.markdown(f":red-badge[FAIL] {title}" if why else f":green-badge[OK] {title}")
        for w in why:
            st.text(w)                                   # FAIL 이유는 guard 가 적은 글자 그대로
        all_ok = all_ok and not why
    return all_ok


ready = False                                            # 네 묶음이 다 OK 일 때만 True
if not plan["orders"]:
    st.info("오늘 낼 주문이 없습니다.")
    if live_day:                                         # 오늘: 낼 주문이 없어도 지금 주문할 수 있는 때 · 창구인지 보여 준다
        show_groups([("", guard.check(None, broker, ledger, now, plan["signal_date"]))], dict(list(GROUPS.items())[:2]))
        st.caption("③ 중복 · ④ 금액은 낼 주문이 있을 때 봅니다.")
else:
    st.dataframe(pd.DataFrame([{"종목": f"{o['name']}({o['symbol']})", "방향": SIDE[o["side"]], "수량": o["qty"],
                                "지금 가격": settings.won(o["ref_price"]), "예상 금액": settings.won(o["amount"])}
                               for o in plan["orders"]]), hide_index=True)
    checked = [(o, guard.check(o, broker, ledger, now, plan["signal_date"], last_close.get(o["symbol"]))) for o in plan["orders"]]
    ready = show_groups([(f"{o['name']} ", lines) for o, lines in checked], GROUPS)
if live_day:
    if not broker.is_mock:                               # 오늘: 모의가 아닌 창구로는 이 화면에서 보내지 않는다
        st.warning(f"창구 {label(broker.name, broker.is_mock)} 는 모의 창구가 아닙니다. 이 화면의 오늘 주문은 연습 계좌와 "
                   "증권사 모의 계좌(키움증권 · 한국투자증권)로만 보냅니다.")
        ready = False
elif broker.name != "paper":                             # order.py 와 같은 안전장치
    st.warning("지난 날짜로 하는 연습 주문은 연습 계좌(.env 의 ORDER_BROKER=paper)에서만 보냅니다.")
    ready = False

# 버튼 바로 위: 주문할 종목의 AI 의견 한 줄 (위 'AI 의 의견' 칸과 같은 숫자). 보여 주기만 한다 — ready · 수량은 건드리지 않는다
for o in plan["orders"]:
    op = ops.get(o["symbol"])
    st.markdown(f":blue-badge[AI 의 의견] {o['name']} {SIDE[o['side']]} {o['qty']}주에 대해 · "
                + (op["line"] if op else "일봉이 모자라 의견이 없습니다"))

if st.button("주문 보내기", type="primary", disabled=not ready) and ready:     # 버튼을 누르는 것이 승인이다
    results = O.execute(plan, broker, ledger, now, approve=lambda text: True, last_close=last_close,
                        quiet=True, last_bar=plan["signal_date"])
    lines = []
    for o, r in zip(plan["orders"], results):
        what = f"{o['name']}({o['symbol']}) {SIDE[o['side']]} {o['qty']}주"
        if r.get("skipped"):
            lines.append(("info", f"{what} → 이미 처리된 주문입니다 ({r['status']}). 다시 내지 않았습니다."))
        elif r["status"] == "FILLED":
            lines.append(("success", f"{what} → 접수 번호 {r['order_no']} · 체결 {r['fill_qty']}주 @ {r['fill_price']:,.0f}원"))
        elif r.get("order_no"):
            lines.append(("warning", f"{what} → 접수 번호 {r['order_no']} · 체결은 아직 확인하지 못했습니다 ({r['status']})"))
        else:
            lines.append(("error", f"{what} → {r['status']} {r.get('why', '')}".strip()))
    told = notify.send(f"[주문 결과] {today} · 창구 {label(broker.name, broker.is_mock)}\n" + "\n".join(text for _, text in lines))
    lines.append(("caption", "알림을 텔레그램으로 보냈습니다." if told else "알림은 터미널에 표시했습니다 (텔레그램 설정이 없거나 전송 실패)."))
    st.session_state[SENT] = lines                       # 결과를 기억해 두고
    st.rerun()                                           # 화면을 처음부터 다시 그린다 (내 돈·판단이 새 값으로 바뀐다)
if live_day:
    st.caption(f"오늘에서는 누르면 {label(broker.name, broker.is_mock)} 로 바로 나갑니다. 증권사 모의 계좌라면 증권사 앱의 주문 내역에서 같이 확인합니다.")
st.caption("버튼을 누르는 것이 승인입니다. 네 묶음이 모두 OK 일 때만 눌립니다. AI 의 의견은 같이 보는 참고이며 주문을 막거나 바꾸지 않습니다.")

# ── 되짚어 볼 장부 (왼쪽에서 고른 것) ───────────────────────────
if book == "실제 장부":
    review = ledger
elif BOOKS[book].exists():
    review = Ledger(BOOKS[book])
else:                                                    # Ledger() 는 없는 파일을 새로 만들어 버리므로 먼저 확인한다
    st.info("리허설 장부가 아직 없습니다. 터미널에서 python rehearsal.py --from 2023-11-01 을 먼저 실행하세요.")
    st.stop()


@st.cache_data(show_spinner=False)
def hold_curve(first_day: str) -> pd.Series:
    """그냥 보유: 새로 계산하지 않고 backtest.py 의 run 을 그 날짜부터 돌려 나온 hold 값을 쓴다."""
    return backtest.run(R.load_prices(), R.load_watchlist(), R.RULE, start=first_day).equity.set_index("date")["hold"]


# ── 자산 곡선 ─────────────────────────────────────────────────
st.subheader(f"자산 곡선 · {book}")
eq = review.table("equity")                              # 날마다 적어 둔 자산 (date, cash, stock, total)
if len(eq) < 2:
    st.info(f"이 장부의 자산 기록은 {len(eq)}일치입니다. 이틀치 이상 쌓이면 곡선이 그려집니다.")
else:
    curve = pd.DataFrame({"이 시스템": eq.set_index("date")["total"]})
    curve["그냥 보유"] = hold_curve(eq["date"].iloc[0]).reindex(curve.index).ffill()
    last = st.container(horizontal=True)                 # 마지막 날의 두 값과 시작 돈 대비 수익률
    for col in curve.columns:
        last.metric(f"{col} · {curve.index[-1]}", settings.won(curve[col].iloc[-1]),
                    f"{curve[col].iloc[-1] / settings.SEED - 1:+.1%}", border=True, width="content")
    curve.index = pd.to_datetime(curve.index)
    st.line_chart(curve, color=["#A9B4FF", "#E0B23C"], height=300)
    st.caption(f"{eq['date'].iloc[0]} ~ {eq['date'].iloc[-1]} · {len(eq)}일 · 수익률은 시작 돈 {settings.won(settings.SEED)} 대비 · "
               "그냥 보유 = 같은 날 같은 돈으로 사서 끝까지 들고 있었을 때 (backtest.py 가 계산한 값)")

# ── 기록 ─────────────────────────────────────────────────────
st.subheader(f"기록 · {book}")
STATUS = {"FILLED": "체결", "SUBMITTED": "접수·체결 미확인", "DECLINED": "승인 거절", "BLOCKED": "검문소에서 막힘",
          "FAILED": "실패", "UNKNOWN": "응답 없음"}
rows = review.orders()[::-1]                             # 고른 장부의 주문 전부, 최근 것부터
if not rows:
    st.info("아직 장부에 주문 기록이 없습니다.")
else:
    st.caption(f"주문 {len(rows)}건")
    st.dataframe(pd.DataFrame([{"날짜": r["date"], "종목": f"{r['name']}({r['symbol']})", "방향": SIDE[r["side"]], "수량": r["qty"],
                                "상태": STATUS.get(r["status"], r["status"]), "주문번호": r["order_no"] or "",
                                "체결 수량": r["fill_qty"], "체결가": settings.won(r["fill_price"]) if r["fill_qty"] else "",
                                "이유": " — ".join(t for t in (r["reason"], r["note"]) if t)}      # 주문한 이유 — 막히거나 실패한 까닭(메모)
                               for r in rows]), hide_index=True)

# ── 복기 노트: 고른 장부의 한 판(산 것 → 판 것)씩 되짚기 ─────────────
st.subheader(f"복기 노트 · {book}")
fills = review.fills()                                   # 체결(FILLED)만, 오래된 것부터
trips, holding = [], 0                                   # 종목별로 산 것 → 판 것 한 쌍 = 한 판
for code in dict.fromkeys(r["symbol"] for r in fills):
    buy = None
    for r in (x for x in fills if x["symbol"] == code):
        if r["side"] == "BUY":
            buy = r
        elif buy is not None:
            trips.append((buy, r))
            buy = None
    holding += buy is not None                           # 아직 팔지 않은 판
trips.sort(key=lambda t: t[0]["date"], reverse=True)     # 최근 것부터

prices = R.load_prices()


def pnl(b, s) -> tuple[float, float]:
    """한 판의 손익 = 판 돈(수수료·세금 뺀 것) − 산 돈(수수료 더한 것). 장부의 체결 값만 쓴다."""
    paid = b["fill_qty"] * b["fill_price"] + b["fee"]
    got = s["fill_qty"] * s["fill_price"] - s["fee"] - s["tax"]
    return got - paid, (got - paid) / paid


def kept(b, s) -> tuple[bool, str, bool, str]:
    """규칙을 지켰는가: rule.py 의 signal · should_stop 을 그날까지의 일봉으로 다시 부른다."""
    g = prices[prices["symbol"] == b["symbol"]].reset_index(drop=True)
    seen = g[g["date"] <= b["signal_date"]]              # 산 판단을 한 날까지
    n = R.RULE["entry_days"]
    ok_buy = bool(R.signal(seen)) and b["signal_date"] < b["date"]
    why_buy = (f"판단일 {b['signal_date']} 종가 {seen['close'].iloc[-1]:,.0f} > 직전 {n}일 최고가 "
               f"{seen['high'].iloc[-(n + 1):-1].max():,.0f} · 체결은 다음 거래일 {b['date']}")
    held = g[(g["date"] >= b["date"]) & (g["date"] <= s["signal_date"])]   # 산 날부터 판 판단을 한 날까지
    drop = held["close"].iloc[-1] / held["close"].max() - 1
    ok_sell = R.should_stop(drop)
    why_sell = (f"판단일 {s['signal_date']} 종가 {held['close'].iloc[-1]:,.0f} = 산 뒤 최고 {held['close'].max():,.0f} 대비 "
                f"{drop:+.1%} (한도 -{R.RULE['stop_drop']:.0%})")
    return ok_buy, why_buy, ok_sell, why_sell


if not trips:
    st.info("아직 사고판 판이 없습니다." + (f" 들고 있는 판 {holding}개는 판 뒤에 여기 나옵니다." if holding else ""))
else:
    results = [(b, s, *pnl(b, s), *kept(b, s)) for b, s in trips]
    wins = sum(1 for x in results if x[2] > 0)
    rule_ok = sum(1 for x in results if x[4] and x[6])
    st.markdown(f"**{len(trips)}판** · 이익 {wins} · 손실 {len(trips) - wins} · 규칙을 지킨 판 {rule_ok}"
                + (f" · 아직 팔지 않은 판 {holding}" if holding else ""))
    labels = [f"{b['date']} {b['name']} → {s['date']} · {money:+,.0f}원" for b, s, money, *_ in results]
    i = st.selectbox("되짚어 볼 판 (최근 것부터)", range(len(results)), format_func=lambda k: labels[k], key=f"trip_{book}")
    b, s, money, rate, ok_buy, why_buy, ok_sell, why_sell = results[i]
    left, right = st.columns(2, border=True)
    with left:
        st.markdown("**그날의 기록**")
        st.markdown(f"산 판단 · {b['signal_date']} · {b['reason']}  \n"
                    f"매수 체결 · {b['date']} · {b['fill_qty']}주 × {b['fill_price']:,.0f}원 · 수수료 {b['fee']:,.0f}원  \n"
                    f"판 판단 · {s['signal_date']} · {s['reason']}  \n"
                    f"매도 체결 · {s['date']} · {s['fill_qty']}주 × {s['fill_price']:,.0f}원 · 수수료 {s['fee']:,.0f}원 · 세금 {s['tax']:,.0f}원")
        st.metric("이 판의 손익", f"{money:+,.0f}원", f"{rate:+.1%}", border=False)
    with right:
        st.markdown("**규칙을 지켰는가**")
        st.markdown(f"{':green-badge[OK]' if ok_buy else ':red-badge[FAIL]'} 산 날 (rule.signal)  \n{why_buy}")
        st.markdown(f"{':green-badge[OK]' if ok_sell else ':red-badge[FAIL]'} 판 날 (rule.should_stop)  \n{why_sell}")
        st.caption("결과(손익)와 판단(규칙)은 따로 봅니다. 손해 본 판도 두 줄이 OK 면 규칙대로 한 판입니다.")
    notes = review.table("notes")
    mine = notes[(notes["symbol"] == b["symbol"]) & (notes["date"] == b["date"])]
    for note in mine.itertuples():
        st.markdown(f"- {note.text}  \n  :gray[{note.created_at.replace('T', ' ')} 에 적음]")
    with st.form(f"note_{book}_{b['symbol']}_{b['date']}", clear_on_submit=True):
        text = st.text_input("메모 한 줄 (다음에 고칠 것)", placeholder="예: 돌파 다음 날 시가가 이미 많이 올라 있었다. 시가 갭이 클 때는 어떻게 할지 실험해 볼 것")
        if st.form_submit_button("장부에 저장") and text.strip():
            review.add_note(b["date"], b["symbol"], text.strip())    # 장부의 notes 표에 날짜 · 종목과 함께 남는다
            st.rerun()
