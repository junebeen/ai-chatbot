# 모호한 질문에 되묻기 (사이트에서만 써. AI 안 부름)
# 채점용 API는 질문을 한 번만 보내고 끝나니까 되묻지 않아
import re
from facts import asked_days, group, status
from shorten import many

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

# 돌려주는 것: {"text": 되묻는 말, "options": [(버튼 글자, 누르면 보낼 질문)], "first": 답 없이 바로 되물을지} 또는 None
def choices(question, notices, card_of, now, talking=False):
    if not re.search("[가-힣]", question) or re.search(HELLO, question):
        return None
    topic = topic_of(question)
    # 1) 주제가 없는 질문 ("신청 언제까지야?"): 곧 마감되는 신청을 보여 주고 고르게 하기. 앞 대화가 있으면 그 이야기를 이어서 묻는 것이니까 안 물어보기
    if not topic:
        if talking or many(question) or asked_days(question, now) or not re.search("신청|접수|제출|모집|마감|언제|기간", question):
            return None
        names = []
        rows = [(r["end"], n, r) for n in notices for r in card_of(n)["rows"]
                if r["kind"] == "신청" and r["actor"] in ("", "학생") and r["end"] and group(status(r, now)) == "진행" and card_of(n)["owner"] != "외부"
                and "학점교류" not in n["title"]]
        for end, n, r in sorted(rows, key=lambda x: x[0]):
            name = re.sub(r"^20\d\d학년도\s*(?:\d학기\s*)?|\s*(?:프로그램\s*)?(?:참가|이수\s*)?\s*신청$", "", r["what"]).strip()
            if 2 <= len(name) <= 22 and name not in names and not re.search("취소|평가", r["what"]):
                names.append(name)
        names = names[:MOST]
        return {"text": "무엇에 대한 질문인가요? 지금 신청 중인 것 가운데 마감이 가까운 것들이에요. 여기에 없으면 이름을 넣어서 다시 물어봐 주세요.",
                "options": [(name, f"{name} 신청 기간이랑 방법 알려줘") for name in names], "first": True} if names else None
    # 2) 주제만 있는 질문 ("장학금", "휴학 알려줘"): 답을 먼저 하고, 더 알고 싶은 것을 고르게 하기
    if re.search(ASPECT, question) or len(topic) > 12 or len(topic.split()) > 2:
        return None
    key = {"기숙사": "생활관"}.get(topic, topic).replace(" ", "")
    about = [n for n in notices if key in n["title"].replace(" ", "")]
    if not about:
        return None
    apply = topic if topic.endswith("신청") else topic + " 신청"
    options = []
    if any(r["kind"] == "신청" for n in about for r in card_of(n)["rows"]):
        options += [("신청 기간", f"{apply} 기간은 언제야?"), ("신청 방법", f"{apply}은 어떻게 해?"), ("대상과 조건", f"{apply} 대상과 조건이 뭐야?")]
    else:
        options += [("일정", f"{topic} 일정이 언제야?"), ("방법", f"{topic} 방법이 어떻게 돼?")]
    options.append(("문의처", f"{topic} 문의는 어디로 해?"))
    return {"text": f"{topic}에 대해 더 알고 싶은 것을 골라 주세요.", "options": options[:MOST], "first": False}
