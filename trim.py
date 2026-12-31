# 2단계: 목록 페이지 다듬기. 목록 모양이 바뀌면 여기만 고치면 돼
from urllib.parse import urljoin
from bs4 import BeautifulSoup
from bodytrim import notice_id

# 목록 페이지(html) 하나에서 공지마다 글 번호, 주소, 날짜 뽑기
def read_list(html):
    rows = []
    for a in BeautifulSoup(html, "html.parser").select('td.tit a[href*="mode=read"]'):
        url = urljoin("https://kau.ac.kr/kaulife/", a["href"])
        day = a.select_one("li.date")
        rows.append({"id": notice_id(url), "url": url, "date": day.get_text(strip=True) if day else ""})
    return rows
