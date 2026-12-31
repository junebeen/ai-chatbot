# 2단계: 목록 페이지 다듬기. 목록 모양이 바뀌면 여기만 고치면 돼
from urllib.parse import urljoin #온전한 url로 만들기
from bs4 import BeautifulSoup #html에서 골라내는 도구
from bodytrim import notice_id

# 목록 페이지(html) 하나에서 공지마다 글 번호, 주소, 날짜 뽑기
def read_list(html):
    rows = [] # 뽑은 공지를 모을 빈 바구니(리스트)

    # html을 정리해서 구조를 이용하기 편하게 정리 + 검색 기능 -> BeautifulSoup (핸들)
    # 글자를 읽어 구조 알아내기 -> parser (엔진)
    soup = BeautifulSoup(html, "html.parser")
    links = soup.select('td.tit a[href*="mode=read"]')  # href에 mode=read가 들어간 거만 고른다

    for a in links: # 공지 링크마다 반복
        url = urljoin("https://kau.ac.kr/kaulife/", a["href"])
        day = a.select_one("li.date")
        # 공지 하나를 딕셔너리로 묶기
        row = {
            "id": notice_id(url),
            "url": url,
            "date": day.get_text(strip=True) if day else "",
        }
        rows.append(row)  # 바구니에 공지 하나 추가
    return rows
