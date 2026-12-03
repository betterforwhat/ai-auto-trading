import requests                         # 인터넷에 요청 보내는 라이브러리

url  = "https://api.frankfurter.dev/v1/latest?base=USD&symbols=KRW"
resp = requests.get(url)                # 서버에 부탁
data = resp.json()                      # 응답(JSON) → Dict 로
print(data)

krw = data["rates"]["KRW"]              # 이름표로 두 번 들어가기
print(f"1달러 = {krw}원")
