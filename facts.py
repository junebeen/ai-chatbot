# 글에서 날짜, 시간, 금액, 전화번호, 이메일을 뽑고, 상태를 계산하고, 답을 검사하는 코드 (AI 안 부름)
import re
from datetime import date, datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
DAYS = "월화수목금토일"

def plain(text):
    text = re.sub(r"<[^>]{1,60}>|&nbsp;", " ", text)
    for a, b in (("’", "'"), ("‘", "'"), ("∼", "~"), ("～", "~"), ("–", "-"), ("：", ":")):
        text = text.replace(a, b)
    return text

# 1. 글에 나온 것 모으기. 날짜는 (월, 일), 시간은 (시, 분), 금액은 원
def facts_of(text):
    text = plain(text)
    # 연도를 떼야 "2027. 02. 10."이 2월 10일로 읽혀
    short = re.sub(r"(?<![\d.-])(?:20\d\d|'?(?:1[3-9]|[23]\d)(?=\s*[.년/]\s*(?:0?[1-9]|1[0-2])\s*[.월/]\s*\d{1,2}))\s*(?:[./-]|년)\s*", " ", text)
    dates = set()
    def add(m, d):
        if 1 <= int(m) <= 12 and 1 <= int(d) <= 31:
            dates.add((int(m), int(d)))
    for m, d in re.findall(r"(?<![\d.:])(\d{1,2})\s*(?:[./-]|월)\s*(\d{1,2})(?![\d:])", short):
        add(m, d)
    # "12.8(화) ~ 14(월)"처럼 뒤쪽 달을 줄여 쓴 것
    for m, d, e in re.findall(r"(?<![\d.:])(\d{1,2})\s*(?:[./-]|월)\s*(\d{1,2})(?![\d:])[^\d~\n]{0,12}(?:\d{1,2}\s*[:시]\s*\d{0,2}\s*분?[^\d~\n]{0,6})?[~-]\s*(\d{1,2})(?=\s*(?:일|\.?\s*\(|\.?\s*$|\s))", short, re.M):
        if int(d) <= int(e):
            add(m, e)
    # "7월 1일, 2일" / "1. 20(수), 21(목)"처럼 이어 쓴 것
    for m, rest in re.findall(r"(?<![\d.:])(\d{1,2})\s*(?:월|[./])\s*(\d{1,2}\s*일?\s*(?:\([^)]{1,3}\))?(?:\s*[,·&]\s*\d{1,2}\s*(?:일|\([월화수목금토일]\)))+)", short):
        for d in re.findall(r"\d{1,2}", rest):
            add(m, d)
    times = {(int(h), int(m)) for h, m in re.findall(r"(?<!\d)(\d{1,2})\s*:\s*(\d{2})(?!\d)", text) if int(h) <= 24 and int(m) < 60}
    for half, h, m in re.findall(r"(오전|오후)?\s*(?<!\d)(\d{1,2})\s*시(?!간)(?:\s*(\d{1,2})\s*분)?", text):
        if int(h) <= 24:
            times.add((int(h) + (12 if half == "오후" and int(h) < 12 else 0), int(m or 0)))
    # "08-11시"처럼 앞 시간의 "시"를 줄여 쓴 것
    times |= {(int(h), 0) for h in re.findall(r"(?<![\d.:/-])(\d{1,2})\s*[-~]\s*\d{1,2}\s*시(?!간)", text) if int(h) <= 24}
    for h, m in re.findall(r"(?:오후|PM|pm)\s*(\d{1,2}):(\d{2})", text):
        times.add((int(h) % 12 + 12, int(m)))
    if re.search(r"자정|24:00|24시", text):
        times |= {(24, 0), (0, 0)}
    if "정오" in text:
        times.add((12, 0))
    money = set()
    size = {"": 1, "천": 1000, "만": 10000, "십만": 100000, "백만": 1000000, "천만": 10000000, "억": 100000000}
    for number, unit, rest, thousand in re.findall(r"(\d[\d,]*(?:\.\d+)?)\s*(십만|백만|천만|억|만|천)?\s*(?:(\d[\d,]*)\s*(천)?\s*)?원", text):
        value = float(number.replace(",", "") or 0) * size[unit]
        if rest and unit:
            value += int(rest.replace(",", "") or 0) * (1000 if thousand else 1)
        money.add(int(round(value)))
    phones = {re.sub(r"\D", "", p) for p in re.findall(r"(?<!\d)0\d{1,2}\s*[-).]\s*\d{3,4}\s*[-.]\s*\d{4}(?!\d)", text)}
    mails = {m.lower() for m in re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", text, re.A)}
    return {"dates": dates, "times": times, "money": money, "phones": phones, "mails": mails}

# 2. 오늘 기준 상태 계산하기
def now_kst():
    return datetime.now(KST)

def status(row, now):
    today, clock = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
    start, end = row["start"], row["end"]
    if start and (today < start or (today == start and row["start_time"] and clock < row["start_time"].zfill(5))):
        return "시작 전"
    if end and (today > end or (today == end and row["end_time"] and clock > row["end_time"].zfill(5))):
        return "마감" if row["kind"] in ("신청", "제출", "납부") else "끝남"
    if start and end:
        return "지금 신청 중" if row["kind"] == "신청" else "지금 기간 안"
    if end:
        return "마감 전 (시작일은 안 적힘)"
    return "시작함 (마감일은 안 적힘)"

def day_text(day, clock=""):
    d = date.fromisoformat(day)
    return f"{d.year}. {d.month}. {d.day}.({DAYS[d.weekday()]})" + (" " + clock if clock else "")

def row_text(row, now):
    start = day_text(row["start"], row["start_time"]) if row["start"] else ""
    if row["start"] == row["end"]:
        when = start + (" ~ " + row["end_time"] if row["end_time"] and row["end_time"] != row["start_time"] else "")
    else:
        when = start + " ~ " + (day_text(row["end"], row["end_time"]) if row["end"] else "")
    who = "" if row["actor"] in ("", "학생") else f" [{row['actor']}가 하는 일]"
    return f"{row['what']}: {when.strip()} → {status(row, now)}{who}"

# 질문에 적힌 기간 찾기: "1월 10일부터 15일", "1/10~1/15", "이번 주", "내일" → (첫날, 끝날). 없으면 None
def asked_days(question, now):
    today = now.date()
    monday = today - timedelta(days=today.weekday())
    for word, first, last in (("오늘", today, today), ("내일(?! ?배움)", today + timedelta(days=1), today + timedelta(days=1)),
                              ("모레", today + timedelta(days=2), today + timedelta(days=2)),
                              ("이번 ?주", monday, monday + timedelta(days=6)),
                              ("다음 ?주", monday + timedelta(days=7), monday + timedelta(days=13))):
        if re.search(word, question):
            return str(first), str(last)
    found = re.search(r"(?:(20\d\d)\s*[년.]\s*)?(\d{1,2})\s*[월/.]\s*(\d{1,2})\s*일?\s*(?:부터|에서|[~-])\s*(?:(\d{1,2})\s*[월/.]\s*)?(\d{1,2})\s*일?", question)
    if not found:  # "1월 10일에 마감되는 거"처럼 하루만 물은 것
        one = re.search(r"(?:20\d\d\s*[년.]\s*)?\d{1,2}\s*월\s*(\d{1,2})\s*일", question)
        if one:
            days = asked_days(one.group() + "부터 " + one.group(1) + "일", now)
            if days and re.match(r"\s*(?:쯤|경|전후|즈음)", question[one.end():]):  # "20일쯤"은 앞뒤 3일까지
                first, last = (date.fromisoformat(d) for d in days)
                days = str(first - timedelta(days=3)), str(last + timedelta(days=3))
            return days
        # "1월 일정"은 그 달 전체. "2월 졸업인데 1월에 내야 할"처럼 달이 여러 개면 할 일 바로 앞의 달로 보기
        month = (re.search(r"(?<![\d.])(1[0-2]|[1-9])\s*월\s*(?:초|중순|말)?\s*(?:에|까지|중에)?\s*(?:내야|제출|마감|끝나|시작|일정)", question)
                 or re.search(r"(?<![\d.])(1[0-2]|[1-9])\s*월(?!요일)", question))
        if month and re.search("일정|마감|시작|끝나|내야|제출할|월 ?(?:초|중순|말(?!고))", question):
            m = int(month.group(1))
            y = min((now.year - 1, now.year, now.year + 1), key=lambda y: abs((date(y, m, 15) - today).days))
            first, last = date(y, m, 1), date(y + m // 12, m % 12 + 1, 1) - timedelta(days=1)
            part = re.match(r"\s*월\s*(초|중순|말(?!고))", question[month.end(1):])  # 초는 1~10일, 중순은 11~20일, 말은 21일부터
            if part:
                first = {"초": first, "중순": date(y, m, 11), "말": date(y, m, 21)}[part.group(1)]
                last = {"초": date(y, m, 10), "중순": date(y, m, 20), "말": last}[part.group(1)]
            return str(first), str(last)
        return None
    # "학점 3.5~4.5"는 날짜가 아니야
    if (re.search("학점|평점", question) and not re.search("[월일/]", found.group())):
        return None
    year, m1, d1, m2, d2 = (int(x) if x else 0 for x in found.groups())
    ranges = []
    for y in [year] if year else [now.year - 1, now.year, now.year + 1]:
        try:
            first = date(y, m1, d1)
            last = date(y + (1 if (m2 or m1) < m1 else 0), m2 or m1, d2)
            ranges.append((abs((first - today).days), str(first), str(last)))
        except ValueError:
            pass
    return min(ranges)[1:] if ranges else None  # 연도가 없으면 오늘과 가장 가까운 해로 보기

# 3. 답 검사하기: 답의 날짜, 시간, 금액, 전화번호, 메일이 근거 글에 있는지 + 요일과 상태가 계산과 같은지
WORDS = [("시작 전", r"시작 ?전|시작되지 않|시작하지 않"),
         ("마감", r"마감됨|마감되었|마감됐|마감된|이미 ?(?:마감|끝)|끝났|종료되|기간이 지[나났]"),
         ("진행", r"신청 ?중|접수 ?중|모집 ?중|지금 신청할 수|지금 가능|마감 전")]
NAMES = {"dates": "날짜", "times": "시간", "money": "금액", "phones": "전화번호", "mails": "메일"}

def group(state):
    return "시작 전" if state == "시작 전" else "마감" if state in ("마감", "끝남") else "진행"

def month_day(day):
    return (int(day[5:7]), int(day[8:10])) if day else None

def show(key, x):
    return {"dates": lambda: f"{x[0]}월 {x[1]}일", "times": lambda: f"{x[0]}:{x[1]:02d}", "money": lambda: f"{x:,}원"}.get(key, lambda: x)()

# 표에 "(단위: 원)"이라고만 쓰고 칸에는 숫자만 적은 금액 모으기
def table_money(text):
    found = set()
    for m in re.finditer(r"단위\s*[:：]?\s*(천|만|백만)?\s*원", text):
        size = {"천": 1000, "만": 10000, "백만": 1000000}.get(m[1], 1)
        found |= {int(x.replace(",", "")) * size for x in re.findall(r"(?<![\d,])\d{1,3}(?:,\d{3})+(?![\d,])", text[m.end():m.end() + 800])}
    return found

# 답에 계산식("90,000원 x 7 = 630,000원")이 있으면 맞는지 계산해 보고, 맞는 결과 금액만 모으기
def computed_money(answer, known):
    text = re.sub(r"(\d[\d,]*)\s*만\s*원", lambda m: str(int(m[1].replace(",", "")) * 10000), plain(answer))
    text = re.sub(r"(?<=\d),(?=\d{3})|(?<=\d)\s*(?:원|학점|과목|개월|회|명|번|일)|[*]{2}", "", text)
    text = re.sub(r"\s*[x×X]\s*(?=\d)", " * ", text).replace("÷", "/").replace("−", "-")
    found = set()
    for left, right in re.findall(r"(\d+(?:\s*[-+*/]\s*\d+)+)\s*=\s*(\d+)", text):
        numbers, signs = [int(x) for x in re.findall(r"\d+", left)], re.findall(r"[-+*/]", left)
        # 큰 수는 공지에 있거나 앞에서 계산한 금액이어야 하고, 곱셈과 덧셈이 섞인 식은 안 보기
        if any(x >= 1000 and x not in known | found for x in numbers) or (set(signs) & set("*/") and set(signs) & set("+-")):
            continue
        value = numbers[0]
        for sign, x in zip(signs, numbers[1:]):
            value = value + x if sign == "+" else value - x if sign == "-" else value * x if sign == "*" else value / (x or 1)
        if abs(value - int(right)) < 1:
            found.add(int(right))
    return found

# 반말로 끝난 문장이 있는지 보기
CASUAL = re.compile(r"(?:이야|까지야|거야|돼|있어|없어|않아|몰라|하자|해 줘)(?:[.!~]|[ \t]*$)", re.M)

TONE = "반말로 끝난 문장이 있음. 모두 존댓말로 써"

def problems(answer, ground, rows, now, question=""):
    mine, base, asked = facts_of(answer), facts_of(ground), facts_of(question)
    base["dates"] |= {(now.month, now.day)} | {month_day(d) for r in rows for d in (r["start"], r["end"]) if d}
    base["times"] |= {((h + 12) % 24, m) for h, m in base["times"] if h <= 12}  # "오후 3시"를 15:00로 쓴 것
    base["times"] |= {(h - 12, m) for h, m in base["times"] if h > 12}
    base["money"] |= table_money(plain(ground))
    base["money"] |= computed_money(answer, base["money"] | asked["money"])
    found = [f"{name} {show(key, x)}이(가) 출처 공지에 없음"
             for key, name in NAMES.items() for x in sorted(mine[key] - base[key] - asked[key])]
    # 요일: 연도가 없으면 그 날짜를 가진 일정의 연도로, 일정에도 없으면 작년~내년과 공지에 나온 연도로 보기
    for y, m, d, w in sorted(set(re.findall(r"(?<![\d.])(?:(20\d\d)\s*[.년/-]\s*)?(\d{1,2})\s*[.월/-]\s*(\d{1,2})\s*[.일]*\s*\(([월화수목금토일])\)", plain(answer)))):
        years = {int(y)} if y else {int(x[:4]) for r in rows for x in (r["start"], r["end"]) if month_day(x) == (int(m), int(d))}
        sure = bool(years)
        years = years or {now.year - 1, now.year, now.year + 1} | {int(x) for x in re.findall(r"20[12]\d", ground)}
        right = set()
        for year in years:
            try:
                right.add(DAYS[date(year, int(m), int(d)).weekday()])
            except ValueError:
                pass
        if right and w not in right:
            found.append(f"{m}월 {d}일은 {w}요일이 아님" + (f". 맞는 요일은 {', '.join(sorted(right))}요일" if sure else ""))
    if CASUAL.search(answer):
        found.append(TONE)
    # 달력에 없는 날짜
    for m, d in sorted(set(re.findall(r"(?<!\d)(\d{1,2})월\s*(\d{1,2})일", answer))):
        try:
            date(2028, int(m), int(d))
        except ValueError:
            found.append(f"{m}월 {d}일은 달력에 없는 날짜임")
    # 상태: 날짜와 상태 말이 같은 줄에 있으면, 그 날짜를 가진 일정의 상태와 비교하기
    head = ""
    for line in answer.split("\n"):
        said = [name for name, words in WORDS if re.search(words, line)]
        if re.search("만 남|아직 남|만 가능", line):  # "신청은 마감되었고 제출만 남음"은 아직 할 일이 있다는 말
            said = ["진행"]
        elif re.search(r"신청 ?마감\)", line):  # 줄 끝에 "(신청 마감)"만 덧붙인 것은 어느 일정의 상태인지 알 수 없으니까 넘어가기
            said = ["진행", "마감"]
        days = facts_of(line)["dates"]
        item = line.lstrip().startswith(("-", "*", "•")) and not line.lstrip().startswith("**")
        if not days:
            if line.strip() and not item:
                head = said[0] if len(said) == 1 else ""
            continue
        # "주의사항: 신청 종료 후 7/2까지 취소만 가능" 같은 줄은 규칙을 적은 것이라서 상태를 보지 않기
        if re.match(r"[\s*•-]*(?:주의|유의|불이익|방법|문의)", line) or re.search("불가|취소됩|취소만|삭제|제적|할 수 없", line):
            continue
        if not said and head and item:
            said = [head]
        near = [r for r in rows if month_day(r["end"]) in days or month_day(r["start"]) in days]
        if len(said) == 1 and near and said[0] not in {group(status(r, now)) for r in near}:
            found.append(f"'{line.strip()[:60]}'의 상태가 틀림. 계산한 상태는 " + ", ".join(sorted({status(r, now) for r in near})))
    return found
