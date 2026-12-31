import json  # ★ 뽑은 공지를 JSON 파일로 저장하는 도구 (파이썬 기본)
from bs4 import BeautifulSoup #html에서 골라내는 도구
import glob # 파일 이름 찾기
# 맨 위 import 줄들 아래에 추가
from urllib.parse import urljoin #온전한 url로 만들기

files = glob.glob("data/list_*/*.html")# crawl에서 긁어온 html 목록
print(files) #확인용
trimnotices = []# 뽑은 공지를 모을 빈 바구니(리스트)
seen = set()  #이미 모은 공지 패스용도 중복 허용안함

# 파일마다 반복
for file in files:
    with open(file, encoding="utf-8") as f:  # 여기서 파일을 열고
        html = f.read()  # 읽음

    # html을 정리해서 구조를 이용하기 편하게 정리 + 검색 기능 -> BeautifulSoup (핸들)
    # 글자를 읽어 구조 알아내기 -> parser (엔진)
    soup = BeautifulSoup(html, "html.parser")
    links = soup.select('a[href*="mode=read"]')  # href에 mode=read가 들어간 거만 고른다
    print("====", file, len(links), "개 ====")  # 디버깅용: 파일별로 몇 개 찾았는지

    for a in links: # 공지 링크마다 반복
        # 이미 읽은건 넘어가기
        if a["href"] in seen:
            continue
        seen.add(a["href"])
        # 공지 하나를 딕셔너리로 묶기
        notice = {
            "title": a.get_text(strip=True),
            "url": urljoin("https://kau.ac.kr/kaulife/", a["href"]),   # 여기만 변경
        }
        trimnotices.append(notice)  #  바구니에 공지 하나 추가

# 반복이 다 끝난 뒤 한 번만 저장 (그래서 들여쓰기 0칸) 저장하기 전에도 모아지긴함
with open("data/notices.json", "w", encoding="utf-8") as f:  # notices.json을 쓰기 모드로 열기
    json.dump(trimnotices, f, ensure_ascii=False, indent=2)  # 한글 그대로, 보기 좋게 저장 ensure_ascii=False 사람이 알아볼 수 있게, indent들여쓰기

print("총", len(trimnotices), "개 저장 완료")