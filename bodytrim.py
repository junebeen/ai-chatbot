from bs4 import BeautifulSoup #html에서 골라내는 도구
from urllib.parse import urljoin, urlparse, parse_qs 

# 1. 글 번호 만들기 (예: notice_11634)
def notice_id(url):
    parsed = urlparse(url)
    board = parsed.path.split("/")[-1].replace(".php", "")
    seq = parse_qs(parsed.query)["seq"][0] #왼쪽에서 오른쪽으로 한 단계씩 글자를 깎기
    return board + "_" + seq

# 2. 공지 페이지(html) 하나에서 필요한 것만 뽑기. 학교 사이트 모양이 바뀌면 여기만 고치면 돼
def read_page(html, url):
    soup = BeautifulSoup(html, "html.parser")

    # 제목, 날짜, 부서 뽑기
    title = soup.select_one(".view_header h4").get_text(strip=True)
    date = soup.select_one("li.date").get_text(strip=True).replace("작성일", "")
    dept = soup.select_one("li.writer").get_text(strip=True).replace("작성자", "")

    # 본문 뽑기
    content = soup.select_one(".view_conts")
    for tag in content.select("p, br, td"):
        tag.append("\n")
    lines = []
    for line in content.get_text().splitlines():
        if line.strip():
            lines.append(line.strip())
    body = "\n".join(lines)

    # 첨부파일 뽑기
    files = []
    for a in soup.select("li.attatch a"):
        files.append({"name": a.get_text(strip=True), "url": urljoin(url, a["href"])})

    # 하나로 묶어서 돌려주기
    return {
        "id": notice_id(url),
        "title": title,
        "date": date,
        "dept": dept,
        "url": url,
        "body": body,
        "files": files,
        "has_image": len(content.select("img")) > 0,
    }
