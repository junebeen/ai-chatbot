import re
from collections import defaultdict

# 학기마다, 달마다 되풀이되는 공지를 "시리즈"로 묶고, 질문에 맞는 것이 위로 오게 하기

DOWN = 0.7  # 같은 시리즈에서 질문의 시기와 안 맞는 공지는 점수를 이만큼만 주기
SEATS = 2            # AI가 본문을 읽는 앞자리에 같은 시리즈는 2개까지만

YEAR = r"(?<!\d)20\d\d\s*(?:학년도|년도|년)?"
DAY = r"(?<!\d)(?:\d{2,4}\s*[./]\s*)?\d{1,2}\s*[./]\s*\d{1,2}\.?(?!\d)|\d{1,2}\s*월(?:\s*\d{1,2}\s*일)?"
TERM = r"[12]\s*학기|하계|동계|여름|겨울|전기|후기"
NOTE = r"수정|재공지|재안내|\([월화수목금토일]\)"

# 1. 제목에서 연도, 날짜, 학기를 빼면 시리즈 이름이 남음 ("1차", "2차"는 서로 다른 공지라 남겨 둠)
def series_name(title):
    for pattern in (DAY, YEAR, TERM, NOTE):
        title = re.sub(pattern, "", title)
    return re.sub(r"[^가-힣a-zA-Z0-9]", "", title)

# 2. 글에 적힌 시기를 모으기: 연도, 학기, 달
def times(text):
    found = {
        "year": {y for y in re.findall(r"(?<!\d)(20\d\d)\s*(?:학년도|년도|년|[.\-])", text)},
        "term": {t[0] for t in re.findall(r"([12]\s*학기)", text)},
        "month": {str(int(m)) for m in re.findall(r"(?<!\d)(\d{1,2})\s*월(?!요일)", text)},
    }
    if re.search("하계|여름", text):
        found["term"].add("여름")
    if re.search("동계|겨울", text):
        found["term"].add("겨울")
    return found

# 3. 공지마다 시리즈 이름, 적힌 시기, 시리즈 안에서 최신인지 적어 두기
def mark_series(data):
    groups = defaultdict(list)
    for n in data:
        n["series"] = series_name(n["title"])
        n["times"] = times(n["title"])
        groups[n["series"]].append(n)
    for group in groups.values():
        newest = max(n["date"] for n in group)
        for n in group:
            n["alone"] = len(group) == 1
            n["newest"] = n["date"] == newest

# 4. 질문에 시기가 있으면 다른 시기 공지를, 없으면 시리즈의 지난 공지를 아래로
def time_weight(n, asked):
    if n["alone"]:
        return 1
    checks = [bool(asked[k] & n["times"][k]) for k in asked if asked[k] and n["times"][k]]
    if checks:
        return 1 if all(checks) else DOWN
    return 1 if n["newest"] else DOWN

# 5. 같은 시리즈가 앞자리를 다 차지하지 않게, 남는 것은 앞자리 바로 뒤로 보내기
def spread(notices, front=8):
    first, later, used = [], [], defaultdict(int)
    for n in notices:
        if len(first) < front and used[n["series"]] < SEATS:
            used[n["series"]] += 1
            first.append(n)
        else:
            later.append(n)
    return first + later
