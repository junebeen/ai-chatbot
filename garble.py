# AI가 답에 엉뚱한 낱말을 섞거나 시간을 빠뜨렸는지 보는 코드 (AI 안 부름)
import re

WEEK = r"(?:\([월화수목금토일]\)|[월화수목금토일]요일)"
CLOCK = r"(?:\d{1,2}\s*:\s*\d{2}|\d{1,2}\s*시)"
# 날짜와 시간 사이에 와도 되는 말
FINE = re.compile(r"[월화수목금토일]요일|오전|오후|낮|밤|저녁|아침|새벽|당일|매일|각각?|및|또는|부터|까지")

# 1. 뜻을 바꾸지 않고 바로 고칠 수 있는 것 고치기. ground: 출처 공지와 질문의 글
def mend(text, ground):
    # "6. 7.(일) 진정 23:59": 날짜와 시간 사이에 공지에 없는 낱말이 끼면 그 낱말만 빼기
    def drop(m):
        word = m[2]
        if FINE.fullmatch(word) or re.search(rf"(?<![가-힣]){word}(?![가-힣])", ground):
            return m[0]
        print("뺀 낱말:", word)
        return m[1] + " "
    text = re.sub(rf"({WEEK})\s+([가-힣]{{1,6}})\s+(?={CLOCK})", drop, text)
    # "오후 3까지": 빠진 "시" 넣기
    return re.sub(r"((?:오전|오후) ?(?:1[0-2]|[1-9]))(?= ?(?:까지|부터))", r"\1시", text)

# 2. 공지에도 질문에도 없는 다른 나라 글자(아랍 글자, 러시아 글자 등)가 섞였는지 보기. 한글, 영어, 한자는 안 봐
def strange(text, ground):
    found = set(re.findall(r"[\u0370-\u1cff\ua800-\uabff]", re.sub(r"[\u1100-\u11ff]", "", text))) - set(ground)
    return [f"엉뚱한 글자 '{''.join(sorted(found))}'이(가) 섞임"] if found else []

# 3. 메모에는 날짜 뒤에 시간이 있는데 답에는 날짜만 있는 것 찾기
DAY = re.compile(rf"(?<![\d.])(?:20\d\d\s*[.년/-]\s*)?(\d{{1,2}})\s*[.월/]\s*(\d{{1,2}})(?![\d:])\s*[.일]*\s*{WEEK}?")
NEXT = re.compile(rf"[^\d\n]{{0,8}}{CLOCK}|\s*(?:자정|정오)")

def days_of(text):
    timed, bare = set(), set()
    for m in DAY.finditer(text):
        month, day = int(m[1]), int(m[2])
        if 1 <= month <= 12 and 1 <= day <= 31:
            (timed if NEXT.match(text, m.end()) else bare).add((month, day))
    return timed, bare

def lost_times(memo, text):
    timed, bare = days_of(memo)
    shown, empty = days_of(text)
    return [f"{m}월 {d}일 뒤에 공지에 적힌 시간이 빠짐. 시간까지 써" for m, d in sorted((timed - bare) & (empty - shown))]
