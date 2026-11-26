# 2주차 · 금융데이터를 직접 가져온다

**이번 주의 질문:** 숫자를 직접 가져올 수 있습니까? 그리고 그 숫자를 믿어도 됩니까?

## 이번 주에 가져가는 것

- 일봉 데이터 창고: `prices.csv`(표) → `prices.sqlite`(검색 가능한 창고)
- `manifest.json`: 언제·어디서·몇 행을 받았는지, 점검 결과, 그리고 표의 **지문**(`csv_sha256`)
- 키움증권 모의투자 API 를 부르는 코드: `kiwoom_client.py` · `doctor.py`(점검) · `collect2.py`(수집)
- 습관: **받은 데이터는 쓰기 전에 점검하고, 점검 결과를 파일로 남긴다**

데이터는 **교육용 예시**입니다. 키움 모의투자 서버에서 받은 3종목(삼성전자·SK하이닉스·현대차) 일봉을 정리한 것이고, 실제 거래 기록이 아닙니다. 과거 성과는 미래를 보장하지 않습니다.

## 시작 전 확인

```bash
cd week02-data
```

- 가상환경이 켜져 있습니다. 1주차에서 `data/prices.csv` 를 읽어 봤습니다. 2주차부터는 같은 파일이 폴더 맨 위의 `prices.csv` 입니다.
- **길은 둘입니다.**
  - **B. 키가 없을 때 (누구나)**: 폴더에 든 `prices.csv` 로 창고와 manifest 를 만듭니다. 키도 네트워크도 필요 없습니다.
  - **A. 키움 모의투자 키가 있을 때**: 같은 파일을 서버에서 직접 받아 만듭니다.
- 두 길의 결과물은 같은 모양이라서 3주차부터는 어느 길로 왔든 똑같이 이어집니다.

파일 목록

| 파일 | 하는 일 |
|---|---|
| `build_db.py` | **B 길.** CSV → 점검 → `prices.sqlite` → `manifest.json` |
| `kiwoom_client.py` | **A 길.** 키움 REST API(모의투자) 일봉 클라이언트 |
| `doctor.py` | **A 길.** 키·토큰·API·형식·값·연속조회를 6줄로 점검 |
| `collect2.py` | **A 길.** `watchlist.csv` 종목을 받아 점검하고 같은 결과물을 만듦 |
| `watchlist.csv` | 받을 종목 목록 (코드, 이름) |
| `prices.csv` | 일봉 2,184행 (3종목 × 728거래일) |

**이 주의 파일** (작업 폴더 `my-work/`에서 따라 할 때의 구분이에요)

| 이 주에 새로 받는 파일 | 이 주에 내가 직접 만드는 파일 |
|---|---|
| `build_db.py` `collect2.py` `doctor.py` `kiwoom_client.py` `watchlist.csv` `prices.csv` | `prices.sqlite` `manifest.json` (걸음 2에서 `python build_db.py` 를 돌려 직접 만들어요) |

`my-work/`에서 따라 하려면 저장소 루트에서 아래를 먼저 쳐요. 앞 주 완성본에 이 주에 받는 파일을 더해 주고, 직접 만드는 파일은 빼 줘요. 이때는 위의 `cd week02-data` 대신 `cd my-work` 를 쓰고, 끝나면 `python tools/check_week.py 2 --dir my-work` 로 확인해요. 막히면 이 폴더(완성본)와 비교하거나 이 폴더로 갈아타요.

```bash
python tools/start_week.py 2
```

## 따라 하기

### 걸음 1. 데이터가 어떻게 생겼는지 먼저 본다

```bash
head -3 prices.csv
```

```text
symbol,date,open,high,low,close,volume
005930,2023-10-19,69700,70000,69400,69500,13985012
005930,2023-10-20,68900,69200,68100,68800,15204495
```

읽는 법: 한 줄이 하루입니다. 일곱 칸은 종목코드 · 날짜 · 시가 · 고가 · 저가 · 종가 · 거래량입니다. 종목코드 `005930` 의 앞 0 을 지키려면 글자로 읽어야 합니다.

### 걸음 2-B. (키 없음) CSV 로 창고와 manifest 를 만든다

```bash
python build_db.py
```

```text
═══ build_db · 교육용 예시 prices.csv (키움 모의투자 일봉을 정리한 파일) · 20231019 ~ 20261016
  SK하이닉스     (000660)   728행  2023-10-19 ~ 2026-10-16  중복 0  결측 0  OHLC OK  → OK
  현대차        (005380)   728행  2023-10-19 ~ 2026-10-16  중복 0  결측 0  OHLC OK  → OK
  삼성전자       (005930)   728행  2023-10-19 ~ 2026-10-16  중복 0  결측 0  OHLC OK  → OK

prices.csv 2,184행 · prices.sqlite 2,184행 · manifest.json (sha 3e3720e627e638fa)
RESULT: ALL OK
```

읽는 법 (종목 한 줄이 점검 결과입니다)

| 항목 | 뜻 | OK 의 조건 |
|---|---|---|
| 행 | 거래일 수 | 기간에 비해 너무 적지 않다 |
| 중복 | 같은 날짜가 두 번 | 0 |
| 결측 | 빈 칸 | 0 |
| OHLC | 저가 ≤ 시가·종가 ≤ 고가 | 모든 날 OK |

마지막의 `sha` 16자리가 표의 **지문**입니다. 표를 한 글자라도 고치면 지문이 달라집니다.

### 걸음 2-A. (키 있음) 키움 모의투자에서 직접 받는다

키는 `.env` 에만 둡니다. 코드·대화·캡처에 붙이지 않습니다.

```bash
cp ../.env.example ../.env          # 윈도우: copy ..\.env.example ..\.env
```

`.env` 를 열어 모의투자 키 두 칸(`KIWOOM_APP_KEY`, `KIWOOM_APP_SECRET`)을 **내 손으로** 채웁니다. 그다음 점검부터 합니다.

```bash
python doctor.py kiwoom
```

**키가 있을 때 나오는 모양**입니다 (이 저장소에서는 키가 없어 직접 실행해 복사하지 못했습니다. 괄호 안은 자리 표시이며 실제 값은 다릅니다).

```text
[1] ENV        OK   KIWOOM_APP_KEY(<n>자) KIWOOM_APP_SECRET(<n>자) / 도메인 https://mockapi.kiwoom.com
[2] TOKEN      OK   au10001 발급, 만료 <날짜>
[3] API        OK   ka10081 005930 <n>행 (<첫 날짜> ~ <마지막 날짜>)
[4] SCHEMA     OK   columns=['symbol', 'date', 'open', 'high', 'low', 'close', 'volume']
[5] VALUES     OK   int형=True 양수=True low≤open/close≤high=True / 마지막 <날짜> close=<값>
[6] PAGING     OK   호출 <n>회(429 주입 1회 포함) 최소간격 <1초 이상> / 1p <n>행 → 2p <n>행 중복없음=True / <n>s
RESULT: ALL OK
```

키가 없거나 비어 있으면 첫 줄에서 멈춥니다. 실제로 키 없이 실행하면 이렇게 나옵니다.

```text
[1] ENV        FAIL KIWOOM_APP_KEY(0자) KIWOOM_APP_SECRET(0자) / 도메인 https://mockapi.kiwoom.com
RESULT: FAIL
```

점검이 ALL OK 이면 수집합니다.

```bash
python collect2.py
```

종목마다 걸음 2-B 와 같은 점검 줄이 나오고, 마지막 줄이 `RESULT: ALL OK` 이면 `prices.csv` · `prices.sqlite` · `manifest.json` 이 새로 만들어집니다. 기간을 바꾸려면 `.env` 의 `START` · `END`(YYYYMMDD)를 채웁니다. **서버에서 받은 값은 받은 날짜에 따라 이 저장소의 예시와 다를 수 있습니다.**

키움 모의투자는 접속 IP 등록, 키 갱신(약 한 달) 같은 조건이 있어서 수업 중 막힐 수 있습니다. 그래도 걸음 2-B 로 이어 갈 수 있습니다.

### 걸음 3. 창고에서 꺼내 본다

```bash
python - <<'EOF'
import sqlite3
con = sqlite3.connect("prices.sqlite")
for row in con.execute("SELECT symbol, COUNT(*), MIN(date), MAX(date) FROM prices GROUP BY symbol"):
    print(row)
print()
for row in con.execute("SELECT * FROM prices WHERE symbol='005930' ORDER BY date DESC LIMIT 3"):
    print(row)
EOF
```

윈도우 PowerShell 에서는 위 코드를 `peek.py` 파일로 저장해 `python peek.py` 로 실행하는 편이 쉽습니다.

```text
('000660', 728, '2023-10-19', '2026-10-16')
('005380', 728, '2023-10-19', '2026-10-16')
('005930', 728, '2023-10-19', '2026-10-16')

('005930', '2026-10-16', 215000.0, 222500.0, 210500.0, 217000.0, 18908560)
('005930', '2026-10-15', 216500.0, 221500.0, 204500.0, 207500.0, 34330565)
('005930', '2026-10-14', 233500.0, 241500.0, 230000.0, 234500.0, 19009052)
```

읽는 법: 한 줄 목록이 "종목별 행 수와 기간"이고, 아래가 삼성전자의 최근 3일입니다. SQL 한 줄(`SELECT ... WHERE ... ORDER BY ... LIMIT`)이 "이 조건의 행을 이 순서로 몇 개"입니다.

### 걸음 4. 지문을 대조한다

```bash
python ../tools/check_week.py 2
```

마지막 줄에 `RESULT: ALL OK` 가 나와야 합니다. 이 중 "지문 대조"는 `manifest.json` 의 `csv_sha256` 이 지금 `prices.csv` 의 지문과 같은지 확인합니다. "일봉 창고" 줄은 `build_db.py --check` 로, 내 파일은 건드리지 않고 임시 폴더에만 만들어 확인합니다. 키가 없으면 `doctor.py` 와 `collect2.py` 는 "건너뜀 (키가 있을 때만)"으로 나옵니다. 정상입니다.

3주차는 이 지문부터 확인하고 시작합니다. 지문이 다르면 수집한 뒤 누가 표를 고쳤다는 뜻이라서 그 표로 낸 결과는 믿지 않습니다.

## 코드 읽기

**`kiwoom_client.py` 의 `_num`** — 서버가 주는 가격에는 등락 부호가 붙어 있습니다.

```python
def _num(v) -> int:
    s = str(v).strip().replace(",", "")
    if s.startswith(("+", "-")):
        s = s[1:]
    return int(s) if s else 0
```
`"+217000"` 이나 `"-84700"` 은 가격이 아니라 "전일 대비 방향 + 가격" 입니다. 부호를 떼지 않으면 가격이 음수가 됩니다. 점검의 `positive`(양수 확인)가 이런 실수를 잡습니다.

**`get_daily` 의 연속조회** — 한 번에 받는 일봉 수가 정해져 있어서, 응답 헤더 `cont-yn` 이 `Y` 이고 `next-key` 가 있는 동안 이어 받습니다. 호출 사이에 `PAGE_DELAY_SEC = 1.0` 초를 쉬고, 서버가 429(너무 자주 부름)를 주면 기다렸다가 다시 시도합니다(`RETRY_429_MAX`). 서버를 재촉하지 않는 것이 규칙입니다.

**`build_db.py` / `collect2.py` 의 `check`** — 받은 표를 행 수 · 중복 · 결측 · OHLC 정합으로 검사하고, 결과를 `manifest.json` 에 그대로 기록합니다.

```python
ohlc_ok = bool(((df["low"] <= df[["open", "close"]].min(axis=1)) &
                (df[["open", "close"]].max(axis=1) <= df["high"])).all())
```
저가가 시가·종가보다 높거나, 고가가 더 낮은 날이 하나라도 있으면 거짓입니다.

**`csv_sha256`** — 파일 내용으로 만든 SHA-256 의 앞 16자리입니다. 같은 내용이면 항상 같고, 한 글자만 달라도 완전히 다른 값이 됩니다.

## 꼭 짚을 함정

- **받은 숫자를 곧바로 믿지 않는다.** 중복·결측·고저 어긋남이 있으면 이후 모든 계산이 틀립니다.
- **종목코드는 글자.** 숫자로 읽으면 `005930` 이 `5930` 이 됩니다.
- **휴장일은 행이 없는 날입니다.** 달력 일수와 거래일 수는 다릅니다(점검의 기대 행 수는 연 250일 기준으로 어림합니다).
- **키는 `.env` 에만.** `.env` 는 `.gitignore` 에 들어 있어 올라가지 않습니다. 키를 채팅이나 캡처에 붙이지 않습니다. `doctor.py` 는 키 값 대신 글자 수만 찍습니다.
- **모의투자 도메인만 씁니다.** `kiwoom_client.py` 의 `BASE_URL` 은 모의투자 서버로 고정돼 있습니다. 이 과정에서 실제 돈으로 주문하지 않습니다.
- **받은 시점이 다르면 숫자도 다릅니다.** 같은 종목도 언제 받았는지에 따라 값이 달라서 manifest 에 받은 시각을 남깁니다.

## 과제

1. 예상 적기: `prices.csv` 의 숫자 하나(아무 종가 한 칸)를 고친 뒤 `python ../tools/check_week.py 2` 를 실행하면 어느 줄이 FAIL 이 될까요? 적어 둡니다.
2. 실행해서 비교합니다. "지문 대조" 줄이 FAIL 이면 예상이 맞은 것입니다. 확인한 뒤에는 원래 값으로 되돌립니다. (내가 일부러 고친 것이라면 `python build_db.py` 가 manifest 의 지문을 새로 만들어 줍니다. 그러나 누가 모르는 사이에 고친 표라면 지문을 새로 만들지 말고 원인부터 찾습니다.)
3. (선택) `watchlist.csv` 에 종목을 하나 더하고 `python collect2.py` 를 돌려 봅니다. 키가 있어야 합니다.

## 체크리스트

- [ ] `prices.csv` 의 일곱 칸이 각각 무엇인지 말할 수 있다.
- [ ] `build_db.py`(또는 `collect2.py`)가 `RESULT: ALL OK` 로 끝났다.
- [ ] `prices.sqlite` 에서 삼성전자 최근 3일을 꺼내 봤다.
- [ ] `manifest.json` 의 `csv_sha256` 이 무엇을 확인하는 값인지 설명할 수 있다.
- [ ] 키가 있다면 `.env` 에만 넣었고 다른 곳에 붙이지 않았다.
- [ ] `python ../tools/check_week.py 2` 가 `ALL OK`

## 다음 주

3주차 질문: **"쌀 때 사서 비쌀 때 판다"를 컴퓨터가 알아듣게 쓸 수 있습니까?** 1주차의 20일 고가 돌파를 규칙으로 정리합니다.

이전 주: [1주차 · week01-python](../week01-python/README.md) · 다음 주: [3주차 · week03-rule](../week03-rule/README.md)
