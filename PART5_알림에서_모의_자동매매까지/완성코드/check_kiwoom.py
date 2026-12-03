"""키움 모의투자 연결 확인: 토큰 발급(au10001) -> 삼성전자 기본정보(ka10001)"""
import os, sys
import requests
from dotenv import load_dotenv

load_dotenv()
mode = os.getenv("KIWOOM_MODE", "demo")
if mode == "demo":
    base, key, secret = os.getenv("MOCK"), os.getenv("APP_KEY_MOCK"), os.getenv("APP_SECRET_MOCK")
else:
    base, key, secret = os.getenv("PRD"), os.getenv("APP_KEY"), os.getenv("APP_SECRET")

if not key or not secret:
    sys.exit(f"[실패] {mode} 모드 키/시크릿이 .env에 없습니다.")

# 1) 접근토큰 발급 (api-id au10001)
r = requests.post(f"{base}/oauth2/token",
                  headers={"Content-Type": "application/json;charset=UTF-8"},
                  json={"grant_type": "client_credentials", "appkey": key, "secretkey": secret},
                  timeout=10)
tok = r.json()
if r.status_code != 200 or tok.get("return_code") not in (0, "0", None) or not tok.get("token"):
    sys.exit(f"[실패] 토큰 발급 HTTP {r.status_code}: return_code={tok.get('return_code')} msg={tok.get('return_msg')}")
token = tok["token"]
print(f"[OK] 토큰 발급 ({mode}, 만료 {tok.get('expires_dt')})")

# 2) 주식기본정보요청 (api-id ka10001)
r = requests.post(f"{base}/api/dostk/stkinfo",
                  headers={"Content-Type": "application/json;charset=UTF-8",
                           "authorization": f"Bearer {token}", "api-id": "ka10001"},
                  json={"stk_cd": "005930"}, timeout=10)
d = r.json()
if r.status_code != 200 or str(d.get("return_code")) != "0":
    sys.exit(f"[실패] ka10001 HTTP {r.status_code}: return_code={d.get('return_code')} msg={d.get('return_msg')}")

def num(s):
    return abs(float(str(s).replace(",", ""))) if s not in (None, "") else None  # 키움은 가격 앞 +/-가 등락 부호

cur, hi, lo = num(d["cur_prc"]), num(d["250hgst"]), num(d["250lwst"])
pos = (cur - lo) / (hi - lo) * 100 if hi and lo and hi != lo else None
print(f"[OK] ka10001 return_msg={d.get('return_msg')}")
print(f"{d['stk_nm']}({d['stk_cd']}) 현재가 {cur:,.0f}원  전일대비 {d['pred_pre']} ({d['flu_rt']}%)")
print(f"PER {d['per']}  PBR {d['pbr']}  시가총액 {d['mac']}억")
print(f"250일 최저 {lo:,.0f} ~ 최고 {hi:,.0f}  → 현재 위치 {pos:.0f}%  (250일 최고 대비 {d['250hgst_pric_pre_rt']}%)")
# 검산
assert lo <= cur <= hi, "검산 실패: 현재가가 250일 고저 범위 밖"
print("[검산 OK] 250lwst ≤ cur_prc ≤ 250hgst")
