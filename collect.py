# 새로 올라온 공지와 내용이 바뀐 공지만 가져와서 data/data.json에 넣기
# 예전 공지까지 한꺼번에 모으려면 날짜를 붙이기: python collect.py 2026-01-01
# 첨부, 이미지, 카드, 검색용 숫자는 다음 단계 파일들이 채워 (순서는 update.py에 있어)
import hashlib
import json
import os
import sys
import time
from datetime import date, timedelta
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup
from bodytrim import notice_id, read_page
from privacy import hide_people_lines

# 게시판을 늘리고 싶으면 여기에 한 줄 추가하기
BOARDS = [
    "https://kau.ac.kr/kaulife/notice.php?code=s1101&page=",
    "https://kau.ac.kr/kaulife/acdnoti.php?code=s1201&page=",
]
MOST_PAGES = 10  # 목록은 새 공지가 없는 쪽이 나올 때까지, 많아도 10쪽까지
MOST_OLD_PAGES = 60  # 예전 공지까지 모을 때는 60쪽까지
RECHECK_DAYS = 14  # 최근 14일 공지는 내용이 바뀌었는지 다시 보기
WAIT = 1  # 학교 사이트에 부담을 안 주려고 1초씩 쉬기

DATA = "data/data.json"
PAGES = "data/pages/"
IMAGE_TEXT = "data/image_text/"
IMAGE_MISSING = "data/image_missing.json"

def get(url):
    page = requests.get(url, timeout=20)
    page.raise_for_status()
    time.sleep(WAIT)
    return page.text

# 1. 게시판 목록에서 공지 주소 모으기: {글 번호: 주소}
# since(예: "2026-01-01")가 있으면 그날 이후 공지를 모두, 없으면 새 공지가 없는 쪽이 나올 때까지만
def find_links(known, since=""):
    links = {}
    for board in BOARDS:
        for page in range(1, (MOST_OLD_PAGES if since else MOST_PAGES) + 1):
            soup = BeautifulSoup(get(board + str(page)), "html.parser")
            found, days = {}, []
            for a in soup.select('td.tit a[href*="mode=read"]'):
                url = urljoin("https://kau.ac.kr/kaulife/", a["href"])
                day = a.select_one("li.date")
                days.append(day.get_text(strip=True) if day else "")
                if days[-1] >= since:
                    found[notice_id(url)] = url
            if page == 1 and not days:
                sys.exit("목록에서 공지를 하나도 못 찾았어. 학교 사이트 모양이 바뀐 것 같아: " + board)
            new = [id for id in found if id not in known and id not in links]
            links.update(found)
            if (not found or max(days) < since) if since else not new:
                break
    return links

# 2. 열어 볼 공지 고르기: 새 공지 + 목록 첫 쪽에 보이는 공지 + 최근 공지 + 이미지를 아직 못 읽은 공지
def choose(links, known):
    recent = str(date.today() - timedelta(days=RECHECK_DAYS))
    chosen = dict(links)
    for id, n in known.items():
        unread = n["has_image"] and not os.path.exists(IMAGE_TEXT + id + ".txt")
        if n["date"] >= recent or unread:
            chosen[id] = n["url"]
    return chosen

# 3. 이미지 글자 파일을 지우면 imageread.py가 다시 읽어
def forget_image(id):
    if os.path.exists(IMAGE_TEXT + id + ".txt"):
        os.remove(IMAGE_TEXT + id + ".txt")

# 이미지 주소들을 짧은 표시로 바꾸기 (이미지가 바뀌었는지 보려고)
def image_mark(html):
    images = BeautifulSoup(html, "html.parser").select(".view_conts img")
    return hashlib.sha256("\n".join(i.get("src", "") for i in images).encode()).hexdigest()[:16] if images else ""

# 4. 새로 읽은 공지와 전에 있던 공지를 비교해서 합치기: (합친 공지, "새 공지"나 "바뀐 공지"나 "")
def merge(new, old):
    if not old:
        return new, "새 공지"
    new["url"] = old["url"]
    same_files = new["files"] == old["files"]
    same_image = new["has_image"] == old["has_image"] and old.get("image_mark", new["image_mark"]) == new["image_mark"]
    changed = not (same_files and same_image) or any(new[k] != old[k] for k in ("title", "date", "dept", "body"))
    # 안 바뀐 첨부와 이미지는 전에 읽은 글자를 그대로 쓰기
    if same_files:
        new.update({k: old[k] for k in ("file_text", "file_failed") if k in old})
    if same_image:
        new.update({k: old[k] for k in ("image_text", "image_missing") if k in old})
    else:
        forget_image(new["id"])
    return new, "바뀐 공지" if changed else ""

def save(known):
    with open(DATA, "w", encoding="utf-8") as f:
        json.dump(list(known.values()), f, ensure_ascii=False, indent=2)

def main():
    since = sys.argv[1] if len(sys.argv) > 1 else ""
    with open(DATA, encoding="utf-8") as f:
        known = {n["id"]: n for n in json.load(f)}
    missing = {}
    if os.path.exists(IMAGE_MISSING):
        with open(IMAGE_MISSING, encoding="utf-8") as f:
            missing = json.load(f)
    os.makedirs(PAGES, exist_ok=True)

    # 5. 하나씩 열어 보기. 하나가 안 열리면 넘어가고, 3번 이어서 안 열리면 멈추기
    failed = 0
    chosen = choose(find_links(known, since), known)
    print("열어 볼 공지:", len(chosen), "개")
    for i, (id, url) in enumerate(chosen.items(), start=1):
        try:
            html = get(url)
            new = read_page(html, url)
            new["body"] = hide_people_lines(new["body"])
        except Exception as e:
            print("못 연 공지:", id, type(e).__name__)
            failed += 1
            if failed == 3:
                sys.exit("3번 이어서 못 열어서 멈췄어. 학교 사이트가 막혔거나 모양이 바뀐 것 같아.")
            continue
        failed = 0
        new["image_mark"] = image_mark(html)
        known[id], what = merge(new, known.get(id))
        # 전에 못 읽은 이미지가 있으면 다시 읽어 보기
        if id in missing:
            forget_image(id)
        if what:
            print(what + ":", new["date"], new["title"])
        # 이미지를 읽어야 하는 공지만 페이지를 저장해 두기 (imageread.py가 여기서 이미지를 찾아)
        if new["has_image"] and not os.path.exists(IMAGE_TEXT + id + ".txt"):
            with open(PAGES + id + ".html", "w", encoding="utf-8") as f:
                f.write(html)
        if i % 50 == 0:
            save(known)
            print(i, "/", len(chosen), flush=True)
    save(known)

if __name__ == "__main__":
    main()
