# 사이트가 잠들지 않게 들어가 보기 (awake.yml이 정해진 시간마다 실행해)
# Streamlit은 12시간 동안 아무도 안 들어오면 잠들어. 주소만 불러서는 안 되고 진짜 브라우저로 열어야 해
import sys
from playwright.sync_api import sync_playwright

SITE = "https://kau-notice-bot.streamlit.app/"
WAKE = "get this app back up"  # 잠들었을 때 나오는 버튼에 적힌 말
TITLE = "KAU 공지 챗봇"  # 챗봇 화면이 다 뜨면 보이는 말

# 챗봇 화면이 떴는지 보기 (Streamlit은 화면을 안쪽 창(frame)에 넣을 때가 있어서 모두 찾아보기)
def ready(page):
    return any(f.get_by_role("heading", name=TITLE).count() for f in page.frames)

def visit(page):
    page.goto(SITE, wait_until="domcontentloaded", timeout=120_000)
    pressed = False
    for i in range(60):  # 5초씩 최대 5분 기다리기
        if ready(page):
            print("깨웠어요" if pressed else "안 자고 있었어요")
            page.wait_for_timeout(10_000)  # 들어온 것으로 세어지게 조금 머물기
            return True
        button = page.get_by_role("button", name=WAKE)
        if not pressed and button.count():
            button.first.click()
            pressed = True
        page.wait_for_timeout(5_000)
    return False

if __name__ == "__main__":
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ok = visit(browser.new_page())
        browser.close()
    if not ok:
        sys.exit("챗봇 화면이 안 떴어. 사이트를 직접 열어서 확인해 줘")  # 실패로 끝나면 GitHub이 메일로 알려 줘
