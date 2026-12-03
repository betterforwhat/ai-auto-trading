# my-investment — AI로 만드는 나만의 투자 시스템 (실습 폴더)

내가 정한 규칙을, 과거에 대 보고, 기계가 어김없이 지키게 만든다. 그리고 그 기록으로 내 판단을 되짚는다.
모든 실습은 모의 환경에서 한다. 이 폴더에는 실제 돈으로 주문하는 코드가 없다.

## 처음 받았을 때

1. Claude 앱 Code 탭에서 이 폴더를 연다.
2. Claude 에게: `이 폴더에 .venv 가상환경을 만들고 requirements.txt 를 설치해 줘. 끝나면 python check_all.py 3 을 실행해서 결과 창을 보여 줘.`
3. `.env.example` 을 복사해 `.env` 를 만들고, 키는 내 손으로 직접 붙여 넣는다. (키가 없어도 PART 3~8 의 실습은 가상 증권사로 전부 된다)

## PART 별로 늘어나는 파일

| PART | 질문 | 파일 | 돌려 보기 |
|---|---|---|---|
| 1·2 | 숫자를 직접 가져올 수 있나 | kiwoom_client.py · doctor.py · collect2.py · prices.sqlite · manifest.json | `python doctor.py kiwoom` |
| 3 | 내 생각을 숫자로 쓸 수 있나 | 규칙틀.md · rule.py · settings.py · cost.py | `python rule.py` |
| 4 | 그 규칙, 과거에는 어땠나 | backtest.py | `python backtest.py` |
| 5 | 신호가 나면 누가 주문하나 | plan.py · notify.py · broker.py · order.py · ledger.py · guard.py · run_daily.py | `python plan.py` → `python order.py` → `python run_daily.py` |
| 6 | 틀리면 누가 막나 | rehearsal.py (guard.py · run_daily.py 는 PART 5 에서 받은 것을 여기서 뜯어본다) | `python guard.py --drill` → `python rehearsal.py` |
| 7 | 기계가 뭘 했는지 한눈에 보이나 | app.py · schedule/ | `streamlit run app.py` |
| 8 | AI 에게 맡기면 더 잘하나 | predict.py | `python predict.py` |

따라오다 막히면 그 PART 의 완성코드를 받아 이어 간다. 깃허브 저장소(github.com/betterforwhat/ai-auto-trading)의 PART 폴더마다 `완성코드` 폴더가 있다.

## 어디까지 되는지 한 번에 보기

```bash
python check_all.py
```

PART 4 까지만 보려면 `python check_all.py 4`. 주문은 한 건도 나가지 않는다.

## 결과 창을 읽는 법

- 맨 아래 `RESULT: ALL OK` 가 먼저다. 검산에 FAIL 이 있으면 위의 숫자는 읽지 않는다.
- FAIL 이 나오면 결과 창을 통째로 Claude 에게 붙여 넣고 "원인을 설명하고 고쳐 줘. 고친 뒤 다시 실행해서 결과 창을 보여 줘."

## 숫자를 바꾸고 싶을 때

| 바꾸고 싶은 것 | 고칠 곳 |
|---|---|
| 종목 | `watchlist.csv` → `python collect2.py` |
| 규칙의 숫자(돌파 기준일, 손절 폭) | `rule.py` 의 `RULE` |
| 굴릴 돈, 수수료, 한도 | `.env` (이름은 `.env.example` 에) |
| 주문 창구 | `.env` 의 `ORDER_BROKER=paper` 또는 `kiwoom` |

한 번에 하나만 바꾼다. 바꾸기 전에 결과를 예상해 적어 둔다.

## 멈추고 싶을 때

폴더에 `STOP` 이라는 이름의 빈 파일을 만든다. 지우기 전까지 어떤 주문도 나가지 않는다.

## 지킬 것

- 키는 `.env` 에만 둔다. 코드, 대화, 캡처 어디에도 붙이지 않는다.
- 과거 성과는 미래 수익을 보장하지 않는다. 이 폴더의 종목과 규칙은 연습용 예시다.
- 실제 돈으로 가는 일은 PART 9 의 점검표를 전부 통과한 뒤에, 스스로 판단해서 한다.
