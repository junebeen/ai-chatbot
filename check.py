# 답이 공지와 맞는지 검사하는 코드 (AI 안 부름)
import re
from datetime import date, timedelta
from facts import DAYS, facts_of, group, month_day, plain, status, whole_won

# 답의 날짜, 시간, 금액, 전화번호, 메일이 근거 글에 있는지 + 요일과 상태가 계산과 같은지
WORDS = [("시작 전", r"시작 ?전|시작되지 않|시작하지 않"),
         ("마감", r"마감됨|마감되었|마감됐|마감된|이미 ?(?:마감|끝)|끝났|종료되|기간이 지[나났]"),
         ("진행", r"신청 ?중|접수 ?중|모집 ?중|지금 신청할 수|지금 가능|마감 전")]
NAMES = {"dates": "날짜", "times": "시간", "money": "금액", "phones": "전화번호", "mails": "메일"}

def show(key, x):
    return {"dates": lambda: f"{x[0]}월 {x[1]}일", "times": lambda: f"{x[0]}:{x[1]:02d}", "money": lambda: f"{x:,}원"}.get(key, lambda: x)()

# "원" 없이 숫자만 적은 금액 모으기: "최대 1,000,000 지급"처럼 쉼표가 있는 큰 수, 표에 "(단위: 원)"이나 "장학금 (원)"이라고 쓴 칸
def bare_money(text):
    found = {int(x.replace(",", "")) for x in re.findall(r"(?<![\d,.])\d{1,3}(?:,\d{3})+(?![\d,])(?!\s*(?:천|만|백만|억|명|인|개|건|점|부|권|장|대|회|시간|자|평|톤|km|m|㎡|%))", text)}
    for m in re.finditer(r"(?:단위\s*[:：]?|[가-힣]\s*\((?=\s*(?:천|만|백만)?\s*원\s*\)))\s*(천|만|백만)?\s*원", text):
        size = {"천": 1000, "만": 10000, "백만": 1000000}.get(m[1], 1)
        found |= {int(x.replace(",", "")) * size for x in re.findall(r"(?<![\d,])\d{1,3}(?:,\d{3})+(?![\d,])", text[m.end():m.end() + 800])}
    return found

# 답과 메모에 적힌 계산식("35,500원 x 3학점 x 2/3", "270,000원 x 0.5", "12,790원 x 33시간")을 직접 계산해서 맞는 금액만 모으기
# 식에 나온 큰 수는 공지나 질문에 있는 금액이거나 앞에서 계산한 금액이어야 해
TIMES = r"[x×X*]\s*\(?\s*\d{1,2}"
NUMBER = r"[( ]*\d+(?:\.\d+)?[ )]*"
SUM = re.compile(rf"{NUMBER}(?:[-+*/]{NUMBER})+")
UNIT = r"(?<=\d)\s*(?:원|점|학점|학기|과목|개월|개|회|명|인|팀|번|일|주|시간|분)(?![가-힣])"

def computed_money(text, known):
    text = re.sub(r"(\d[\d,]*(?:\.\d+)?)\s*만\s*(?:원|(?=\s*[-+x×X*/=)]))", lambda m: str(round(float(m[1].replace(",", "")) * 10000)), whole_won(plain(text)))
    percent = {round(k * int(p) / 100) for k in known for p in re.findall(r"(?<![\d.])(\d{1,2})\s*%", text)}  # "10% 추가 지원 10,000원"처럼 식 없이 쓴 비율
    counts = {(int(n), unit) for n, unit in re.findall(r"(?<![\d.])(\d{1,3})\s*(학점|시간|명|회|개월|일)", text)}
    units = {price * n for unit, price in re.findall(r"1\s*(학점|시간|명|회|개월|일)당\s*(\d[\d,]*)\s*원?", text.replace("1인당", "1명당"))
             for price in [int(price.replace(",", ""))] if price in known for n, same in counts if same == unit}  # "1학점당 90,000원 -> 3학점 270,000원"처럼 곱한 식 없이 쓴 것
    known = known | percent | units
    text = re.sub(r"(?<=[-+(])\s*\d{1,2}\s*%\s*[가-힣][가-힣 ]*(?=\d)", " ", text)
    text = re.sub(r"(\d+(?:\.\d+)?)\s*%", lambda m: f"{float(m[1]) / 100:g}", re.sub(r"(?<=\d),(?=\d{3})|[*]{2}", "", text))
    text = re.sub(rf"({TIMES}) / (\d)", r"\1/\2", re.sub(r"(?<=[\d원]) / (?=\d{1,3}\s*(?:명|팀)?\s*=)", "/", text)).replace(" / ", " ; ")  # "x 2 / 3"과 "500,000원 / 5 ="은 나누기, 그 밖의 " / "는 메모의 구분선
    text = re.sub(r"\s*[x×X]\s*(?=[\d(])", " * ", re.sub(UNIT, "", text)).replace("÷", "/").replace("−", "-")
    text = re.sub(r"(?<=\d)[ ]*\([가-힣 ]+\)|(?<=[-+*(])[ ]*[가-힣][가-힣 ]{0,14}(?=\d)", " ", text)  # "+ 입사비 60,000원"처럼 식에 낀 이름 빼기
    found = set()
    for _ in range(3):  # 앞에서 계산한 금액을 다시 쓴 식도 있으니까 몇 번 더 보기
        for sum_ in SUM.findall(text):
            if sum_.count("(") != sum_.count(")"):  # "(106,500원 x 2/3 = 71,000원)"은 괄호가 한쪽만 잡혀
                sum_ = sum_.strip("() ")
            sum_ = sum_.strip()
            big = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", sum_) if float(x) >= 1000]
            if not big or len(sum_) > 120 or any(x not in known | found for x in big):
                continue
            try:
                found.add(round(eval(sum_, {"__builtins__": {}})))  # SUM에 맞는 숫자와 + - * / ( )만 들어와
            except (SyntaxError, TypeError, ZeroDivisionError, OverflowError):
                pass
    return found | percent | units

# 질문의 날짜(오늘도)에 공지나 질문의 기간을 더하거나 뺀 날짜 모으기 ("3월 10일에 검사" + "4주 후" = 4월 7일)
def computed_dates(asked, ground, now):
    gaps = {int(n) * (7 if unit == "주" else 1) for n, unit in re.findall(r"(?<!\d)(\d{1,3})\s*(일|주)(?:일|간)?\s*(?:후|뒤|이후|전|이전|이내|내|경과|지나)", plain(ground))}
    found = set()
    for m, d in asked:
        for gap in gaps:
            for day in (gap, -gap):
                try:
                    found.add(month_day(str(date(now.year, m, d) + timedelta(day))))
                except ValueError:
                    pass
    return found

# 공지의 일정에서 계산한 날짜 모으기: "시작 1일 전까지", 며칠짜리 교육의 "3일차"
def row_dates(rows, ground):
    before = {int(n) for n in re.findall(r"(?<!\d)(\d{1,2})\s*일\s*(?:이)?전", ground)}
    found = set()
    for r in rows:
        first = date.fromisoformat(r["start"] or r["end"])
        last = date.fromisoformat(r["end"] or r["start"])
        days = [first - timedelta(n) for n in before]
        if re.search(r"\d\s*일차", ground) and (last - first).days <= 7:
            days += [first + timedelta(n) for n in range((last - first).days + 1)]
        found |= {(d.month, d.day) for d in days}
    return found

# 반말로 끝난 문장이 있는지 보기
CASUAL = re.compile(r"(?:이야|까지야|거야|돼|있어|없어|않아|몰라|하자|해 줘)(?:[.!~]|[ \t]*$)", re.M)

TONE = "반말로 끝난 문장이 있음. 모두 존댓말로 써"

# whole: 메모와 답 전체 (답을 한 줄씩 볼 때도 계산식은 전체에서 찾게)
def problems(answer, ground, rows, now, question="", whole=""):
    mine, base, asked = facts_of(answer), facts_of(ground), facts_of(question)
    mine["dates"] = facts_of(re.sub(rf"({TIMES})\s*/\s*\d{{1,2}}", r"\1", answer))["dates"]  # "x 2/3"은 2월 3일이 아님
    asked["times"] |= {(h + 12, m) for h, m in asked["times"] if h < 12}  # "오후 1시랑 3시"의 3시는 15:00
    base["dates"] |= computed_dates(asked["dates"], ground + question, now) | row_dates(rows, ground)
    base["dates"] |= {(now.month, now.day)} | {month_day(d) for r in rows for d in (r["start"], r["end"]) if d}
    base["times"] |= {((h + 12) % 24, m) for h, m in base["times"] if h <= 12}  # "오후 3시"를 15:00로 쓴 것
    base["times"] |= {(h - 12, m) for h, m in base["times"] if h > 12}
    base["money"] |= bare_money(plain(ground))
    base["money"] |= computed_money(whole or answer, base["money"] | asked["money"])
    found = [f"{name} {show(key, x)}이(가) 출처 공지에 없음"
             for key, name in NAMES.items() for x in sorted(mine[key] - base[key] - asked[key] - {0})]  # "0원"은 환불이 없다는 말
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
        if re.search("만 남|아직 남|(?<!까지)만 가능(?!했)", line):  # "신청은 마감되었고 제출만 남음"은 아직 할 일이 있다는 말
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
        if re.search(r"(?:중|전)이(?:던|었)", line) and said != ["마감"]:  # "6월 10일에 접수 중이던 것"은 지난날 이야기라서 오늘 상태와 견주지 않기
            continue
        if len(said) == 1 and near and said[0] not in {group(status(r, now)) for r in near}:
            found.append(f"'{line.strip()[:60]}'의 상태가 틀림. 계산한 상태는 " + ", ".join(sorted({status(r, now) for r in near})))
    return found
