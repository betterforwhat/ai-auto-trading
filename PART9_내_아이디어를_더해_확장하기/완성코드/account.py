"""
"내 계좌엔 뭐 있어? 현금은 얼마야?"
① 창구 kt00018 계좌평가잔고내역요청 · kt00001 예수금상세현황요청 · POST /api/dostk/acnt (모의)
② 입력 kt00018: qry_tp=1, dmst_stex_tp=KRX / kt00001: qry_tp=2
"""
import sys
import time

import pandas as pd

import kiwoom_client as kc

URL = "/api/dostk/acnt"


def signed(v) -> float:
    s = str(v).strip().replace(",", "")
    neg = "-" in s
    s = s.lstrip("+-")
    return (-1 if neg else 1) * float(s) if s else 0.0


def main():
    cli = kc.KiwoomClient()
    print(f"[창구] kt00018 / kt00001  POST {kc.BASE_URL}{URL}")

    bal, _ = cli._call("kt00018", URL, {"qry_tp": "1", "dmst_stex_tp": "KRX"})
    time.sleep(1.0)
    dep, _ = cli._call("kt00001", URL, {"qry_tp": "2"})

    items = bal.get("acnt_evlt_remn_indv_tot", []) or []
    df = pd.DataFrame([{
        "종목": f"{r['stk_nm']}({r['stk_cd'].replace('A', '')})",
        "수량": int(kc._num(r["rmnd_qty"])),
        "매입가": int(kc._num(r["pur_pric"])),
        "현재가": int(kc._num(r["cur_prc"])),
        "평가금액": int(kc._num(r["evlt_amt"])),
        "손익": int(signed(r["evltv_prft"])),
        "수익률%": signed(r["prft_rt"]),
        "비중%": signed(r["poss_rt"]),
    } for r in items]).sort_values("평가금액", ascending=False) if items else pd.DataFrame()

    tot_pur, tot_evlt = kc._num(bal["tot_pur_amt"]), kc._num(bal["tot_evlt_amt"])
    tot_pl, tot_rt = signed(bal["tot_evlt_pl"]), signed(bal["tot_prft_rt"])
    asset = kc._num(bal["prsm_dpst_aset_amt"])
    entr, ord_ok, pay_ok, uncla = (kc._num(dep["entr"]), kc._num(dep["ord_alow_amt"]),
                                   kc._num(dep["pymn_alow_amt"]), kc._num(dep["ch_uncla_tot"]))

    print()
    if df.empty:
        print("■ 보유종목: 없음")
    else:
        print("■ 보유종목")
        print(df.to_string(index=False, formatters={
            "수량": "{:,}".format, "매입가": "{:,}".format, "현재가": "{:,}".format,
            "평가금액": "{:,}".format, "손익": "{:+,}".format, "수익률%": "{:+.2f}".format, "비중%": "{:.1f}".format}))
    print()
    print(f"■ 주식 평가 {tot_evlt:,}원 (매입 {tot_pur:,}원, 손익 {tot_pl:+,.0f}원, {tot_rt:+.2f}%)")
    print(f"■ 현금: 예수금 {entr:,}원 · 주문가능 {ord_ok:,}원 · 출금가능 {pay_ok:,}원 · 미수금 {uncla:,}원")
    print(f"■ 총자산(추정예탁자산) {asset:,}원  = 주식 {tot_evlt:,} + 예수금 {entr:,} → {tot_evlt + entr:,}")

    print()
    print("■ 검산")
    checks = [
        ("return_code=0 (kt00018, kt00001)", str(bal.get("return_code")) == "0" and str(dep.get("return_code")) == "0",
         f"{bal.get('return_msg')} / {dep.get('return_msg')}"),
        ("종목별 수량×현재가 ≈ 평가금액", df.empty or bool(((df["수량"] * df["현재가"] - df["평가금액"]).abs() <= df["평가금액"] * 0.01 + 1).all()), "오차 1% 이내"),
        ("종목 평가금액 합 = 총평가금액", (0 if df.empty else int(df["평가금액"].sum())) == tot_evlt, f"{0 if df.empty else int(df['평가금액'].sum()):,} vs {tot_evlt:,}"),
        ("보유비중 합 ≈ 100%", df.empty or abs(df["비중%"].sum() - 100) <= 1, f"{0 if df.empty else df['비중%'].sum():.1f}%"),
        ("주식+예수금 ≈ 추정예탁자산", abs((tot_evlt + entr) - asset) <= max(asset * 0.01, 1000), f"{tot_evlt + entr:,} vs {asset:,}"),
    ]
    ok_all = True
    for name, ok, detail in checks:
        ok_all &= bool(ok)
        print(f"  {name:<28} ... {'OK' if ok else 'FAIL'}  {detail}")
    sys.exit(0 if ok_all else 1)


if __name__ == "__main__":
    main()
