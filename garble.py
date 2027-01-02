# AI가 답에 엉뚱한 낱말을 섞거나 시간이나 "또는"을 빠뜨렸는지 보는 코드 (AI 안 부름)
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
    # "신청 공은 아직 올라오지 않았습니다": 깨진 "공지는" 고치기
    text = re.sub(r"(?<![가-힣])공정?은(?= 아직 (?:올라|나오|없))", "공지는", text)
    # "오후 3까지": 빠진 "시" 넣기
    return re.sub(r"((?:오전|오후) ?(?:1[0-2]|[1-9]))(?= ?(?:까지|부터))", r"\1시", text)

# 목록의 칸 정리하기: "지금 신청할 수 있는 것: 없음" 같은 빈 칸은 빼고, 칸 제목에 붙은 "-"는 떼고 굵게 쓰기
SLOT = r"(?:지금 신청할 수 있는 것|지금 접수 중인 것|곧 시작하는 것|마감됐지만 참고할 것|신청은 끝나고 제출만 남은 것|제출만 남은 것)"
# AI에게 보낸 글의 표시("→ 마감 전 (시작일은 안 적힘)", "[제출만 남음]")가 답에 그대로 나오면 떼거나 칸 제목으로 바꾸기
STATE = r"[ \t]*→[ \t]*(?:(시작 전|마감(?! 전)|끝남)|지금 신청 중|지금 기간 안|마감 전|시작함)(?:[ \t]*\((?:시작일|마감일)은 안 적힘\))?(?:[ \t]*\[[^\]\n]{1,20}가 하는 일\])?(?=[ \t]*(?:[,.;/|)*]|$))"
LABELS = {"새로 신청 가능": "지금 신청할 수 있는 것", "제출만 남음": "신청은 끝나고 제출만 남은 것"}
def unlabel(text):
    text = re.sub(STATE, lambda m: f" ({m[1]})" if m[1] else "", text, flags=re.M)
    for label, title in LABELS.items():
        text = re.sub(rf"(?m)^[ \t]*(?:[-•*]+[ \t]*)?[*]*\[?{label}\]?[*]*:?[*]*[ \t]*$", f"**{title}**", text)
        text = re.sub(rf"\[{label}\]:?[ \t]*", f"({label}) ", text)
    return text

def tidy(text):
    text = unlabel(text)
    text = re.sub(rf"(?m)^[ \t]*[-*•]*[ \t]*[*\[]*{SLOT}(?:\s*[/,]\s*{SLOT})*[*\]]*\s*:?\s*\(?없음\)?[.*]*[ \t]*(?:\n|$)", "", text)
    text = re.sub(rf"(?m)^[ \t]*(?:[-•]|\*(?!\*))[ \t]+[*\[]*({SLOT}(?:\([^)\n]*\))?)[*\]]*:?[ \t]*$", r"\n**\1**", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()

# 2. 엉뚱한 글자나 낱말이 섞였는지 보기. near: 출처 공지의 글, known: 모든 공지의 글 (영어는 소문자로)
FOREIGN = re.compile(r"[\u0370-\u10ff\u1200-\u1cff\u3040-\u312f\u3400-\u9fff\uf900-\ufaff\ufffd]+")  # 한글, 영어가 아닌 글자
LOOSE = re.compile(r"(?<![ㄱ-ㅎㅏ-ㅣ])[ㄱ-ㅎㅏ-ㅣ](?![ㄱ-ㅎㅏ-ㅣ])")  # "ㅏ"처럼 혼자 떨어진 글자
# 답을 쓸 때 늘 나오는 풀이말은 공지에 없어도 괜찮아
VERB = re.compile(r"(?:니다|니까|세요|어요|아요|에요|예요|해요|돼요|지만|므로|으며|이며|었고|였고|았고|는데|다면|으면|거나|도록|면서|지|고|서|면|더라도|[어아여해셔]도|했기|게|으신|것뿐만)$")

# "넘긴"처럼 받침만 바뀐 말은 "넘기"로도 찾아보고, 질문의 "합쳐"를 "합친"으로 바꿔 쓴 것도 찾아보기
def root(word):
    return word[0] + chr(ord(word[1]) - (ord(word[1]) - ord("가")) % 28)

def same_start(word, text):
    if (ord(word[1]) - ord("가")) // 588 == 11:  # 첫소리가 ㅇ이면 "들었"과 "들아"처럼 다른 말도 많아서 안 보기
        return False
    first = (ord(word[1]) - ord("가")) // 588 * 588 + ord("가")  # 둘째 글자의 첫소리가 같은 글자들의 시작
    return bool(re.search(f"{word[0]}[{chr(first)}-{chr(first + 587)}]", text))

def strange(text, near, known, question):
    if not re.search("[가-힣]", question):  # 영어나 중국어로 물으면 답도 그 말로 쓰니까 안 보기
        return []
    text, asked = re.sub(r"https?://\S+|[\w.+-]+@[\w.-]+", " ", text), question.lower()
    found = [w for w in FOREIGN.findall(text) + LOOSE.findall(text) if w not in near and w not in question]
    found += [w for w in re.findall(r"[A-Za-z]{3,}", text) if w.lower() not in known and w.lower() not in asked]
    found += [w for w in re.findall(r"(?<![\d가-힣])[가-힣]{2,}", text) if not any(x in known or x in asked for x in (w[:2], root(w), w[1:3] if w[0] == "총" else w[:2])) and not same_start(w, asked) and not VERB.search(w)
              and not (len(w) == 2 and w[1] in "야은는이가을를도만실신힌")]  # "따야", "날은", "쓰실", "적힌"
    return [f"엉뚱한 말 '{w}'이(가) 섞임. 빼거나 바르게 써" for w in dict.fromkeys(found)]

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

# 4. 공지의 "전공 과정 2개 이상 또는 교양 과정 1개"를 둘 다 필요한 것처럼 쓴 줄 찾기
COUNT = r"([가-힣A-Za-z]{3,}) ?(\d+) ?(개|회|학점|점|시간)"
EITHER = re.compile(COUNT + r"[^\n.|\d]{0,15}(?:또는|혹은)[^\n.|\d]{0,20}?" + COUNT)

def lost_or(source, text):
    found = []
    for name1, n1, unit1, name2, n2, unit2 in set(EITHER.findall(source)):
        for line in text.split("\n"):
            both = all(name[-4:] in line and re.search(rf"(?<!\d){n} ?{unit}", line) for name, n, unit in ((name1, n1, unit1), (name2, n2, unit2)))
            if both and not re.search(r"또는|혹은|하나만|중 ?하나|이나|거나|\bor\b", line):
                found.append(f"{name1} {n1}{unit1}, {name2} {n2}{unit2}는 공지에 \"또는\"으로 이어져 있음. 둘 중 하나만 채우면 된다고 써")
    return found

# 5. "2027년 여름"처럼 콕 집어 물었는데 다른 해의 공지로 답하면서, 아직 공지가 없다는 말을 안 한 것 찾기. titles: 출처 공지의 제목들
TERM = re.compile(r"(20\d\d)(?:년|학년도)?\s*-?\s*(?:[12]학기|여름|하계|봄|가을)")

def not_yet(question, text, titles):
    asked = TERM.search(question)
    if not asked or not titles or re.search(r"아직|올라오지 않|공지[가는]? 없", text):
        return []
    years = [re.findall(r"20\d\d", t) for t in titles]
    if any(not y or max(y) >= asked[1] for y in years):  # 제목에 해가 없거나 물은 해의 공지면 괜찮아
        return []
    return [f"출처는 지난 공지인데 그 말이 없음. {asked[0]} 공지는 아직 없다고 먼저 말하고, 지난 공지의 내용은 몇 년도 것인지 밝혀서 써"]
