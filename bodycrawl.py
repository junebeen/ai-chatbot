# 3단계: 공지를 하나씩 열어서 본문 가져오기 (본문 다듬기는 bodytrim.py가 해)
import hashlib
import os #os에서 동작
from datetime import date, timedelta
from bs4 import BeautifulSoup #html에서 골라내는 도구
from bodytrim import read_page
from crawl import get
from privacy import hide_people_lines

RECHECK_DAYS = 14  # 최근 14일 공지는 내용이 바뀌었는지 다시 보기
PAGES = "data/pages/"
IMAGE_TEXT = "data/image_text/"

# 이 공지의 이미지를 읽어 둔 글자가 있는지
def image_done(id):
    return os.path.exists(IMAGE_TEXT + id + ".txt")

# 열어 볼 공지 고르기: 새 공지 + 목록에서 본 공지 + 최근 공지 + 이미지를 아직 못 읽은 공지
def choose(links, known):
    recent = str(date.today() - timedelta(days=RECHECK_DAYS))
    chosen = dict(links)
    for id, n in known.items():
        if n["date"] >= recent or (n["has_image"] and not image_done(id)):
            chosen[id] = n["url"]
    return chosen

# 이미지 주소들을 짧은 표시로 바꾸기 (이미지가 바뀌었는지 보려고)
def image_mark(html):
    images = BeautifulSoup(html, "html.parser").select(".view_conts img")
    return hashlib.sha256("\n".join(i.get("src", "") for i in images).encode()).hexdigest()[:16] if images else ""

# 공지 하나를 열어서 다듬기: (공지, 페이지 html)
def open_notice(url):
    html = get(url) # 접속해서 가져오기
    n = read_page(html, url)
    n["body"] = hide_people_lines(n["body"])
    n["image_mark"] = image_mark(html)
    return n, html

# 이미지를 읽어야 하는 공지만 페이지를 저장해 두기 (imageread.py가 여기서 이미지를 찾아)
def keep_page(n, html):
    if n["has_image"] and not image_done(n["id"]):
        os.makedirs(PAGES, exist_ok=True) #폴더만들기
        # 파일 이름 (예: data/pages/notice_11634.html)
        with open(PAGES + n["id"] + ".html", "w", encoding="utf-8") as f:
            f.write(html)
