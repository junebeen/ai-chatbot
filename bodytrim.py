import json
from bs4 import BeautifulSoup #html에서 골라내는 도구
from urllib.parse import urljoin, urlparse, parse_qs 

# 1. 공지 목록 불러오기
with open("data/notices.json", encoding="utf-8") as f:
    notices = json.load(f)

result = []
seen = set()

for n in notices:
    url = n["url"]

    # 2. 글 번호 만들기 (예: notice_11634)
    parsed = urlparse(url)
    board = parsed.path.split("/")[-1].replace(".php", "")
    seq = parse_qs(parsed.query)["seq"][0]
    notice_id = board + "_" + seq

    if notice_id in seen:
        continue
    seen.add(notice_id)

    # 3. 저장해 둔 원본 열기
    with open("data/pages/" + notice_id + ".html", encoding="utf-8") as f:
        soup = BeautifulSoup(f.read(), "html.parser")

    # 4. 제목, 날짜, 부서 뽑기
    title = soup.select_one(".view_header h4").get_text(strip=True)
    date = soup.select_one("li.date").get_text(strip=True).replace("작성일", "")
    dept = soup.select_one("li.writer").get_text(strip=True).replace("작성자", "")

    # 5. 본문 뽑기
    content = soup.select_one(".view_conts")
    for tag in content.select("p, br, td"):
        tag.append("\n")
    lines = []
    for line in content.get_text().splitlines():
        if line.strip():
            lines.append(line.strip())
    body = "\n".join(lines)

    # 6. 첨부파일 뽑기
    files = []
    for a in soup.select("li.attatch a"):
        files.append({"name": a.get_text(strip=True), "url": urljoin(url, a["href"])})

    # 7. 하나로 묶어서 담기
    result.append({
        "id": notice_id,
        "title": title,
        "date": date,
        "dept": dept,
        "url": url,
        "body": body,
        "files": files,
        "has_image": len(content.select("img")) > 0,
    })

# 8. 파일로 저장하기
with open("data/data.json", "w", encoding="utf-8") as f:
    json.dump(result, f, ensure_ascii=False, indent=2)
print("총", len(result), "개 저장 완료")

# 9. 본문이 빈 공지 세기
empty = 0
for r in result:
    if r["body"] == "":
        empty = empty + 1
print("본문이 빈 공지:", empty, "개")