# 새로 올라온 공지와 내용이 바뀐 공지만 가져와서 data/data.json에 넣기
# 하는 일은 파일마다 나뉘어 있고, 여기서는 순서대로 부르기만 해:
#   crawl.py(목록 가져오기) + trim.py(목록 다듬기) → bodycrawl.py(본문 가져오기) + bodytrim.py(본문 다듬기) → merge.py(합치기)
# 예전 공지까지 한꺼번에 모으려면 날짜를 붙이기: python collect.py 2026-01-01
import json #공지를 JSON 파일로 저장하는 도구 (파이썬 기본)
import os #os에서 동작
import sys
from bodycrawl import choose, keep_page, open_notice
from crawl import find_links
from merge import forget_image, merge

DATA = "data/data.json"
IMAGE_MISSING = "data/image_missing.json"

def load(name):
    with open(name, encoding="utf-8") as f:
        return json.load(f) #책펴기

def save(known):
    with open(DATA, "w", encoding="utf-8") as f:
        json.dump(list(known.values()), f, ensure_ascii=False, indent=2)  # 한글 그대로, 보기 좋게 저장. ensure_ascii=False 사람이 알아볼 수 있게, indent 들여쓰기

def main():
    since = sys.argv[1] if len(sys.argv) > 1 else ""
    known = {n["id"]: n for n in load(DATA)}
    missing = load(IMAGE_MISSING) if os.path.exists(IMAGE_MISSING) else {}  # 전에 못 읽은 이미지가 있는 공지

    # 1. 목록에서 공지 주소를 모으고, 열어 볼 공지 고르기
    chosen = choose(find_links(known, since), known)
    print("열어 볼 공지:", len(chosen), "개")

    # 2. 하나씩 열어서 합치기. 하나가 안 열리면 넘어가고, 3번 이어서 안 열리면 멈추기
    failed = 0
    for i, (id, url) in enumerate(chosen.items(), start=1):
        try:
            new, html = open_notice(url)
        except Exception as e:
            print("못 연 공지:", id, type(e).__name__)
            failed += 1
            if failed == 3:
                sys.exit("3번 이어서 못 열어서 멈췄어. 학교 사이트가 막혔거나 모양이 바뀐 것 같아.")
            continue
        failed = 0
        known[id], what = merge(new, known.get(id))
        if id in missing:
            forget_image(id)  # 못 읽은 이미지는 다시 읽어 보기
        if what:
            print(what + ":", new["date"], new["title"])
        keep_page(new, html)
        if i % 50 == 0:
            save(known)
            print(i, "/", len(chosen), flush=True)

    # 3. 저장하기
    save(known)

if __name__ == "__main__":
    main()
