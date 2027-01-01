# 심사용 API가 잠들지 않게 사이트가 2분마다 불러 주기 (app.py가 켜질 때 한 번 시작해)
# Vercel은 몇 분 동안 아무도 안 부르면 잠들고, 깨면서 공지를 다시 읽느라 첫 답이 3~4초 늦어져
# 상태만 보는 주소("/")라서 제미나이 사용량은 안 써. 사이트가 잠들지 않게 하는 것은 awake.py
import threading
import time
from urllib.request import urlopen

API = "https://ai-chatbot-two-xi-72.vercel.app/"
EVERY = 120  # 초

def knock():
    while True:
        try:
            with urlopen(API, timeout=30) as page:
                page.read()
        except Exception as e:  # 한 번 안 돼도 다음에 다시 부르기
            print("API 깨우기 실패:", type(e).__name__)
        time.sleep(EVERY)

# 화면 뒤에서 혼자 돌게 하기 (사이트가 꺼지면 같이 꺼져)
def start():
    thread = threading.Thread(target=knock, daemon=True)
    thread.start()
    return thread
