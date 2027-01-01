# 답하기에 더한 기능 모음 (사이트에서만 써. AI 안 부름. 채점용 API와 answer.py는 이 파일을 안 써)
#   1. 되묻기 ask_back: 모호한 질문이면 버튼으로 다시 묻기
#   2. 이어서 물어보기 follow_ups: 답 아래에 다음 질문 버튼
#   3. 예상 질문 suggest: 글자를 치는 동안 질문 칸 위에 3개까지 보여 주기 (띄우는 부분은 answer_add.js)
# 1과 2가 돌려주는 것: {"text": 안내 말, "options": [(버튼 글자, 누르면 보낼 질문)], "first": 답 없이 바로 되물을지} 또는 None
import functools
import re
from datetime import date, timedelta
import streamlit as st
from facts import asked_days, group, status
from shorten import many

# ---------- 함께 쓰는 것 ----------
# 더한 기능에서 오류가 나도 답은 나가야 하니까, 오류는 적어만 두고 넘어가기
def skip_error(job):
    @functools.wraps(job)
    def run(*args, **kwargs):
        try:
            return job(*args, **kwargs)
        except Exception as e:
            print(job.__name__, "실패:", type(e).__name__, e)
    return run

def full_text(notice):
    return notice["body"] + notice.get("image_text", "") + notice.get("file_text", "")

# 제목에 이 주제가 있는 공지
def about(topic, notices):
    key = {"기숙사": "생활관"}.get(topic, topic).replace(" ", "")
    return [n for n in notices if key in n["title"].replace(" ", "")]

# 학생이 신청하는 일정만
def applies(notice, card_of):
    return [r for r in card_of(notice)["rows"] if r["kind"] == "신청" and r["actor"] in ("", "학생")]

# 공지 제목에서 이름만 남기기: "2027학년도 1학기 휴학 신청 안내" → "휴학 신청"
def title_name(title):
    name = re.sub(r"\([^)]*\)|\[[^\]]*\]|[★♣「」『』<>♥◆■※!]", " ", title)
    name = re.sub(r"(?:20)?\d\d(?:학년도|년도|년|-)|[1-4]학기|제?[1-4]차|제(?=\s)", " ", name)
    name = re.sub(r"(?:관련|일정 및 절차)?\s*(?:안내문?|공고|알림|공지)(?=\s|$)|(?:모집|개최|실시|선발|운영|참여자|참가자|제출)?\s*(?:안내|공고)(?=\s|$)", " ", name)
    name = re.sub(r"\s+", " ", name)
    return re.sub(r"\s*(?:기간|일정) 및 (?:방법|절차)$", "", name).strip(" -~/,")

# ---------- 1. 되묻기 ----------
MOST = 4  # 버튼은 4개까지

# 무엇을 묻는지 알려 주는 말. 이 말이 있으면 "언제", "어떻게"처럼 묻는 것이 분명한 질문이야
ASPECT = (r"언제|며칠|몇|까지|부터|기간|마감|일정|날짜|시간|방법|어떻게|어디|장소|대상|자격|조건|누가|누구|얼마|금액|비용|서류|준비물|뭐|무엇|뭘|무슨|어떤|"
          r"되나|되니|돼|될까|가능|할 ?수|있어|있나|있을까|없어|왜|결과|발표|차이|문의|전화|번호|하려면|해야|취소|목록|추천|나와|나왔")
# 주제가 아닌 말. 묻는 말과 이 말을 빼고 남는 것이 주제야
EMPTY = (r"신청|접수|제출|모집|지원|공지|안내|내용|정보|관련|대해서?|알려 ?줘요?|알려 ?주세요|알고 ?싶\w*|궁금\w*|찾아 ?줘|보여 ?줘|좀|그거|그건|이거|이건|저거|그게|이게|"
         r"싶어|싶은데|싶어요|지금|현재|이번|올해|하는|하고|할|해|나|내|제|저|거|것|게|건|야|이야|예요|이에요|인가요?|인데|나요|죠|요|은|는|이|가|을|를|에|의|도|로|으로")
HELLO = r"안녕|하이|고마|감사|반가|테스트|누구"

def topic_of(question):
    words = re.sub(r"[^\w\s]", " ", question).split()
    left = []
    for word in words:
        if re.fullmatch(rf"(?:{ASPECT}|{EMPTY})+", word):
            continue
        # "장학금은", "휴학에"처럼 끝에 붙은 말 떼기
        left.append(re.sub(r"(?<=[가-힣]{2})(?:은|는|을|를|에|의|도|으로|이랑|랑)$", "", word))
    return " ".join(left)

@skip_error
def ask_back(question, notices, card_of, now, talking=False):
    if not re.search("[가-힣]", question) or re.search(HELLO, question):
        return None
    topic = topic_of(question)
    if topic:
        return ask_more(question, topic, notices, card_of)
    # 앞 대화가 있으면 그 이야기를 이어서 묻는 것이니까 안 되묻기
    if talking or many(question) or asked_days(question, now) or not re.search("신청|접수|제출|모집|마감|언제|기간", question):
        return None
    return ask_topic(notices, card_of, now)

# 주제가 없는 질문 ("신청 언제까지야?"): 곧 마감되는 신청을 보여 주고 고르게 하기
def ask_topic(notices, card_of, now):
    open_rows = [r for n in notices if card_of(n)["owner"] != "외부" and "학점교류" not in n["title"]
                 for r in applies(n, card_of) if r["end"] and group(status(r, now)) == "진행"]
    names = []
    for r in sorted(open_rows, key=lambda r: r["end"]):
        name = re.sub(r"^20\d\d학년도\s*(?:\d학기\s*)?|\s*(?:프로그램\s*)?(?:참가|이수\s*)?\s*신청$", "", r["what"]).strip()
        if 2 <= len(name) <= 22 and name not in names and not re.search("취소|평가", r["what"]):
            names.append(name)
    if not names:
        return None
    return {"text": "무엇에 대한 질문인가요? 지금 신청 중인 것 가운데 마감이 가까운 것들이에요. 여기에 없으면 이름을 넣어서 다시 물어봐 주세요.",
            "options": [(name, f"{name} 신청 기간이랑 방법 알려줘") for name in names[:MOST]], "first": True}

# 주제만 있는 질문 ("장학금", "휴학 알려줘"): 답을 먼저 하고, 더 알고 싶은 것을 고르게 하기
def ask_more(question, topic, notices, card_of):
    found = about(topic, notices)
    if not found or re.search(ASPECT, question) or len(topic) > 12 or len(topic.split()) > 2:
        return None
    apply = topic if topic.endswith("신청") else topic + " 신청"
    if any(r["kind"] == "신청" for n in found for r in card_of(n)["rows"]):
        options = [("신청 기간", f"{apply} 기간은 언제야?"), ("신청 방법", f"{apply}은 어떻게 해?"), ("대상과 조건", f"{apply} 대상과 조건이 뭐야?")]
    else:
        options = [("일정", f"{topic} 일정이 언제야?"), ("방법", f"{topic} 방법이 어떻게 돼?")]
    options.append(("문의처", f"{topic} 문의는 어디로 해?"))
    return {"text": f"{topic}에 대해 더 알고 싶은 것을 골라 주세요.", "options": options, "first": False}

# ---------- 2. 이어서 물어보기 ----------
# (공지에서 찾을 말, 질문에 있으면 이미 물은 것, 버튼 글자, 누르면 보낼 질문)
ASKS = [("기간", "언제|며칠|까지|부터|기간|마감|일정|날짜", "신청 기간", "{} 언제부터 언제까지야?"),
        ("방법", "방법|어떻게|어디|하려면|절차", "신청 방법", "{} 방법 알려줘"),
        ("대상", "대상|자격|조건|누가|누구|되나|돼|가능", "대상과 조건", "{} 대상과 조건이 뭐야?"),
        ("서류", "서류|준비물|뭐 내|제출", "필요한 서류", "{} 필요한 서류가 뭐야?"),
        ("문의", "문의|전화|번호|연락", "문의처", "{} 문의는 어디로 해?")]

@skip_error
def follow_ups(question, text, sources, notices):
    if not sources or not re.search("[가-힣]", question) or re.match("공지에서 찾지 못했|정확한 내용을 확인하지", text):
        return None
    names = list(dict.fromkeys(title_name(s["title"]) for s in sources))
    names = [name for name in names if 2 <= len(name) <= 24 and not re.search("명단|확정자|합격자", name)]
    if not names:
        return None
    if len(names) >= 2:  # 여러 개를 알려 준 답이면 그중 하나를 골라 자세히 묻기
        return {"text": "자세히 보고 싶은 것이 있나요?", "options": [(name, f"{name} 기간이랑 방법 자세히 알려줘") for name in names[:3]], "first": False}
    body = next((full_text(n) for n in notices if n["title"] == sources[0]["title"]), "")
    # 공지에 답이 있을 만한 것만, 그리고 질문이나 답에서 이미 나온 것은 빼기
    options = [(label, full.format(names[0])) for key, words, label, full in ASKS
               if not re.search(words, question) and not told(key, text) and (key == "문의" or key in body)]
    return {"text": "이어서 물어보기", "options": options[:3], "first": False} if options else None

# 답에 이미 나왔는지: "- 신청 방법: ..." 또는 "방법은 ..."
def told(key, text):
    return re.search(rf"(?m)^\W*[가-힣 ]{{0,6}}{key}[가-힣 ]{{0,4}}\W*:|{key}[가-힣]{{0,2}}[은는] ", text)

# ---------- 3. 예상 질문: 공지에 있는 주제와 이름만 ----------
TOPICS = ["휴학", "복학", "재입학", "전과", "복수전공", "융합전공", "마이크로디그리", "학기재수", "초과학기", "조기졸업", "졸업인증제", "졸업", "수강신청", "수강지도상담", "계절학기", "학점교류",
          "장학금", "등록금", "생활관", "기숙사", "교환학생", "어학연수", "글로벌 캠프", "동아리", "공모전", "멘토링", "사물함", "학생증", "예비군", "영어회화", "스피치 클리닉", "현장실습", "강의평가", "성적"]
NOT_APPLY = {"성적": "성적 확인", "강의평가": "강의평가", "예비군": "예비군 훈련", "등록금": "등록금 분할납부"}  # 신청하는 일이 아닌 주제는 이 이름으로
GENERAL = ["이번 주에 마감되는 신청이나 제출 알려줘", "다음 주에 마감되는 신청이나 제출 알려줘", "지금 신청할 수 있는 장학금 알려줘", "지금 신청할 수 있는 공모전 알려줘", "지금 신청할 수 있는 동아리 알려줘"]
NOT_NAME = "명단|신고|폐강|조사|강의평가|연장|변경|등록금|성적|시행|마감|까지|홍보| 및$|[-_]|[)]$"  # 공지 제목에 이 말이 있으면 예상 질문으로 안 쓰기
with open("answer_add.js", encoding="utf-8") as f:
    JS = f.read()

# 질문 칸 위에 띄우고, 누른 질문을 돌려주기 (안 눌렀으면 None)
@skip_error
def suggest(notices, card_of):
    show = st.components.v2.component("suggest", js=JS)
    return show(data={"questions": suggestions(notices, card_of), "topics": TOPICS}, key="suggest", on_picked_change=lambda: None).picked

def suggestions(notices, card_of):
    found = [q for topic in TOPICS for q in topic_questions(topic, notices, card_of)]
    found += [f"{major} 신청 {ask}" for major in majors(notices) for ask in ("언제까지야?", "어떻게 해?", "누가 할 수 있어?")]
    return found + GENERAL + [f"{name} 신청 기간이랑 방법 알려줘" for name in programs(notices, card_of)]

def topic_questions(topic, notices, card_of):
    found = about(topic, notices)
    if not found:
        return []
    if topic == "졸업":
        return ["졸업 일정이 언제야?", "졸업 요건이 뭐야?"]
    if topic in NOT_APPLY or not any(applies(n, card_of) for n in found):
        name = NOT_APPLY.get(topic, topic)
        return [f"{name} 일정이 언제야?", f"{name} 방법 알려줘"]
    name = topic if topic.endswith("신청") else topic + " 신청"
    return [f"{name} {ask}" for ask in ("언제부터 할 수 있어?", "언제까지야?", "어떻게 해?", "누가 할 수 있어?")]

# 융합전공 공지 본문에 나오는 전공 이름: "반도체융합전공", "자율주행융합전공"...
def majors(notices):
    text = " ".join(full_text(n) for n in about("융합전공", notices))
    names = dict.fromkeys(re.findall(r"(?<![가-힣A-Za-z·])[가-힣A-Za-z·]{2,12}융합전공(?![가-힣]*과목)", text))
    return [name for name in names if not re.search("대학|연계|복수|부전공|소속", name)]

# 학생이 신청하는 공지의 이름: "충남학사관 입사생", "KAU 프런티어 프로그램"... (최근 공지부터, 반년 안의 것만)
def programs(notices, card_of):
    oldest = str(date.fromisoformat(max(n["date"] for n in notices)) - timedelta(days=180))
    recent = sorted((n for n in notices if n["date"] >= oldest), key=lambda n: n["date"], reverse=True)
    names = {}
    for n in recent:
        name = re.sub(r"^(?:\d|20\d\d)\.? (?=\D)", "", title_name(n["title"]))
        name = re.sub(r"\s*(?:(?:참여자|참가자|참가|참여|수강생|교육생|멘토/멘티)?\s*(?:모집|신청|접수)|참여자|참가자|참가|참여|실시)$", "", name)
        if applies(n, card_of) and 3 <= len(name) <= 40 and name not in TOPICS and not re.search(NOT_NAME, name):
            names.setdefault(name.replace(" ", ""), name)  # 띄어쓰기만 다른 것은 한 번만
    return list(names.values())
