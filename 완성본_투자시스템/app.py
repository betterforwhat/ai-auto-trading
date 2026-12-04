"""
app: 브라우저로 보는 내 매매 화면. 배운 순서대로 탭 여덟 개.

  한눈에       (마무리)        지금 내 전략(rule.py 의 사는 조건)을 통과한 종목 · 거의 다 온 종목 · 들고 있는 종목 (plan.py 그대로, 읽기만)
  데이터       (PART 2)        내 데이터: prices.sqlite · manifest.json · watchlist.csv 를 읽기만 한다
  전략         (PART 3 · 9)    지금 규칙(규칙틀 다섯 칸) · 내 전략 만들기
  과거 확인    (PART 4 · 6 · 9) 과거에 대 본 결과(experiment.py · backtest.py) · 모의로 돌려 보기(rehearsal.py) · 내 규칙으로 쓰기
  오늘의 주문  (PART 5 · 6 · 멀티) 내 돈 · 내 창구들 · 준비 상태 · 오늘의 판단 · 오늘의 주문
  매일 점검    (PART 7)        오늘의 점검표(daily_check.py 의 글, 읽기만) · 알림 설정(alerts.json) · 자산 곡선 · 기록 · 복기 노트
  AI           (PART 8)        AI 의 의견 (참고만)
  실험과 실전  (PART 9)        실험 기록 · 실전 스위치

계산은 여기서 새로 하지 않는다. plan.py 의 make_plan, broker.py, ledger.py, backtest.py, experiment.py, rehearsal.py,
daily_check.py, ai_opinion.py 가 낸 값을 받아 보여 주기만 한다.
왼쪽에서 날짜를 고르면 order.py 에 날짜를 붙였을 때처럼 "그날 아침 09:05" 라고 치고 연습한다.
주문은 guard.check 의 네 묶음이 다 OK 일 때만, [주문 보내기] 버튼을 눌러야(= 내 승인) order.py 의 execute 로 나간다.
왼쪽 '창구 고르기' 에서 창구를 고르면 화면 전체가 그 창구의 잔고와 그 창구의 장부로 바뀐다(.env 는 그대로, 화면에서만).
  처음에는 가상 · 모의 · 실전이 다 나온다 (연습 계좌 · 키움 모의 · 한국투자 모의 · 키움 실전 · 한국투자 실전. 키를 넣지 않은 창구는 '키 없음').
  목록을 내 것으로 정하려면 .env 에 BROKERS=paper,kiwoom,kiwoom_live 처럼 적는다.
창구 이름은 우리말로 보여 준다(broker.label): paper → 연습 계좌, kiwoom → 키움증권 (모의), kiwoom_live → 키움증권 (실전) … .env 에 적는 이름은 그대로.
'내 전략 만들기' 는 rule.py 를 바꾸지 않는다. [이 전략을 내 규칙으로 쓰기] 를 두 번 확인하면 my_rule.json 한 파일을 만든다
(rule.py 가 그 값을 읽는다. 지우면 기본 규칙으로 돌아간다).
[비상 정지] 버튼은 STOP 이라는 빈 파일을 만들고, [정지 풀기] 는 그 파일을 지운다. STOP 이 있는 동안에는 어떤 주문도 나가지 않는다.
왼쪽 스위치에서 '오늘' 을 고르면 날짜는 오늘, 시각은 지금, 창구는 왼쪽에서 고른 창구(처음에는 .env 의 ORDER_BROKER)로 같은 판단 · 같은 확인 네 묶음을 거쳐 주문한다.
('지난 날짜로 해 보기' 는 연습 계좌에서만 보낸다. '오늘' 은 연습 계좌와 증권사 모의 계좌로 보낸다.
 실전 창구(kiwoom_live · kis_live)로는 실전 스위치가 켜져 있고, 버튼 위의 확인 칸에 표시했을 때만 보낸다. 실제 돈이 움직인다.)
[연결 시험] 은 test_order.py 와 같은 일을 한다: 증권사 모의 계좌에서 1주를 사고 바로 판다. 장부는 건드리지 않는다.

실행  streamlit run app.py
"""
import datetime as dt
import json
import re
import sqlite3

import pandas as pd
import streamlit as st

import backtest
import ai_opinion
import brokers
import daily_check
import experiment
import guard
import notify
import order as O
import plan as P
import rehearsal
import rule as R
import settings
import test_order as T
from broker import LIVE, MENU, NAMES, get_broker, label, missing
from ledger import Ledger

st.set_page_config(page_title="내 매매 화면", layout="wide")
R.reload_my_rule()                                       # 터미널에서 my_rule.json 을 만들거나 지웠어도 화면이 따라간다

PRACTICE_NOTE = "연습 계좌 = 내 컴퓨터 안의 연습용 계좌입니다. 증권사와 연결되지 않습니다."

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


# ── 내 창구들: .env 의 BROKERS 창구마다 한 줄 (brokers.py 의 summarize 그대로. 조회만 하고 주문은 내지 않는다) ──
@st.cache_data(ttl=60, show_spinner="창구들에 묻는 중…")
def my_brokers(day: str) -> list[dict]:
    return brokers.summarize(as_of=day)                  # 연습 계좌는 고른 날 시가로, 증권사 창구는 지금 값으로


my_rows = my_brokers(None if live_day else today)
ROW = {r["name"]: r for r in my_rows}


def shown(name: str) -> str:
    """보여 주는 창구 이름 (broker.py 의 label). .env 에 적는 이름은 그대로다."""
    return label(name, ROW[name]["mock"] if name in ROW else None)


def show_my_brokers() -> None:
    """'내 창구들' 표. 왼쪽에서 고른 창구와 상관없이 전부 보여 준다. 증권사가 위, 연습 계좌가 맨 아래."""
    st.subheader("내 창구들")
    my_total = brokers.total(my_rows)
    st.dataframe(pd.DataFrame(
        [{"창구": shown(r["name"]), "설정에 적는 이름": r["name"],
          "주문 가능 현금": "" if r["error"] else settings.won(r["cash"]), "종목 수": "" if r["error"] else f"{r['count']}개",
          "주식 평가": "" if r["error"] else settings.won(r["stock"]), "합계": "" if r["error"] else settings.won(r["total"]),
          "상태": f"답 없음 · {r['error']}" if r["error"] else "OK"} for r in brokers.ordered(my_rows, key=lambda r: r["name"])]
        + [{"창구": "합계", "설정에 적는 이름": "", "주문 가능 현금": settings.won(my_total["cash"]), "종목 수": f"{my_total['count']}개",
            "주식 평가": settings.won(my_total["stock"]), "합계": settings.won(my_total["total"]),
            "상태": "" if my_total["answered"] == my_total["all"] else f"답한 {my_total['answered']}곳만 더함"}]), hide_index=True)
    st.caption(("창구 목록은 .env 의 BROKERS 줄 · " if settings.BROKERS else "BROKERS 가 없어 ORDER_BROKER 하나만 · ")
               + "조회만 합니다 (1분 동안 기억) · 위의 내 돈 세 칸과 아래 주문은 왼쪽에서 고른 창구입니다"
               + (f" · {PRACTICE_NOTE}" if any(r["name"] in ("paper", "paper2") for r in my_rows) else ""))


# ── 왼쪽: 창구 고르기 (이 화면에서만 바뀐다. .env 는 고치지 않는다) ─────────
# BROKERS 를 적지 않았으면 가상 → 모의 → 실전 순서로 다 나온다 (broker.py 창구 표의 MENU). 키를 넣지 않은 창구에는 '키 없음' 을 붙인다.
# BROKERS 를 적었으면 그 창구들만, 증권사가 위 · 연습 계좌가 맨 아래로 나온다.
choices = brokers.ordered([n for n in brokers.names() if n in NAMES]) if settings.BROKERS else list(MENU)
if settings.ORDER_BROKER not in choices:
    choices.append(settings.ORDER_BROKER)
chosen = st.sidebar.selectbox("창구 고르기", choices, index=choices.index(settings.ORDER_BROKER),
                              format_func=lambda n: shown(n) + (" · 키 없음" if n in NAMES and missing(n) else
                                                                " · 답 없음" if ROW.get(n, {}).get("error") else ""))
not_made = [n for n in brokers.names() if n not in NAMES]
st.sidebar.caption(f"가상 · 모의 · 실전 가운데 고릅니다. 고른 창구는 이 화면에서만 바뀝니다. .env 는 그대로이고, 터미널의 run_daily.py 는 "
                   f"ORDER_BROKER({settings.ORDER_BROKER} = {label(settings.ORDER_BROKER)})나 --all 을 따릅니다."
                   + ("" if settings.BROKERS else " 목록을 바꾸려면 .env 의 BROKERS 에 창구 이름을 쉼표로 적습니다.")
                   + (f" BROKERS 의 {', '.join(label(n) for n in not_made)} 는 아직 만들지 않은 창구라 고를 수 없습니다." if not_made else ""))

# ── 재료: 고른 창구 · 그 창구의 장부 · 오늘의 계획 (전부 기존 파일이 계산한다) ──────
ledger = Ledger(brokers.ledger_path(chosen))             # 창구마다 장부가 하나다: paper 는 out/ledger.sqlite, 나머지는 out/ledger_창구이름.sqlite
broker, plan, broken = None, None, ""
try:
    broker = get_broker(chosen, as_of=None if live_day else today)   # 오늘이면 order.py 를 날짜 없이 돌릴 때와 같은 창구
    plan = P.make_plan(today, broker, ledger)
    cash = broker.cash()
    stock = sum(qty * broker.price(code) for code, qty in broker.positions().items())   # broker.py 맨 아래 출력과 같은 식
except (Exception, SystemExit) as e:                     # 창구가 답을 못 하거나 고른 날짜 이전의 일봉이 없을 때: 화면은 살리고 이유 한 줄
    broken = str(e)
if plan:
    st.sidebar.caption(f"오늘 {now:%Y-%m-%d %H:%M} 지금 · 판단에 쓴 마지막 일봉 {plan['signal_date']}" if live_day
                   else f"{now:%Y-%m-%d %H:%M} 라고 치는 연습 · 판단에 쓴 마지막 일봉 {plan['signal_date']}")

# ── 왼쪽: 되짚어 볼 장부 고르기 ('매일 점검' 탭의 자산 곡선 · 기록 · 복기 노트에만 쓴다) ─────
BOOKS = {"실제 장부": brokers.ledger_path(chosen), "리허설 장부": settings.OUT / "rehearsal" / "ledger.sqlite"}
book = st.sidebar.radio("되짚어 볼 장부", list(BOOKS), captions=[str(path.relative_to(settings.ROOT)) for path in BOOKS.values()])
st.sidebar.caption("고른 장부는 '매일 점검' 탭의 자산 곡선 · 기록 · 복기 노트에만 씁니다. 내 돈 · 오늘의 판단 · 오늘의 주문은 언제나 실제 장부입니다.")

# ── 맨 위: 창구 이름 (실전 창구면 빨간 '실전' 표시를 먼저) — 어느 탭에서나 보인다 ──────────────
if broker is not None and not broker.is_mock:
    switch = (f"실전 스위치 켬 · 한 건 한도 {settings.LIVE_MAX_ORDER_KRW:,}원 · 하루 손실 한도 {settings.LIVE_MAX_DAILY_LOSS_KRW:,}원"
              if settings.LIVE_READY else "실전 스위치 꺼짐 → 주문은 검문소 ② 에서 막힙니다")
    test = " (가짜 실전은 시험용 창구라 실제 돈은 움직이지 않습니다. .env 에는 fakelive)" if getattr(broker, "local", False) else ""
    if getattr(broker, "read_only", False):             # kb: 실제 계좌, 조회만
        switch = "이 창구는 조회만 합니다. 주문 코드가 없어 주문 칸은 잠깁니다"
    if broker.name in LIVE:                              # kiwoom_live · kis_live: 실제 계좌로 주문이 나가는 창구
        test = " · 실제 돈이 움직이는 계좌입니다"
    st.error(f"## 실전\n창구 {shown(chosen)} · {switch}{test}")
WEEK = "월화수목금토일"
if live_day:                                             # 맨 위: 지금 어느 쪽인지 (창구 이름은 아래 제목이 말한다) — 어느 탭에서나 보인다
    st.warning(f"### 오늘 · {now:%Y-%m-%d} ({WEEK[now.weekday()]}) {now:%H:%M}")
else:
    st.info(f"### 지난 날짜로 해 보기 · {now:%Y-%m-%d %H:%M} 라고 치고")
st.title(f"창구: {shown(chosen)}")
if chosen in ("paper", "paper2"):
    st.caption(PRACTICE_NOTE)
NO_KEY = missing(chosen) if broken and chosen in NAMES else []   # 키를 아직 넣지 않은 창구를 골랐을 때: 오류가 아니라 할 일을 알려 준다


def say_broken(what: str = "이 창구의 화면", again: bool = False) -> None:
    """창구를 열지 못한 이유 한 줄. 키가 없어서라면 채울 줄의 이름을 말한다 (값은 보여 주지 않는다).
    again: 탭 안에서 한 번 더 말할 때. 키 안내는 화면 맨 위에 이미 있으므로 한 줄로 줄인다."""
    if NO_KEY and again:
        st.caption(f"{shown(chosen)} 창구의 키가 아직 없어 {what}을 그리지 않았습니다. 화면 맨 위의 안내대로 .env 를 채우면 열립니다.")
    elif NO_KEY:
        st.warning(f"{shown(chosen)} 창구는 아직 키를 넣지 않았습니다. .env 에 {' · '.join(NO_KEY)} 을(를) 채우고 화면을 다시 띄우면 열립니다. "
                   f"키는 내 손으로 직접 붙여 넣고, 넣은 뒤에는 터미널에서 python doctor.py 로 확인합니다. (왼쪽에서 다른 창구를 고르면 그 창구로 돌아갑니다.)")
    else:
        st.error(f"창구 {shown(chosen)} 이(가) 답하지 않아 {what}을 그리지 못했습니다: {broken}")


if broken:
    say_broken()

TABS = ["한눈에", "데이터", "전략", "과거 확인", "오늘의 주문", "매일 점검", "AI", "실험과 실전"]
t_view, t_data, t_rule, t_past, t_order, t_check, t_ai, t_exp = st.tabs(TABS, default="한눈에")
prices = R.load_prices()
names = R.load_watchlist()
SIDE = {"BUY": "매수", "SELL": "매도"}


@st.cache_data(show_spinner="AI 의 의견을 계산하는 중…")
def ai_opinions(day: str) -> dict:
    return ai_opinion.opinions(day)                      # 계산은 ai_opinion.py 가 한다 (predict.py 의 특징 · 로지스틱 회귀 그대로)


ops = ai_opinions(today)

# ════════════════════════════════════════════════════════════════
# 한눈에 탭 — 지금 내 전략을 통과한 종목 (마무리). 판단은 plan.make_plan(= rule.decide) 그대로, 읽기만 한다
# ════════════════════════════════════════════════════════════════
with t_view:
    st.caption("마무리에서 만든 것 · 한눈에 (rule.py 의 사는 조건 · plan.py 의 판단 그대로. 이 탭은 읽기만 합니다)")
    if broken:
        say_broken("한눈에 칸", again=True)
    else:
        n, stop_drop = R.RULE["entry_days"], R.RULE["stop_drop"]
        seen = prices[prices["date"] < today]            # plan.py 와 같은 일봉 (고른 날 앞까지)
        age = (day - dt.date.fromisoformat(plan["signal_date"])).days
        st.markdown(f"### 기준: 일봉 {plan['signal_date']} 까지 ({age}일 전)")
        st.caption(f"{today} 아침이라고 치고, {plan['signal_date']} 종가까지로 판단합니다 · 규칙 {R.RULE['name']} "
                   f"(돌파 {n}일 · 손절 -{stop_drop:.0%}{' · 거래량 조건 켬' if R.RULE.get('volume_confirm') else ''})")
        if age > settings.MAX_DATA_AGE_DAYS:
            st.warning(f"일봉이 {age}일 전 것입니다(기한 {settings.MAX_DATA_AGE_DAYS}일). 일봉을 새로 받으세요: 터미널에서 python collect2.py")
        passed, near, held_rows = [], [], []
        for it in plan["items"]:
            g = seen[seen["symbol"] == it["symbol"]].reset_index(drop=True)
            close = it["last_close"]
            if it["holding"]:
                qty, avg = daily_check.holding(ledger, it["symbol"])
                px = broker.price(it["symbol"])
                entry = ledger.entry_date(it["symbol"])
                after = g[g["date"] >= entry]["close"] if entry else g["close"].iloc[0:0]
                if after.empty:
                    line = "산 뒤 종가가 아직 없습니다"
                else:
                    peak = after.max()
                    line = (f"산 뒤 최고 {peak:,.0f} → 파는 기준 {peak * (1 - stop_drop):,.0f} · 지금 종가 {close:,.0f} 는 "
                            f"최고 대비 {close / peak - 1:+.1%} (기준까지 {close / peak - 1 + stop_drop:.1%}p 남음)")
                held_rows.append({"종목": f"{it['name']}({it['symbol']})", "수량": f"{qty}주", "산 값": settings.won(avg),
                                  "지금 값": settings.won(px), "손익": f"{qty * (px - avg):+,.0f}원 ({px / avg - 1:+.2%})",
                                  "파는 기준까지": line, "오늘의 판단": it["reason"]})
                continue
            if len(g) < n + 1:
                near.append((9.9, {"종목": f"{it['name']}({it['symbol']})", "기준(직전 최고가)": "-", "마지막 종가": settings.won(close),
                                   "기준까지": "-", "이유": it["reason"]}))
                continue
            high_n = g["high"].iloc[-(n + 1):-1].max()   # rule.signal 과 같은 기준: 오늘을 뺀 직전 n거래일 고가 최댓값
            op = ops.get(it["symbol"])                   # AI 의 의견 (ai_opinion 그대로). 통과 여부는 바꾸지 않는다
            ai = (f"{op['word']} · {'참고함' if op['usable'] else '참고하지 않음'}" if op else "일봉이 모자라 의견 없음")
            if it["action"] == R.BUY:
                passed.append({"종목": f"{it['name']}({it['symbol']})", "마지막 종가": settings.won(close),
                               f"직전 {n}일 최고가": settings.won(high_n), "넘은 폭": f"{close / high_n - 1:+.1%} ({close - high_n:+,.0f}원)",
                               "AI 의 의견": ai})
            else:
                gap = high_n / close - 1                 # 기준까지 몇 % 더 올라야 하나 (0 이하 = 값은 넘었지만 다른 조건이 모자람)
                near.append((gap, {"종목": f"{it['name']}({it['symbol']})", "기준(직전 최고가)": settings.won(high_n),
                                   "마지막 종가": settings.won(close),
                                   "기준까지": (f"{gap:+.1%} ({high_n - close:,.0f}원 더)" if gap > 0 else "값은 넘음 · 거래량 조건이 모자람"),
                                   "AI 의 의견": ai}))
        near.sort(key=lambda x: x[0])
        top = st.container(horizontal=True)
        top.metric("지켜보는 종목", f"{len(plan['items'])}개", border=True, width="content")
        top.metric("오늘 통과한 종목", f"{len(passed)}개", border=True, width="content")
        top.metric("들고 있는 종목", f"{len(held_rows)}개", border=True, width="content")
        top.metric("오늘 낸 주문", f"{len(ledger.orders(today))}건", border=True, width="content")
        st.subheader("통과한 종목")
        if passed:
            st.dataframe(pd.DataFrame(passed), hide_index=True)
        else:
            st.info("오늘 사는 조건을 넘은 종목이 없습니다. 신호가 없는 날이 더 많습니다.")
        st.caption("통과 = 지금 규칙의 사는 조건을 마지막 종가로 넘었다는 뜻입니다. 조건을 넘었다는 뜻이고, 사라는 뜻이 아닙니다.")
        st.subheader("거의 다 온 종목")
        if near:
            st.dataframe(pd.DataFrame([r for _, r in near]), hide_index=True)
            st.caption("아직 사는 조건을 넘지 못한 종목을 기준에 가까운 순서로 보여 줍니다.")
        else:
            st.info("들고 있지 않은 종목 가운데 기다리는 종목이 없습니다.")
        st.caption("AI 의 의견은 참고만 합니다. 통과는 규칙이 정합니다. (시험 정확도가 기준선을 넘지 못한 의견은 '참고하지 않음')")
        st.subheader("들고 있는 종목")
        if held_rows:
            st.dataframe(pd.DataFrame(held_rows), hide_index=True)
        else:
            st.info("들고 있는 종목이 없습니다.")
        st.caption(f"종목은 watchlist.csv 의 {len(names)}개입니다. 연습용 예시이며 권하는 종목이 아닙니다. "
                   "종목을 늘리려면 watchlist.csv 에 줄을 더하고 터미널에서 python collect2.py 로 일봉을 받습니다(증권사 키 필요). "
                   f"창구는 왼쪽에서 고른 {shown(chosen)} 입니다.")

# ════════════════════════════════════════════════════════════════
# 데이터 탭 — 내 데이터 (PART 2). prices.sqlite · manifest.json 을 읽기만 한다. 새로 받는 것은 터미널의 collect2.py
# ════════════════════════════════════════════════════════════════
@st.cache_data(show_spinner=False)
def data_status(db_mtime: float, manifest_mtime: float) -> dict:
    con = sqlite3.connect(f"file:{settings.PRICES_DB}?mode=ro", uri=True)      # 읽기 전용으로 연다
    df = pd.read_sql("SELECT symbol, date, open, high, low, close, volume FROM prices ORDER BY symbol, date", con)
    con.close()
    path = settings.ROOT / "manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
    market_days = sorted(df["date"].unique())            # 어느 종목이든 일봉이 있는 날 = 장이 열린 날로 본다
    rows, problems = [], []
    for code, name in names.items():
        g = df[df["symbol"] == code]
        m = (manifest or {}).get("symbols", {}).get(code, {})
        if g.empty:
            rows.append({"종목": name, "코드": code, "첫날": "", "마지막 날": "", "며칠 치": 0, "받을 때 점검": m.get("status", "-")})
            problems.append(f"{name}({code}): 일봉이 없습니다")
            continue
        first, last = g["date"].iloc[0], g["date"].iloc[-1]
        have = set(g["date"])
        missing = [d for d in market_days if first <= d <= last and d not in have]
        if missing:
            problems.append(f"{name}: 빠진 날 {len(missing)}일 ({', '.join(missing[:3])}{' …' if len(missing) > 3 else ''})")
        bad = {
            "빈 값": g[["open", "high", "low", "close", "volume"]].isna().any(axis=1),
            "0 이하 가격": (g[["open", "high", "low", "close"]] <= 0).any(axis=1),
            "고가 · 저가가 어긋남": (g["low"] > g[["open", "close"]].min(axis=1)) | (g["high"] < g[["open", "close"]].max(axis=1)),
            "거래량 0": g["volume"] <= 0,
        }
        for what, mask in bad.items():
            if mask.any():
                days = g.loc[mask, "date"].tolist()
                problems.append(f"{name}: {what} {len(days)}일 ({', '.join(days[:3])}{' …' if len(days) > 3 else ''})")
        rows.append({"종목": name, "코드": code, "첫날": first, "마지막 날": last, "며칠 치": len(g), "받을 때 점검": m.get("status", "-")})
    return {"rows": rows, "problems": problems, "first": df["date"].min(), "last": df["date"].max(), "count": len(df),
            "manifest": manifest, "extra": sorted(set(df["symbol"]) - set(names))}


with t_data:
    st.caption("PART 2 에서 만든 것 · 일봉 모으기 (collect2.py → prices.sqlite · manifest.json)")
    st.subheader("내 데이터")
    mpath = settings.ROOT / "manifest.json"
    ds = data_status(settings.PRICES_DB.stat().st_mtime, mpath.stat().st_mtime if mpath.exists() else 0)
    st.markdown(f"**종목 {len(names)}개** ({', '.join(f'{n}({c})' for c, n in names.items())}) · "
                f"**일봉 {ds['first']} ~ {ds['last']}** · 모두 {ds['count']:,}행 · "
                f"오늘({dt.date.today()}) 기준 마지막 일봉은 {(dt.date.today() - dt.date.fromisoformat(ds['last'])).days}일 전")
    st.caption(f"왼쪽에서 고른 연습 날짜({today})의 판단은 그날 앞의 일봉만 씁니다.")
    st.dataframe(pd.DataFrame(ds["rows"]), hide_index=True)
    if ds["problems"]:
        st.warning("빠진 날 · 이상한 값: " + " / ".join(ds["problems"]))
    else:
        st.success("빠진 날 · 이상한 값 없음 (종목마다 같은 날들이 다 있고, 빈 값 · 0 이하 가격 · 고가 · 저가 어긋남 · 거래량 0 이 없습니다)")
    if ds["extra"]:
        st.caption(f"watchlist.csv 에 없는 종목의 일봉도 있습니다: {', '.join(ds['extra'])}")
    man = ds["manifest"]
    if man:
        same = man.get("sqlite_rows") == ds["count"]
        st.markdown(f"마지막으로 받은 때 **{man['collected_at'].replace('T', ' ')}** · 받은 곳 **{man['source']}** · "
                    f"요청한 기간 {man['requested'][0]} ~ {man['requested'][1]}  \n"
                    f"{':green-badge[OK]' if same else ':orange-badge[확인]'} manifest.json 의 행 수 {man.get('sqlite_rows', 0):,} "
                    f"{'=' if same else '≠'} 지금 prices.sqlite {ds['count']:,}행 · 파일 지문 {man.get('csv_sha256', '-')}")
    else:
        st.info("manifest.json 이 없습니다. 터미널에서 python collect2.py 를 돌리면 생깁니다.")
    st.caption("이 칸은 prices.sqlite 와 manifest.json 을 읽기만 합니다. 새로 받는 것은 터미널에서 python collect2.py 입니다. "
               "모든 종목에 없는 날(휴장일)은 빠진 날로 세지 않습니다.")

# ════════════════════════════════════════════════════════════════
# 전략 탭 — 지금 규칙 (PART 3) · 내 전략 만들기 (마무리). 계산은 experiment.py · backtest.py 그대로
# ════════════════════════════════════════════════════════════════
KNOB_KEYS = ("entry_days", "stop_drop", "volume_confirm")       # rule.py 의 RULE 이 받는 칸 (experiment.py 의 KNOBS 와 같은 이름)


def rule_rows(rule: dict) -> list[dict]:
    """규칙틀 다섯 칸으로 (PART 3 의 규칙틀.md)"""
    n = rule["entry_days"]
    return [
        {"칸": "① 대상", "지금 규칙": ", ".join(f"{v}({k})" for k, v in names.items()), "코드에서": "watchlist.csv"},
        {"칸": "② 사는 조건", "지금 규칙": f"종가 > 오늘을 뺀 직전 {n}거래일의 고가 중 최댓값"
                                      + (" · 그리고 거래량 > 직전 평균 거래량" if rule.get("volume_confirm") else ""), "코드에서": "rule.signal"},
        {"칸": "③ 크기", "지금 규칙": f"한 칸 {settings.SEED // len(names):,}원으로 살 수 있는 만큼 · 한 건 한도 {settings.MAX_ORDER_KRW:,}원",
         "코드에서": "rule.position_size"},
        {"칸": "④ 파는 조건", "지금 규칙": f"산 뒤 가장 높았던 종가에서 {rule['stop_drop']:.0%} 이상 내려오면 전부 판다", "코드에서": "rule.should_stop"},
        {"칸": "⑤ 검산", "지금 규칙": "판단일 < 체결일 · 장부로 다시 계산한 자산 = 백테스트 자산", "코드에서": "backtest.verify"},
    ]


def safe_name(name: str) -> str:
    return re.sub(r"[^0-9A-Za-z가-힣_-]+", "_", name).strip("_") or "내전략"


def knob_text(keys, rule) -> str:
    return " · ".join(experiment.fmt_value(k, rule[k]) for k in keys)


with t_rule:
    st.caption("PART 3 에서 만든 것 · 규칙틀 다섯 칸 (rule.py)  ·  PART 9 · 내 조건 (volume_confirm)  ·  마무리 · 내 전략 만들기")
    st.subheader("지금 규칙")
    my = R.load_my_rule()
    st.markdown(f"**{R.RULE['name']}** · " + (f"my_rule.json 의 내 규칙 ({my.get('applied_at', '')} 에 화면에서 적용)" if my
                                              else "rule.py 의 기본 규칙"))
    st.table(pd.DataFrame(rule_rows(R.RULE)).set_index("칸"))
    if my:
        if st.button("기본 규칙으로 되돌리기", help="my_rule.json 을 지웁니다. rule.py 의 기본 규칙(20일 · 10% · 거래량 조건 꺼짐)으로 돌아갑니다."):
            R.reset_my_rule()
            st.session_state.pop("my_strategy", None)
            st.session_state.pop("mock", None)
            st.rerun()
        st.caption("되돌리면 my_rule.json 이 지워지고 rule.py 의 기본 규칙으로 돌아갑니다. 터미널에서 my_rule.json 을 지워도 같습니다.")

    st.subheader("내 전략 만들기")
    st.caption("규칙틀의 ② 사는 조건과 ④ 파는 조건을 내 숫자로 채우고 과거에 대 봅니다. ① 대상(watchlist.csv)과 ③ 크기(settings.py)는 여기서 바꾸지 않습니다. "
               "이 칸은 지금 규칙(rule.py)을 바꾸지 않습니다.")
    with st.form("strategy"):
        s_name = st.text_input("전략 이름", value="내 전략 1", max_chars=30)
        c1, c2 = st.columns(2)
        s_days = c1.number_input("② 언제 사나: 며칠 최고가를 넘으면 (돌파 기준일)", min_value=2, max_value=250,
                                 value=int(R.RULE["entry_days"]), step=1)
        s_stop = c2.number_input("④ 언제 파나: 산 뒤 최고 종가에서 몇 % 빠지면 (손절 폭)", min_value=1, max_value=50,
                                 value=int(round(R.RULE["stop_drop"] * 100)), step=1)
        s_vol = st.checkbox("거래량 조건: 돌파한 날 거래량이 직전 평균 거래량보다 많을 때만 산다",
                            value=bool(R.RULE.get("volume_confirm")))
        s_hyp = st.text_input("가설 한 줄 · 왜 달라질 것으로 보나", placeholder="예: -10% 는 잠깐 흔들려도 팔리는 폭이다. 넓히면 헛손절이 줄 것이다.")
        s_exp = st.text_input("예상 한 줄 · 돌리기 전에 적는다", placeholder="예: 거래 횟수는 줄고, 최대 낙폭은 더 깊어진다.")
        go = st.form_submit_button("과거에 대 보기", type="primary")
    if go:
        mine = dict(R.RULE) | {"name": s_name.strip() or "내 전략", "entry_days": int(s_days), "stop_drop": int(s_stop) / 100,
                               "volume_confirm": int(s_vol)}
        if not (s_hyp.strip() and s_exp.strip()):
            st.warning("가설과 예상을 먼저 적으세요. 예상은 결과를 보기 전에 적어야 의미가 있습니다. (돌리지 않았습니다)")
        else:
            changed = [k for k in KNOB_KEYS if mine[k] != R.RULE.get(k, 0)]
            base_rule = dict(R.RULE)
            out = {}
            with st.spinner("과거에 대 보는 중… (experiment.py · backtest.py)"):
                for start in (None, "2025-06-30"):
                    base = experiment.run_case(prices, names, base_rule, None, start)
                    var = experiment.run_case(prices, names, mine, None, start) if changed else base
                    out[start or "all"] = (base, var)
            nos = []
            if changed:                                   # 바꾼 칸이 있을 때만 실험 기록에 남긴다 (두 줄: 전체 기간 · 2025-06-30 ~)
                what = " · ".join(f"{experiment.KNOBS[k][0]}({k})" for k in changed)
                for start, (base, var) in out.items():
                    row = experiment.record(f"[{mine['name']}] {s_hyp.strip()}", what, knob_text(changed, base_rule),
                                            knob_text(changed, mine), s_exp.strip(), base, var,
                                            "전체 기간" if start == "all" else f"{start} ~")
                    nos.append(row["번호"])
            st.session_state["my_strategy"] = {"rule": mine, "base_rule": base_rule, "changed": changed, "hyp": s_hyp.strip(),
                                            "exp": s_exp.strip(), "nos": nos,
                                            "out": {k: tuple({x: c[x] for x in ("total", "mdd", "hold", "trades", "ok")}
                                                             | {"final": c["res"].equity["rule"].iloc[-1],
                                                                "hold_final": c["res"].equity["hold"].iloc[-1],
                                                                "equity": c["res"].equity} for c in v) for k, v in out.items()}}
            st.session_state.pop("mock", None)            # 전략이 바뀌면 앞서 돌린 모의 결과는 지운다
            st.session_state.pop("confirm_apply", None)
    s = st.session_state.get("my_strategy")
    if s:
        base, var = s["out"]["all"]
        if len(s["changed"]) >= 2:
            st.warning(f"{len(s['changed'])}가지를 같이 바꿨습니다 ({' · '.join(experiment.KNOBS[k][0] for k in s['changed'])}). "
                       "결과가 달라져도 무엇 때문인지 알 수 없습니다. 한 번에 하나만 바꾸면 이유를 알 수 있습니다.")
        elif not s["changed"]:
            st.info("지금 규칙과 같은 값입니다. 바꾼 칸이 없어 실험 기록에는 남기지 않았습니다.")
        st.markdown(f"**{s['rule']['name']}** · 총수익률 {var['total']:+.1%} (지금 규칙 {base['total']:+.1%}) · "
                    f"최대 낙폭 {var['mdd']:.1%} · 거래 {var['trades']}건 → 자세한 표와 모의로 돌려 보기는 **'과거 확인'** 탭에 있습니다")

# ════════════════════════════════════════════════════════════════
# 과거 확인 탭 — 과거에 대 본 결과 (PART 4 · 9) · 모의로 돌려 보기 (PART 6 의 rehearsal) · 내 규칙으로 쓰기
# ════════════════════════════════════════════════════════════════
with t_past:
    st.caption("PART 4 에서 만든 것 · 과거에 대 보기 (backtest.py)  ·  PART 6 · 리허설 (rehearsal.py)  ·  PART 9 · 실험 (experiment.py)")
    s = st.session_state.get("my_strategy")
    st.subheader("과거에 대 본 결과" + (f" · {s['rule']['name']}" if s else ""))
    if not s:
        st.info("먼저 '전략' 탭의 '내 전략 만들기' 를 채우고 [과거에 대 보기] 를 누르세요.")
    else:
        base, var = s["out"]["all"]
        if len(s["changed"]) >= 2:
            st.warning(f"{len(s['changed'])}가지를 같이 바꿨습니다 ({' · '.join(experiment.KNOBS[k][0] for k in s['changed'])}). "
                       "결과가 달라져도 무엇 때문인지 알 수 없습니다.")
        mine_txt = knob_text(KNOB_KEYS, s["rule"])
        base_txt = knob_text(KNOB_KEYS, s["base_rule"])
        st.markdown(f"내 전략 **{mine_txt}** · 지금 규칙 {base_txt}  \n가설 · {s['hyp']}  \n예상 · {s['exp']}")
        eq0 = base["equity"]
        st.table(pd.DataFrame({
            "내 전략": [settings.won(var["final"]), f"{var['total']:+.1%}", f"{var['mdd']:.1%}", f"{var['trades']}건", "OK" if var["ok"] else "FAIL"],
            "지금 규칙": [settings.won(base["final"]), f"{base['total']:+.1%}", f"{base['mdd']:.1%}", f"{base['trades']}건", "OK" if base["ok"] else "FAIL"],
            "그냥 보유": [settings.won(base["hold_final"]), f"{base['hold']:+.1%}", "", "", ""],
        }, index=["최종 자산", "총수익률", "최대 낙폭", "거래 횟수", "검산"]))
        st.caption(f"전체 기간 {eq0['date'].iloc[0]} ~ {eq0['date'].iloc[-1]} · 시작 자금 {settings.won(settings.SEED)} · 같은 종목 · 같은 비용 · "
                   "계산은 experiment.py 의 run_case(= backtest.py 의 run · stats · verify) 그대로")
        curve = pd.DataFrame({"내 전략": var["equity"].set_index("date")["rule"], "지금 규칙": eq0.set_index("date")["rule"],
                              "그냥 보유": eq0.set_index("date")["hold"]})
        curve.index = pd.to_datetime(curve.index)
        st.line_chart(curve, color=["#7CD992", "#A9B4FF", "#E0B23C"], height=260)
        b2, v2 = s["out"]["2025-06-30"]
        st.markdown(f"**다른 기간 (2025-06-30 부터)** · 총수익률 지금 규칙 {b2['total']:+.1%} → 내 전략 {v2['total']:+.1%} · "
                    f"최대 낙폭 {b2['mdd']:.1%} → {v2['mdd']:.1%} · 거래 {b2['trades']} → {v2['trades']}건 · "
                    f"그냥 보유 {b2['hold']:+.1%} · 검산 {'OK' if b2['ok'] and v2['ok'] else 'FAIL'}")
        st.caption((f"실험 기록 {' · '.join(map(str, s['nos']))}번 줄로 남겼습니다 ('실험과 실전' 탭). " if s["nos"] else "")
                   + "지금 규칙(rule.py)은 바뀌지 않았습니다. 과거 성과는 미래 수익을 보장하지 않습니다.")

    # ── 모의로 돌려 보기: rehearsal.py 를 그 전략 값으로 (연습 계좌에서 지난 120거래일을 하루씩) ──
    st.subheader("모의로 돌려 보기")
    if not s:
        st.info("내 전략을 과거에 대 본 뒤에 돌릴 수 있습니다.")
    else:
        work = settings.OUT / f"rehearsal_{safe_name(s['rule']['name'])}"
        st.caption(f"방금 적은 전략({s['rule']['name']})으로 연습 계좌에서 지난 120거래일을 하루씩 살아 봅니다. "
                   f"계획 → 검문소 → 주문 → 장부를 날마다 돌립니다. 장부는 {work.relative_to(settings.ROOT)}/ 에 따로 씁니다.")
        if st.button("모의로 돌려 보기", type="primary"):
            start = sorted(prices["date"].unique())[-120]
            with st.spinner("하루씩 돌리는 중… (rehearsal.py)"):
                days, rb, rl, blocked, equity = rehearsal.run(start, prices, names, quiet=True, rule=s["rule"], work=work)
                final = equity[-1][1]
                checks, bt = rehearsal.verify(start, prices, names, rb, rl, final, rule=s["rule"])
            st.session_state["mock"] = {"name": s["rule"]["name"], "days": days, "orders": len(rl.orders()), "fills": len(rl.fills()),
                                        "blocked": blocked, "final": final, "equity": equity, "checks": checks,
                                        "hold": bt.equity.set_index("date")["hold"], "bt_trades": len(bt.trades),
                                        "bt_final": bt.equity["rule"].iloc[-1]}
            st.session_state.pop("confirm_apply", None)
        m = st.session_state.get("mock")
        if m:
            hold_last = float(m["hold"].iloc[-1])
            st.markdown(f"**{m['days'][0]} ~ {m['days'][-1]} ({len(m['days'])}거래일)** · 주문 {m['orders']}건 "
                        f"(체결 {m['fills']} · 막힘 {len(m['blocked'])}) · 마지막 자산 **{settings.won(m['final'])}** "
                        f"({m['final'] / settings.SEED - 1:+.1%}) · 그냥 보유 {settings.won(hold_last)} ({hold_last / settings.SEED - 1:+.1%})")
            for d, nm, side, why in m["blocked"]:
                st.text(f"막힌 주문  {d} {nm} {SIDE.get(side, side)}  {why}")
            ok = all(c[1] for c in m["checks"])
            st.markdown(f"{':green-badge[OK]' if ok else ':red-badge[FAIL]'} 검산 · 백테스트와 주문 {m['checks'][0][2]} · "
                        f"마지막 자산 {m['checks'][1][2]} · 장부 = 잔고 {'OK' if m['checks'][2][1] else 'FAIL'}")
            mc = pd.DataFrame({"모의로 돌린 자산": pd.Series(dict(m["equity"]))})
            mc["그냥 보유"] = m["hold"].reindex(mc.index)
            mc.index = pd.to_datetime(mc.index)
            st.line_chart(mc, color=["#7CD992", "#E0B23C"], height=240)
            st.caption("계산은 rehearsal.py 의 run · verify (plan → guard → order → 장부) 그대로. 실제 장부와 지금 규칙은 건드리지 않았습니다.")

            # ── 이 전략을 내 규칙으로 쓰기 (두 번 확인. 실전 스위치가 켜져 있으면 잠김) ──
            live_on = settings.LIVE_TRADING or settings.LIVE_READY
            same_rule = all(s["rule"][k] == R.RULE.get(k, 0) for k in KNOB_KEYS)          # 이름만 다르면 바꿀 것이 없다
            if st.button("이 전략을 내 규칙으로 쓰기", disabled=live_on or same_rule):
                st.session_state["confirm_apply"] = True
            if live_on:
                st.caption("실전 스위치가 켜져 있어 잠겼습니다. 실전 중에는 화면에서 규칙을 바꾸지 않습니다. .env 의 LIVE_TRADING 줄을 지운 뒤에 씁니다.")
            elif same_rule:
                st.caption("지금 규칙과 같아 바꿀 것이 없습니다.")
            if st.session_state.get("confirm_apply") and not live_on and not same_rule:
                with st.container(border=True):
                    st.markdown("**무엇이 어떻게 바뀌나** (아직 바뀌지 않았습니다)")
                    cur = dict(R.RULE)
                    st.table(pd.DataFrame([
                        {"칸": "이름", "지금": cur["name"], "바꾼 뒤": s["rule"]["name"]},
                        {"칸": "② 돌파 기준일", "지금": f"{cur['entry_days']}일", "바꾼 뒤": f"{s['rule']['entry_days']}일"},
                        {"칸": "④ 손절 폭", "지금": f"{cur['stop_drop']:.0%}", "바꾼 뒤": f"{s['rule']['stop_drop']:.0%}"},
                        {"칸": "거래량 조건", "지금": "켬" if cur.get("volume_confirm") else "꺼짐", "바꾼 뒤": "켬" if s["rule"]["volume_confirm"] else "꺼짐"},
                    ]).set_index("칸"))
                    st.markdown("- rule.py 는 고치지 않고 **my_rule.json** 한 파일을 만듭니다\n"
                                "- 그 뒤로 python rule.py · backtest.py · plan.py · run_daily.py · 점검표 · 이 화면의 오늘의 판단이 이 규칙을 씁니다\n"
                                "- 되돌리려면 my_rule.json 을 지우거나 '전략' 탭의 [기본 규칙으로 되돌리기] 를 누릅니다")
                    yes, no = st.columns(2)
                    if yes.button("네, 내 규칙으로 씁니다", type="primary"):
                        R.save_my_rule(s["rule"], {"applied_at": dt.datetime.now().strftime("%Y-%m-%d %H:%M"), "from": "화면 · 내 전략 만들기",
                                                   "hypothesis": s["hyp"], "expect": s["exp"]})
                        for k in ("confirm_apply", "my_strategy", "mock"):
                            st.session_state.pop(k, None)
                        st.session_state["applied"] = f"'{R.RULE['name']}' 를 내 규칙으로 썼습니다 (my_rule.json). '전략' 탭의 지금 규칙과 '오늘의 주문' 탭의 판단이 바뀌었습니다."
                        st.rerun()
                    if no.button("그만두기"):
                        st.session_state.pop("confirm_apply", None)
                        st.rerun()
    if st.session_state.get("applied"):
        st.success(st.session_state["applied"])

# ════════════════════════════════════════════════════════════════
# 오늘의 주문 탭 — 내 돈 · 내 창구들 · 준비 상태 · 오늘의 판단 · 오늘의 주문 (PART 5 · 6 · 멀티)
# ════════════════════════════════════════════════════════════════
with t_order:
    st.caption("PART 5 에서 만든 것 · 주문 화면  ·  PART 6 · 준비 상태 · 한도 · 비상 정지  ·  멀티 · 내 창구들 · 창구 고르기")
    if broken:
        say_broken("주문 칸", again=True)
        show_my_brokers()
    else:
        # ── 내 돈 세 칸 ──
        money = st.container(horizontal=True)            # 세 칸을 옆으로. 창이 좁으면 다음 줄로 넘어가 숫자가 잘리지 않는다
        money.metric("현금", settings.won(cash), border=True, width="content")
        money.metric("주식", settings.won(stock), border=True, width="content")
        money.metric("합계", settings.won(cash + stock), border=True, width="content")

        show_my_brokers()

        # ── 준비 상태 ── 값은 settings.py · notify.py · broker.py 에 있는 것을 그대로 읽는다
        st.subheader("준비 상태")
        age = (day - dt.date.fromisoformat(plan["signal_date"])).days
        stopped = settings.STOP_FILE.exists()
        READY = [
            (age <= settings.MAX_DATA_AGE_DAYS, f"일봉 · {plan['signal_date']} 까지 있음 ({age}일 전)",
             f"일봉이 오래됐습니다(기한 {settings.MAX_DATA_AGE_DAYS}일). python collect2.py 로 새로 받습니다."),
            (broker.is_mock or getattr(broker, "read_only", False) or settings.LIVE_READY,
             f"창구 · {shown(chosen)}" + ("" if broker.is_mock else " · 실제 계좌를 조회만 합니다" if getattr(broker, "read_only", False)
                                         else f" · 실전 스위치 {'켬' if settings.LIVE_READY else '꺼짐'}"),
             "실전 창구인데 실전 스위치가 꺼져 있어 주문은 검문소 ② 에서 막힙니다. 모의로 돌아가려면 .env 의 ORDER_BROKER 줄을 고치고, "
             "실전으로 가려면 실전전환_점검표.md 를 먼저 채웁니다."),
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
                settings.STOP_FILE.unlink(missing_ok=True)   # 정지 풀기: STOP 파일을 지운다
            else:
                settings.STOP_FILE.touch()                   # 비상 정지: STOP 이라는 빈 파일을 만든다
            st.rerun()                                       # 화면을 다시 그려 확인 네 묶음이 바로 바뀌게 한다

        # [연결 시험]: test_order.py 와 같은 일 (증권사 모의 계좌에서 1주 사고 바로 팔기). 주문하는 날 스위치와 상관없이 지금 시각으로 한다
        test_why = T.refuse(broker, dt.datetime.now())      # guard 의 STOP · MOCK · TIME 줄 그대로. 안 되면 버튼을 잠그고 이유를 보인다
        if st.button("연결 시험", disabled=bool(test_why),
                     help="증권사 모의 계좌로 주문이 정말 나가는지 봅니다. 장부는 건드리지 않고 out/test_orders.log 에 따로 남깁니다."):
            said = []
            with st.spinner("연결 시험 중… (체결을 기다리느라 1분까지 걸릴 수 있습니다)"):
                T.run(broker, T.DEFAULT_CODE, dt.datetime.now(), say=said.append)
            st.session_state["test_order"] = said
            st.rerun()
        st.caption(f"연결 시험: {names.get(T.DEFAULT_CODE, T.DEFAULT_CODE)} 1주를 사고 체결을 확인한 다음 바로 팝니다. "
                   "증권사 모의 계좌에서 평일 장 시간에만 합니다 (python test_order.py 와 같음)")
        if test_why:
            st.caption("연결 시험 잠김: " + test_why)
        if st.session_state.get("test_order"):
            st.code("\n".join(st.session_state["test_order"]), language=None)

        # ── 종목별 오늘의 판단 ──
        st.subheader("종목별 오늘의 판단")
        WORD = {"BUY": "산다", "SELL": "판다", "STAY": "기다린다"}
        st.dataframe(pd.DataFrame([{"종목": f"{it['name']}({it['symbol']})", "판단": WORD[it["action"]], "이유": it["reason"]}
                                   for it in plan["items"]]), hide_index=True)
        st.caption(f"규칙: {R.RULE['name']} (돌파 {R.RULE['entry_days']}일 · 손절 -{R.RULE['stop_drop']:.0%}"
                   f"{' · 거래량 조건 켬' if R.RULE.get('volume_confirm') else ''})" + (" · my_rule.json 의 내 규칙" if R.load_my_rule() else ""))

        # ── 오늘의 주문 ──
        st.subheader("오늘의 주문")
        SENT = f"sent_{broker.name}_{'오늘_' if live_day else ''}{today}"
        for kind, text in st.session_state.get(SENT, []):    # 이 화면에서 방금 보낸 주문의 결과
            getattr(st, kind)(text)
        # 검문소: guard.check 의 열 줄을 네 묶음으로 줄인다
        GROUPS = {"① 때 (STOP·TIME·DATA)": ("STOP", "TIME", "DATA"), "② 창구와 장부 (MOCK·BOOK)": ("MOCK", "BOOK"),
                  "③ 중복 (ONCE·COUNT)": ("ONCE", "COUNT"), "④ 금액 (SIZE·FUNDS·PRICE·LOSS)": ("SIZE", "FUNDS", "PRICE", "LOSS")}  # LOSS 는 실전 창구에서만
        last_close = {it["symbol"]: it["last_close"] for it in plan["items"]}    # 판단에 쓴 마지막 종가 (계획서에 들어 있다)

        def show_groups(checked, groups) -> bool:
            """guard 의 줄을 묶음별로 OK / FAIL 로 보이고, 전부 OK 면 True. checked = [(앞에 붙일 이름, guard 줄들), …]"""
            all_ok = True
            for title, members in groups.items():
                why = [f"{who}{name}: {detail}" for who, lines in checked for name, ok, detail in lines if name in members and not ok]
                st.markdown(f":red-badge[FAIL] {title}" if why else f":green-badge[OK] {title}")
                for w in why:
                    st.text(w)                               # FAIL 이유는 guard 가 적은 글자 그대로
                all_ok = all_ok and not why
            return all_ok

        ready = False                                        # 네 묶음이 다 OK 일 때만 True
        if not plan["orders"]:
            st.info("오늘 낼 주문이 없습니다.")
            if live_day:                                     # 오늘: 낼 주문이 없어도 지금 주문할 수 있는 때 · 창구인지 보여 준다
                show_groups([("", guard.check(None, broker, ledger, now, plan["signal_date"]))], dict(list(GROUPS.items())[:2]))
                st.caption("③ 중복 · ④ 금액은 낼 주문이 있을 때 봅니다.")
        else:
            st.dataframe(pd.DataFrame([{"종목": f"{o['name']}({o['symbol']})", "방향": SIDE[o["side"]], "수량": o["qty"],
                                        "지금 가격": settings.won(o["ref_price"]), "예상 금액": settings.won(o["amount"])}
                                       for o in plan["orders"]]), hide_index=True)
            checked = [(o, guard.check(o, broker, ledger, now, plan["signal_date"], last_close.get(o["symbol"]))) for o in plan["orders"]]
            ready = show_groups([(f"{o['name']} ", lines) for o, lines in checked], GROUPS)
        if getattr(broker, "read_only", False):             # 조회만 하는 창구(kb): 주문 함수가 없다
            st.warning(f"이 창구({shown(chosen)})는 조회만 합니다. "
                       + ("주문 코드를 아직 만들지 않았습니다." if broker.is_mock else "실제 계좌라 주문은 만들지 않았습니다.")
                       + " [주문 보내기] 는 잠깁니다.")
            ready = False
        elif not live_day and not getattr(broker, "local", False):   # order.py 와 같은 안전장치: 연습 주문은 내 컴퓨터 안의 창구에서만
            st.warning(f"지난 날짜로 하는 연습 주문은 연습 계좌 · 가짜 실전(.env 의 paper · paper2 · fakelive)에서만 보냅니다. "
                       f"지금 고른 창구 {shown(chosen)} 에서는 [주문 보내기] 가 잠깁니다.")
            ready = False
        # 버튼 바로 위: 주문할 종목의 AI 의견 한 줄 ('AI' 탭과 같은 숫자). 보여 주기만 한다 — ready · 수량은 건드리지 않는다
        for o in plan["orders"]:
            op = ops.get(o["symbol"])
            st.markdown(f":blue-badge[AI 의 의견] {o['name']} {SIDE[o['side']]} {o['qty']}주에 대해 · "
                        + (op["line"] if op else "일봉이 모자라 의견이 없습니다"))
        if not broker.is_mock and ready:                     # 실전 창구: 버튼을 누르기 전에 한 번 더 확인한다 (표시해야 버튼이 열린다)
            total = sum(o["amount"] for o in plan["orders"])
            real = broker.name in LIVE                       # 가짜 실전(fakelive)도 같은 순서를 밟는다. 실전을 돈 없이 연습하는 창구다
            ready = st.checkbox(f"실전 주문입니다. {shown(chosen)} 계좌에서 {'실제 돈 ' if real else ''}약 {settings.won(total)} 어치의 주문 "
                                f"{len(plan['orders'])}건이 나가는 것을 확인했습니다."
                                + ("" if real else " (가짜 실전이라 실제 돈은 움직이지 않습니다.)"), key=f"live_ok_{SENT}")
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
            told = notify.send(f"[주문 결과] {today} · 창구 {shown(chosen)}\n" + "\n".join(text for _, text in lines), kind="order")
            lines.append(("caption", "알림을 텔레그램으로 보냈습니다." if told else
                          "알림은 보내지 않았습니다 (알림 설정에서 꺼 둠)." if not notify.allowed("order") else
                          "알림은 터미널에 표시했습니다 (텔레그램 설정이 없거나 전송 실패)."))
            st.session_state[SENT] = lines                   # 결과를 기억해 두고
            my_brokers.clear()                               # 내 창구들 표도 새 값으로
            st.rerun()                                       # 화면을 처음부터 다시 그린다 (내 돈·판단이 새 값으로 바뀐다)
        if live_day:
            st.caption(f"오늘에서는 누르면 {shown(chosen)} 로 바로 나갑니다. 증권사 모의 계좌라면 증권사 앱의 주문 내역에서 같이 확인합니다."
                       + (" 실전 창구입니다. 실제 돈이 움직이므로 증권사 앱의 주문 내역을 바로 확인합니다." if broker.name in LIVE else ""))
        st.caption("버튼을 누르는 것이 승인입니다. 네 묶음이 모두 OK 일 때만 눌립니다. AI 의 의견은 같이 보는 참고이며 주문을 막거나 바꾸지 않습니다.")

# ════════════════════════════════════════════════════════════════
# 매일 점검 탭 — 오늘의 점검표 · 자산 곡선 · 기록 · 복기 노트 (PART 7)
# ════════════════════════════════════════════════════════════════
@st.cache_data(show_spinner="점검표를 만드는 중…")
def check_text(day: str, stamp: tuple, live: str = "") -> str:
    """daily_check.build 그대로 (터미널의 python daily_check.py 날짜 와 같은 글). 장부를 메모리에 복사해 읽으므로 장부는 바뀌지 않는다.
    live = 오늘이면 지금 시각 'YYYY-MM-DD HH:MM' (터미널의 python daily_check.py 날짜 없이와 같은 글)"""
    if live:
        return daily_check.build(day, dt.datetime.strptime(live, "%Y-%m-%d %H:%M"), False)
    return daily_check.build(day, dt.datetime.combine(dt.date.fromisoformat(day), dt.time(9, 5)), True)


@st.cache_data(show_spinner=False)
def hold_curve(first_day: str) -> pd.Series:
    """그냥 보유: 새로 계산하지 않고 backtest.py 의 run 을 그 날짜부터 돌려 나온 hold 값을 쓴다."""
    return backtest.run(R.load_prices(), R.load_watchlist(), R.RULE, start=first_day).equity.set_index("date")["hold"]


def mtime(p) -> float:
    return p.stat().st_mtime if p.exists() else 0.0


with t_check:
    st.caption("PART 7 에서 만든 것 · 오늘의 점검표 (daily_check.py) · 자산 곡선 · 기록 · 복기 노트")
    st.subheader("오늘의 점검표")
    stamp = (mtime(settings.LEDGER_DB), mtime(settings.PAPER_ACCOUNT), settings.STOP_FILE.exists(),
             mtime(R.MY_RULE_FILE), mtime(settings.PRICES_DB))
    with st.container(border=True):
        st.text(check_text(today, stamp, f"{now:%Y-%m-%d %H:%M}" if live_day else ""))
    st.caption(f"터미널의 python daily_check.py{"" if live_day else " " + today} 와 같은 글입니다. 점검표는 ORDER_BROKER 창구"
               f"({label(settings.ORDER_BROKER)}) 기준이고 읽기만 합니다(장부를 바꾸지 않습니다)."
               + (f" 왼쪽에서 고른 창구({shown(chosen)})와 다릅니다." if chosen != settings.ORDER_BROKER else ""))

    # ── 알림 설정: 어떤 알림을 휴대전화로 받을지 (alerts.json. 파일이 없으면 예전과 똑같이 보낸다) ──
    st.subheader("알림 설정")
    if notify.enabled():
        st.markdown(":green-badge[OK] 텔레그램 · 연결됨 (봇 토큰과 대화방 번호는 .env 에만 있습니다)")
    else:
        st.markdown(":orange-badge[확인] 텔레그램 · 연결 안 됨 (알림은 터미널에 표시)")
        st.caption("할 일: .env 에 TELEGRAM_BOT_TOKEN 과 TELEGRAM_CHAT_ID 두 줄을 넣고 화면을 다시 띄웁니다. "
                   "대화방 번호는 봇에게 아무 말이나 보낸 뒤 터미널에서 python notify.py --whoami 로 봅니다.")
    conf = notify.alert_settings()
    with st.form("alerts"):
        a_signal = st.checkbox("새 신호 (산다 · 판다 신호가 새로 났을 때)", value=conf["signal"])
        a_order = st.checkbox("주문 접수와 체결 (화면에서 보낸 주문 · 하루 루틴의 결과)", value=conf["order"])
        a_daily = st.checkbox("매일 점검표", value=conf["daily"])
        a_quiet = st.checkbox("└ 주문이 없는 날에도 점검표 보내기", value=conf["daily_quiet"])
        a_passed = st.checkbox("통과한 종목 요약 (점검표 다음에 한 건)", value=conf["passed"])
        st.checkbox("멈춤과 오류 (끌 수 없습니다. 항상 보냅니다)", value=True, disabled=True)
        if st.form_submit_button("알림 설정 저장"):
            notify.save_alert_settings({"signal": a_signal, "order": a_order, "daily": a_daily, "daily_quiet": a_quiet, "passed": a_passed})
            st.session_state["alerts_saved"] = True
            st.rerun()
    if st.session_state.pop("alerts_saved", False):
        st.success("알림 설정을 저장했습니다 (alerts.json). notify.py 가 보낼 때마다 이 파일을 봅니다.")
    st.caption("고른 것은 alerts.json 에 저장되고, notify.py 가 알림을 보낼 때마다 이 파일을 봅니다. "
               "파일이 없으면 예전과 똑같이 보냅니다(통과한 종목 요약만 보내지 않음). 봇 토큰은 이 화면에서 보여 주지도, 받지도 않습니다.")
    if st.button("시험 알림 보내기"):
        told = notify.send("알림 시험입니다", kind="test")
        st.session_state["alert_test"] = ("success", "보냈습니다. 휴대전화 텔레그램을 확인하세요.") if told else \
            ("info", "텔레그램 설정이 없거나 보내지 못해 터미널에만 표시했습니다." if notify.enabled() is False else "보내지 못했습니다. 터미널의 마지막 줄을 확인하세요.")
        st.rerun()
    if "alert_test" in st.session_state:
        kind_, msg_ = st.session_state.pop("alert_test")
        getattr(st, kind_)(f"[시험 알림 보내기] {msg_}")

    # ── 되짚어 볼 장부 (왼쪽에서 고른 것) ──
    if book == "실제 장부":
        review = ledger
    elif BOOKS[book].exists():
        review = Ledger(BOOKS[book])
    else:                                                # Ledger() 는 없는 파일을 새로 만들어 버리므로 먼저 확인한다
        review = None
        st.info("리허설 장부가 아직 없습니다. 터미널에서 python rehearsal.py --from 2023-11-01 을 먼저 실행하세요.")

    if review is not None:
        # ── 자산 곡선 ──
        st.subheader(f"자산 곡선 · {book}")
        eq = review.table("equity")                      # 날마다 적어 둔 자산 (date, cash, stock, total)
        if len(eq) < 2:
            st.info(f"이 장부의 자산 기록은 {len(eq)}일치입니다. 이틀치 이상 쌓이면 곡선이 그려집니다.")
        else:
            curve = pd.DataFrame({"이 시스템": eq.set_index("date")["total"]})
            curve["그냥 보유"] = hold_curve(eq["date"].iloc[0]).reindex(curve.index).ffill()
            last = st.container(horizontal=True)         # 마지막 날의 두 값과 시작 돈 대비 수익률
            for col in curve.columns:
                last.metric(f"{col} · {curve.index[-1]}", settings.won(curve[col].iloc[-1]),
                            f"{curve[col].iloc[-1] / settings.SEED - 1:+.1%}", border=True, width="content")
            curve.index = pd.to_datetime(curve.index)
            st.line_chart(curve, color=["#A9B4FF", "#E0B23C"], height=300)
            st.caption(f"{eq['date'].iloc[0]} ~ {eq['date'].iloc[-1]} · {len(eq)}일 · 수익률은 시작 돈 {settings.won(settings.SEED)} 대비 · "
                       "그냥 보유 = 같은 날 같은 돈으로 사서 끝까지 들고 있었을 때 (backtest.py 가 계산한 값)")

        # ── 기록 ──
        st.subheader(f"기록 · {book}")
        STATUS = {"FILLED": "체결", "SUBMITTED": "접수·체결 미확인", "DECLINED": "승인 거절", "BLOCKED": "검문소에서 막힘",
                  "FAILED": "실패", "UNKNOWN": "응답 없음"}
        rows = review.orders()[::-1]                     # 고른 장부의 주문 전부, 최근 것부터
        if not rows:
            st.info("아직 장부에 주문 기록이 없습니다.")
        else:
            st.caption(f"주문 {len(rows)}건")
            st.dataframe(pd.DataFrame([{"날짜": r["date"], "종목": f"{r['name']}({r['symbol']})", "방향": SIDE[r["side"]], "수량": r["qty"],
                                        "상태": STATUS.get(r["status"], r["status"]), "주문번호": r["order_no"] or "",
                                        "체결 수량": r["fill_qty"], "체결가": settings.won(r["fill_price"]) if r["fill_qty"] else "",
                                        "이유": " — ".join(t for t in (r["reason"], r["note"]) if t)}
                                       for r in rows]), hide_index=True)

        # ── 복기 노트: 고른 장부의 한 판(산 것 → 판 것)씩 되짚기 ──
        st.subheader(f"복기 노트 · {book}")
        fills = review.fills()                           # 체결(FILLED)만, 오래된 것부터
        trips, holding = [], 0                           # 종목별로 산 것 → 판 것 한 쌍 = 한 판
        for code in dict.fromkeys(r["symbol"] for r in fills):
            buy = None
            for r in (x for x in fills if x["symbol"] == code):
                if r["side"] == "BUY":
                    buy = r
                elif buy is not None:
                    trips.append((buy, r))
                    buy = None
            holding += buy is not None                   # 아직 팔지 않은 판
        trips.sort(key=lambda t: t[0]["date"], reverse=True)     # 최근 것부터

        def pnl(b, s) -> tuple[float, float]:
            """한 판의 손익 = 판 돈(수수료·세금 뺀 것) − 산 돈(수수료 더한 것). 장부의 체결 값만 쓴다."""
            paid = b["fill_qty"] * b["fill_price"] + b["fee"]
            got = s["fill_qty"] * s["fill_price"] - s["fee"] - s["tax"]
            return got - paid, (got - paid) / paid

        def kept(b, s) -> tuple[bool, str, bool, str]:
            """규칙을 지켰는가: rule.py 의 signal · should_stop 을 그날까지의 일봉으로 다시 부른다."""
            g = prices[prices["symbol"] == b["symbol"]].reset_index(drop=True)
            seen = g[g["date"] <= b["signal_date"]]      # 산 판단을 한 날까지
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
            results = [(b, s_, *pnl(b, s_), *kept(b, s_)) for b, s_ in trips]
            wins = sum(1 for x in results if x[2] > 0)
            rule_ok = sum(1 for x in results if x[4] and x[6])
            st.markdown(f"**{len(trips)}판** · 이익 {wins} · 손실 {len(trips) - wins} · 규칙을 지킨 판 {rule_ok}"
                        + (f" · 아직 팔지 않은 판 {holding}" if holding else ""))
            labels = [f"{b['date']} {b['name']} → {s_['date']} · {money:+,.0f}원" for b, s_, money, *_ in results]
            i = st.selectbox("되짚어 볼 판 (최근 것부터)", range(len(results)), format_func=lambda k: labels[k], key=f"trip_{book}")
            b, s_, money, rate, ok_buy, why_buy, ok_sell, why_sell = results[i]
            left, right = st.columns(2, border=True)
            with left:
                st.markdown("**그날의 기록**")
                st.markdown(f"산 판단 · {b['signal_date']} · {b['reason']}  \n"
                            f"매수 체결 · {b['date']} · {b['fill_qty']}주 × {b['fill_price']:,.0f}원 · 수수료 {b['fee']:,.0f}원  \n"
                            f"판 판단 · {s_['signal_date']} · {s_['reason']}  \n"
                            f"매도 체결 · {s_['date']} · {s_['fill_qty']}주 × {s_['fill_price']:,.0f}원 · 수수료 {s_['fee']:,.0f}원 · 세금 {s_['tax']:,.0f}원")
                st.metric("이 판의 손익", f"{money:+,.0f}원", f"{rate:+.1%}", border=False)
            with right:
                st.markdown("**규칙을 지켰는가**")
                st.markdown(f"{':green-badge[OK]' if ok_buy else ':red-badge[FAIL]'} 산 날 (rule.signal)  \n{why_buy}")
                st.markdown(f"{':green-badge[OK]' if ok_sell else ':red-badge[FAIL]'} 판 날 (rule.should_stop)  \n{why_sell}")
                st.caption("결과(손익)와 판단(규칙)은 따로 봅니다. 손해 본 판도 두 줄이 OK 면 규칙대로 한 판입니다.")
            notes = review.table("notes")
            mine_notes = notes[(notes["symbol"] == b["symbol"]) & (notes["date"] == b["date"])]
            for note in mine_notes.itertuples():
                st.markdown(f"- {note.text}  \n  :gray[{note.created_at.replace('T', ' ')} 에 적음]")
            with st.form(f"note_{book}_{b['symbol']}_{b['date']}", clear_on_submit=True):
                text = st.text_input("메모 한 줄 (다음에 고칠 것)", placeholder="예: 돌파 다음 날 시가가 이미 많이 올라 있었다. 시가 갭이 클 때는 어떻게 할지 실험해 볼 것")
                if st.form_submit_button("장부에 저장") and text.strip():
                    review.add_note(b["date"], b["symbol"], text.strip())    # 장부의 notes 표에 날짜 · 종목과 함께 남는다
                    st.rerun()

# ════════════════════════════════════════════════════════════════
# AI 탭 — AI 의 의견 (PART 8). 참고만. 주문을 바꾸지 않는다
# ════════════════════════════════════════════════════════════════
with t_ai:
    st.caption("PART 8 에서 만든 것 · AI 의 의견 (ai_opinion.py · predict.py 의 특징 그대로)")
    st.subheader("AI 의 의견")
    st.dataframe(pd.DataFrame([{"종목": f"{name}({code})",
                                "다음 거래일 예측": ops[code]["word"] if ops.get(code) else "-",
                                "시험 정확도": f"{ops[code]['test_acc']:.1%}" if ops.get(code) else "-",
                                "기준선(무조건 오른다)": f"{ops[code]['always_up']:.1%}" if ops.get(code) else "-",
                                "참고": ("참고함" if ops[code]["usable"] else "참고하지 않음") if ops.get(code) else "일봉 부족"}
                               for code, name in names.items()]), hide_index=True)
    any_op = next((o for o in ops.values() if o), None)
    if any_op:
        st.caption(f"로지스틱 회귀 · 앞 70% 로 배우고 뒤 30% 로 시험 · 의견에 쓴 마지막 일봉 {any_op['date']} · "
                   "시험 정확도가 기준선보다 높지 않으면 참고하지 않음 · 주문을 바꾸지 않는 참고 의견")

# ════════════════════════════════════════════════════════════════
# 실험과 실전 탭 — 실험 기록 · 실전 스위치 (PART 9)
# ════════════════════════════════════════════════════════════════
with t_exp:
    st.caption("PART 9 에서 만든 것 · 실험 기록 (experiment.py · 화면의 내 전략 만들기) · 실전 스위치 (settings.py)")
    st.subheader("실험 기록")
    EXPERIMENTS = settings.OUT / "experiments.csv"       # experiment.py 와 '내 전략 만들기' 가 실험 한 번에 한 줄씩 쌓는 파일
    if not EXPERIMENTS.exists():
        st.info("아직 실험 기록이 없습니다. python experiment.py 로 첫 실험을 돌리거나 '전략' 탭에서 [과거에 대 보기] 를 누르세요.")
    else:
        exp = pd.read_csv(EXPERIMENTS, encoding="utf-8-sig", dtype=str).fillna("")[::-1]     # 최근 실험이 맨 위

        def part(r, i, label=""):                        # '결과' 칸 = "총수익률 a→b · 최대낙폭 a→b · 거래 a→b건 · 기간"
            return r["결과"].split(" · ")[i].replace(label, "").replace("→", " → ").strip()   # 터미널에 나온 글자 그대로

        st.table(pd.DataFrame([{"번호": r["번호"], "바꾼 것": f"{r['바꾼 것']} {r['기준값']} → {r['바꾼 값']}",
                                "총수익률 (기준 → 바꾼 뒤)": part(r, 0, "총수익률"), "최대 낙폭": part(r, 1, "최대낙폭"),
                                "거래 횟수": part(r, 2, "거래"), "기간": part(r, 3), "검산": r["검산"]}
                               for _, r in exp.iterrows()]).set_index("번호"))
        words = pd.DataFrame([{"번호": r["번호"], "가설": r["가설"], "예상 (돌리기 전에 적은 것)": r["예상"], "다음": r["다음"]}
                              for _, r in exp.iterrows()]).set_index("번호")
        if not words["다음"].str.strip().any():
            words = words.drop(columns="다음")           # '다음' 을 아직 아무도 안 적었으면 빈 칸은 빼고 보여 준다
        st.table(words)                                  # 글이 잘리지 않게 줄을 바꿔 보여 주는 표
        st.caption("기준과 바꾼 뒤는 같은 종목 · 같은 기간 · 같은 비용으로 돌린 값입니다. 과거 성과는 미래 수익을 보장하지 않습니다.")

    st.subheader("실전 스위치")
    st.markdown(f"{':red-badge[켬]' if settings.LIVE_READY else ':gray-badge[꺼짐]'} 실전 스위치 · "
                + ("LIVE_TRADING=yes" if settings.LIVE_TRADING else "LIVE_TRADING 없음") + "  \n"
                f"한 건 한도 LIVE_MAX_ORDER_KRW · {settings.LIVE_MAX_ORDER_KRW:,}원" + ("" if settings.LIVE_MAX_ORDER_KRW else " (비어 있음)") + "  \n"
                f"하루 손실 한도 LIVE_MAX_DAILY_LOSS_KRW · {settings.LIVE_MAX_DAILY_LOSS_KRW:,}원" + ("" if settings.LIVE_MAX_DAILY_LOSS_KRW else " (비어 있음)"))
    st.caption("실전 창구로 주문하려면 .env 에 세 줄이 다 있어야 합니다. 하나라도 없으면 검문소 [2] MOCK 에서 막힙니다. "
               "켜기 전에 실전전환_점검표.md 의 여섯 줄을 먼저 채웁니다. 켜져 있는 동안 [이 전략을 내 규칙으로 쓰기] 는 잠깁니다.")
