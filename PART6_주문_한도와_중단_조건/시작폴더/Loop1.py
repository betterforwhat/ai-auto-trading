"""
Loop1: "삼성전자 지금 얼마야? 비싼 거야?"  (요청틀.md 예시 2)

창구: 키움 국내주식 > 종목정보 > 주식기본정보요청, api-id ka10001, POST /api/dostk/stkinfo
입력: stk_cd=005930, header authorization=Bearer {토큰}, api-id=ka10001
출력: cur_prc, pred_pre, flu_rt, pre_sig, per, pbr, 250hgst, 250lwst, 250hgst_pric_pre_rt, mac
보여주기: 현재가·전일대비·등락율 한 줄 / 비싼가 판단은 PER·PBR·250일 위치(%) 표
검산: return_code=0, 부호 문자열→숫자 변환, 250lwst ≤ cur_prc ≤ 250hgst, lst_pric=하한가 주의
"""
import os, sys
import requests
from dotenv import load_dotenv

# ── 창구 ─────────────────────────────────────────────
load_dotenv()
MODE = os.getenv("KIWOOM_MODE", "demo")
if MODE == "demo":
    BASE, KEY, SECRET = os.getenv("MOCK"), os.getenv("APP_KEY_MOCK"), os.getenv("APP_SECRET_MOCK")
else:
    BASE, KEY, SECRET = os.getenv("PRD"), os.getenv("APP_KEY"), os.getenv("APP_SECRET")
API_ID, API_URL = "ka10001", "/api/dostk/stkinfo"

# ── 입력 ─────────────────────────────────────────────
STK_CD = "005930"

def get_token():
    r = requests.post(f"{BASE}/oauth2/token",
                      headers={"Content-Type": "application/json;charset=UTF-8"},
                      json={"grant_type": "client_credentials", "appkey": KEY, "secretkey": SECRET},
                      timeout=10)
    j = r.json()
    if r.status_code != 200 or not j.get("token"):
        sys.exit(f"[검산 실패] 토큰: HTTP {r.status_code} {j.get('return_code')} {j.get('return_msg')}")
    return j["token"]

def call(token):
    r = requests.post(f"{BASE}{API_URL}",
                      headers={"Content-Type": "application/json;charset=UTF-8",
                               "authorization": f"Bearer {token}", "api-id": API_ID},
                      json={"stk_cd": STK_CD}, timeout=10)
    return r.status_code, r.json()

# ── 출력(필드 꺼내기) ───────────────────────────────────
def price(s):   # 키움 가격은 "+217000"/"-84700" 처럼 등락 부호가 붙은 문자열 → 절댓값
    return abs(float(str(s).replace(",", ""))) if s not in (None, "") else None

def rate(s):    # 비율/증감은 부호가 의미 있음
    return float(str(s).replace(",", "")) if s not in (None, "") else None

SIG = {"1": "상한", "2": "상승", "3": "보합", "4": "하한", "5": "하락"}

def main():
    print(f"[창구] {MODE} {BASE}{API_URL}  api-id={API_ID}")
    print(f"[입력] stk_cd={STK_CD}")
    token = get_token()
    status, d = call(token)

    # ── 검산 1: 응답코드 ──
    if status != 200 or str(d.get("return_code")) != "0":
        sys.exit(f"[검산 실패] HTTP {status} return_code={d.get('return_code')} msg={d.get('return_msg')}")

    name   = d["stk_nm"]
    cur    = price(d["cur_prc"])
    chg    = rate(d["pred_pre"])
    chg_rt = rate(d["flu_rt"])
    sig    = SIG.get(str(d.get("pre_sig")), d.get("pre_sig"))
    per, pbr = rate(d["per"]), rate(d["pbr"])
    hi, lo = price(d["250hgst"]), price(d["250lwst"])
    hi_rt  = rate(d["250hgst_pric_pre_rt"])
    mac    = rate(d["mac"])
    upl, lst = price(d["upl_pric"]), price(d["lst_pric"])
    pos    = (cur - lo) / (hi - lo) * 100 if hi != lo else float("nan")

    # ── 보여주기 ──
    print()
    print(f"■ {name}({STK_CD}) 현재가 {cur:,.0f}원   전일대비 {chg:+,.0f}원 ({chg_rt:+.2f}%, {sig})")
    print()
    print("■ 비싼가?")
    print(f"  {'지표':<16}{'값':>14}  해석")
    print(f"  {'-'*16}{'-'*14}  {'-'*28}")
    print(f"  {'PER':<16}{per:>14.2f}  {'높음(성장 기대 반영)' if per > 20 else '보통' if per > 10 else '낮음'}")
    print(f"  {'PBR':<16}{pbr:>14.2f}  {'높음' if pbr > 2 else '보통' if pbr > 1 else '낮음'}")
    print(f"  {'250일 최저':<16}{lo:>14,.0f}  ")
    print(f"  {'250일 최고':<16}{hi:>14,.0f}  최고가 대비 {hi_rt:+.2f}%")
    print(f"  {'250일 범위 위치':<16}{pos:>13.0f}%  {'상단(비싼 편)' if pos >= 70 else '중간' if pos >= 30 else '하단(싼 편)'}")
    print(f"  {'시가총액(억)':<16}{mac:>14,.0f}  ")

    # ── 검산 2~4 ──
    print()
    print("■ 검산")
    print(f"  return_code = {d['return_code']} ({d['return_msg']})  ... OK")
    ok = lo <= cur <= hi
    print(f"  250lwst {lo:,.0f} ≤ cur_prc {cur:,.0f} ≤ 250hgst {hi:,.0f}  ... {'OK' if ok else 'FAIL'}")
    ok2 = lst < cur < upl
    print(f"  하한가(lst_pric) {lst:,.0f} < 현재가 < 상한가(upl_pric) {upl:,.0f}  ... {'OK' if ok2 else 'FAIL'}")
    print(f"  원본 문자열: cur_prc={d['cur_prc']!r} 250lwst={d['250lwst']!r} (부호는 등락 표시, 음수 아님)")
    if not (ok and ok2):
        sys.exit(1)

if __name__ == "__main__":
    main()
