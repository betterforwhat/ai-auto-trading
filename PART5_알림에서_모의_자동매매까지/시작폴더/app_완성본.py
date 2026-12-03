"""
app: 브라우저로 보는 내 매매 화면.

계산은 여기서 새로 하지 않는다. plan.py 의 make_plan, broker.py, ledger.py 가 낸 값을 받아 보여 주기만 한다.
왼쪽에서 날짜를 고르면 order.py 에 날짜를 붙였을 때처럼 "그날 아침 09:05" 라고 치고 연습한다.
주문은 guard.check 의 네 묶음이 다 OK 일 때만, [주문 보내기] 버튼을 눌러야(= 내 승인) order.py 의 execute 로 나간다.
맨 아래 '기록' 은 장부(ledger)에 적힌 주문을 최근 것부터 보여 준다.

실행  streamlit run app.py
"""
import datetime as dt

import pandas as pd
import streamlit as st

import guard
import notify
import order as O
import plan as P
import settings
from broker import get_broker, label
from ledger import Ledger

st.set_page_config(page_title="내 매매 화면", layout="wide")

# ── 왼쪽: 날짜 고르기 ─────────────────────────────────────────
day = st.sidebar.date_input("날짜", value=dt.date(2026, 9, 28), format="YYYY-MM-DD")
today = day.isoformat()
now = dt.datetime.combine(day, dt.time(9, 5))            # order.py 처럼 그날 아침 09:05 라고 친다 (연습용)

# ── 재료: 창구 · 장부 · 오늘의 계획 (전부 기존 파일이 계산한다) ──────
broker, ledger = get_broker(as_of=today), Ledger()
try:
    plan = P.make_plan(today, broker, ledger)
except SystemExit as e:                                  # 예: 고른 날짜 이전의 일봉이 없을 때
    st.error(str(e))
    st.stop()
st.sidebar.caption(f"{now:%Y-%m-%d %H:%M} 라고 치는 연습 · 판단에 쓴 마지막 일봉 {plan['signal_date']}")

# ── 맨 위: 창구 이름 ──────────────────────────────────────────
st.title(f"창구: {label(broker.name, broker.is_mock)}")

# ── 내 돈 세 칸 ───────────────────────────────────────────────
cash = broker.cash()
stock = sum(qty * broker.price(code) for code, qty in broker.positions().items())   # broker.py 맨 아래 출력과 같은 식
money = st.container(horizontal=True)                    # 세 칸을 옆으로. 창이 좁으면 다음 줄로 넘어가 숫자가 잘리지 않는다
money.metric("현금", settings.won(cash), border=True, width="content")
money.metric("주식", settings.won(stock), border=True, width="content")
money.metric("합계", settings.won(cash + stock), border=True, width="content")

# ── 종목별 오늘의 판단 ─────────────────────────────────────────
st.subheader("종목별 오늘의 판단")
WORD = {"BUY": "산다", "SELL": "판다", "STAY": "기다린다"}
st.dataframe(pd.DataFrame([{"종목": f"{it['name']}({it['symbol']})", "판단": WORD[it["action"]], "이유": it["reason"]}
                           for it in plan["items"]]), hide_index=True)

# ── 오늘의 주문 ───────────────────────────────────────────────
st.subheader("오늘의 주문")
SIDE = {"BUY": "매수", "SELL": "매도"}
for kind, text in st.session_state.get(f"sent_{today}", []):         # 이 화면에서 방금 보낸 주문의 결과
    getattr(st, kind)(text)

# 검문소: guard.check 의 열 줄을 네 묶음으로 줄인다
GROUPS = {"① 때 (STOP·TIME·DATA)": ("STOP", "TIME", "DATA"), "② 창구와 장부 (MOCK·BOOK)": ("MOCK", "BOOK"),
          "③ 중복 (ONCE·COUNT)": ("ONCE", "COUNT"), "④ 금액 (SIZE·FUNDS·PRICE)": ("SIZE", "FUNDS", "PRICE")}
last_close = {it["symbol"]: it["last_close"] for it in plan["items"]}    # 판단에 쓴 마지막 종가 (계획서에 들어 있다)
ready = False                                            # 네 묶음이 다 OK 일 때만 True
if not plan["orders"]:
    st.info("오늘 낼 주문이 없습니다.")
else:
    st.dataframe(pd.DataFrame([{"종목": f"{o['name']}({o['symbol']})", "방향": SIDE[o["side"]], "수량": o["qty"],
                                "지금 가격": settings.won(o["ref_price"]), "예상 금액": settings.won(o["amount"])}
                               for o in plan["orders"]]), hide_index=True)
    checked = [(o, guard.check(o, broker, ledger, now, plan["signal_date"], last_close.get(o["symbol"]))) for o in plan["orders"]]
    ready = True
    for title, members in GROUPS.items():
        why = [f"{o['name']} {name}: {detail}" for o, lines in checked for name, ok, detail in lines if name in members and not ok]
        st.markdown(f":red-badge[FAIL] {title}" if why else f":green-badge[OK] {title}")
        for w in why:
            st.text(w)                                   # FAIL 이유는 guard 가 적은 글자 그대로
        ready = ready and not why
if broker.name != "paper":                               # order.py 와 같은 안전장치
    st.warning("지난 날짜로 하는 연습 주문은 연습 계좌(.env 의 ORDER_BROKER=paper)에서만 보냅니다.")
    ready = False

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
    st.session_state[f"sent_{today}"] = lines            # 결과를 기억해 두고
    st.rerun()                                           # 화면을 처음부터 다시 그린다 (내 돈·판단이 새 값으로 바뀐다)
st.caption("버튼을 누르는 것이 승인입니다. 네 묶음이 모두 OK 일 때만 눌립니다.")

# ── 기록 ─────────────────────────────────────────────────────
st.subheader("기록")
STATUS = {"FILLED": "체결", "SUBMITTED": "접수·체결 미확인", "DECLINED": "승인 거절", "BLOCKED": "검문소에서 막힘",
          "FAILED": "실패", "UNKNOWN": "응답 없음"}
rows = ledger.orders()[::-1]                             # 장부의 주문 전부, 최근 것부터
if not rows:
    st.info("아직 장부에 주문 기록이 없습니다.")
else:
    st.dataframe(pd.DataFrame([{"날짜": r["date"], "종목": f"{r['name']}({r['symbol']})", "방향": SIDE[r["side"]], "수량": r["qty"],
                                "상태": STATUS.get(r["status"], r["status"]), "주문번호": r["order_no"] or "",
                                "체결 수량": r["fill_qty"], "체결가": settings.won(r["fill_price"]) if r["fill_qty"] else "",
                                "이유": " — ".join(t for t in (r["reason"], r["note"]) if t)}      # 주문한 이유 — 막히거나 실패한 까닭(메모)
                               for r in rows]), hide_index=True)
