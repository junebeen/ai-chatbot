import json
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

# 3. 처음 한 번만: 저장해 둔 페이지 전부로 data.json 만들기
# (다시 실행하면 이미지와 첨부 글자가 빠져. 새 공지는 update.py로 가져와)
def main():
    with open("data/notices.json", encoding="utf-8") as f:
        notices = json.load(f)

    result = []
    seen = set()
    for n in notices:
        name = notice_id(n["url"])
        if name in seen:
            continue
        seen.add(name)
        with open("data/pages/" + name + ".html", encoding="utf-8") as f:
            result.append(read_page(f.read(), n["url"]))

    with open("data/data.json", "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print("총", len(result), "개 저장 완료")
    print("본문이 빈 공지:", sum(r["body"] == "" for r in result), "개")

if __name__ == "__main__":
    main()
