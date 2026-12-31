# 1단계: 게시판 목록 가져오기
import sys
import time #시간
import requests #웹페이지 받아오기
from trim import read_list

# url들이고 여기서 뽑아옴. 게시판을 추가하고싶으면 여기에 아래로 넣으면 됨 (시작점)
BOARDS = [
    "https://kau.ac.kr/kaulife/notice.php?code=s1101&page=",
    "https://kau.ac.kr/kaulife/acdnoti.php?code=s1201&page=",
]
MOST_PAGES = 10  # 목록은 새 공지가 없는 쪽이 나올 때까지, 많아도 10쪽까지
MOST_OLD_PAGES = 60  # 예전 공지까지 모을 때는 60쪽까지
WAIT = 1  # 학교 사이트에 부담을 안 주려고 1초씩 쉬기

# 페이지 하나 받아오기 (bodycrawl.py도 같이 써)
def get(url):
    page = requests.get(url, timeout=20) #page에 url에서 가져온 모든 정보 저장
    page.raise_for_status()
    time.sleep(WAIT)
    return page.text #page.text에 html이 들어 있음

# 게시판 목록을 넘기면서 공지 주소 모으기: {글 번호: 주소}
# since(예: "2026-01-01")가 있으면 그날 이후 공지를 모두, 없으면 새 공지가 없는 쪽이 나올 때까지만
def find_links(known, since=""):
    links = {}
    for board in BOARDS: #게시판을 하나씩 꺼내 반복. python은 반복시작이랑 관계없이 다하면 끝임
        for page in range(1, (MOST_OLD_PAGES if since else MOST_PAGES) + 1):
            rows = read_list(get(board + str(page)))
            if page == 1 and not rows:
                sys.exit("목록에서 공지를 하나도 못 찾았어. 학교 사이트 모양이 바뀐 것 같아: " + board)
            found = {row["id"]: row["url"] for row in rows if row["date"] >= since}
            new = [id for id in found if id not in known and id not in links]
            links.update(found)
            if since:
                done = not found or max(row["date"] for row in rows) < since
            else:
                done = not new
            if done:
                break
    return links
