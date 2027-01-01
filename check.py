# 답이 공지와 맞는지 검사하는 코드 (AI 안 부름)
import re
from datetime import date
from facts import DAYS, facts_of, group, month_day, plain, status

# 답의 날짜, 시간, 금액, 전화번호, 메일이 근거 글에 있는지 + 요일과 상태가 계산과 같은지
WORDS = [("시작 전", r"시작 ?전|시작되지 않|시작하지 않"),
         ("마감", r"마감됨|마감되었|마감됐|마감된|이미 ?(?:마감|끝)|끝났|종료되|기간이 지[나났]"),
         ("진행", r"신청 ?중|접수 ?중|모집 ?중|지금 신청할 수|지금 가능|마감 전")]
NAMES = {"dates": "날짜", "times": "시간", "money": "금액", "phones": "전화번호", "mails": "메일"}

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
