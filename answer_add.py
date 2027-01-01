# 답하기에 더한 기능 모음 (사이트에서만 써. AI 안 부름. 채점용 API와 answer.py는 이 파일을 안 써)
#   1. 되묻기: 모호한 질문이면 버튼으로 다시 묻기
#   2. 이어서 물어보기: 답 아래에 다음 질문 버튼
#   3. 예상 질문: 글자를 치는 동안 질문 칸 위에 2~3개 보여 주기
import re
from datetime import date, timedelta
import streamlit as st
from facts import asked_days, group, status
from shorten import many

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

# 돌려주는 것: {"text": 되묻는 말, "options": [(버튼 글자, 누르면 보낼 질문)], "first": 답 없이 바로 되물을지} 또는 None
def ask_back(question, notices, card_of, now, talking=False):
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

# ---------- 2. 이어서 물어보기: 답에 쓴 공지를 보고 아직 안 물은 것을 버튼으로 ----------
ASKS = [("기간", "언제|며칠|까지|부터|기간|마감|일정|날짜", "신청 기간", "{} 언제부터 언제까지야?"),
        ("방법", "방법|어떻게|어디|하려면|절차", "신청 방법", "{} 방법 알려줘"),
        ("대상", "대상|자격|조건|누가|누구|되나|돼|가능", "대상과 조건", "{} 대상과 조건이 뭐야?"),
        ("서류", "서류|준비물|뭐 내|제출", "필요한 서류", "{} 필요한 서류가 뭐야?"),
        ("문의", "문의|전화|번호|연락", "문의처", "{} 문의는 어디로 해?")]

# 공지 제목에서 이름만 남기기: "2027학년도 1학기 휴학 신청 안내" → "휴학 신청"
def title_name(title):
    name = re.sub(r"\([^)]*\)|\[[^\]]*\]|[★♣「」『』<>♥◆■※!]", " ", title)
    name = re.sub(r"(?:20)?\d\d(?:학년도|년도|년|-)|[1-4]학기|제?[1-4]차|제(?=\s)|(?:관련|일정 및 절차)?\s*(?:안내문?|공고|알림|공지)(?=\s|$)|(?:모집|개최|실시|선발|운영|참여자|참가자|제출)?\s*(?:안내|공고)(?=\s|$)", " ", name)
    return re.sub(r"\s*(?:기간|일정) 및 (?:방법|절차)$|\s+", lambda m: " " if m[0].isspace() else "", name).strip(" -~/,")

def follow_ups(question, text, sources, notices, card_of):
    if not sources or not re.search("[가-힣]", question) or re.match("공지에서 찾지 못했|정확한 내용을 확인하지", text):
        return None
    names = list(dict.fromkeys(title_name(s["title"]) for s in sources))
    names = [name for name in names if 2 <= len(name) <= 24 and not re.search("명단|확정자|합격자", name)]
    if len(names) >= 2:  # 여러 개를 알려 준 답이면 그중 하나를 골라 자세히 묻기
        options = [(name, f"{name} 기간이랑 방법 자세히 알려줘") for name in names[:3]]
        return {"text": "자세히 보고 싶은 것이 있나요?", "options": options, "first": False} if options else None
    if not names:
        return None
    title = sources[0]["title"]
    about = next((n for n in notices if n["title"] == title), None)
    body = (about["body"] + about.get("image_text", "") + about.get("file_text", "")) if about else ""
    # 공지에 답이 있을 만한 것만, 그리고 질문이나 답에서 이미 나온 것은 빼기
    options = [(label, full.format(names[0])) for key, words, label, full in ASKS
               if not re.search(words, question) and not re.search(rf"(?m)^\W*[가-힣 ]{{0,6}}{key}[가-힣 ]{{0,4}}\W*:|{key}[가-힣]{{0,2}}[은는] ", text)
               and (key == "문의" or re.search(key, body))]
    return {"text": "이어서 물어보기", "options": options[:3], "first": False} if options else None

# ---------- 3. 예상 질문: 공지에 있는 주제와 이름만 ----------
TOPICS = ["휴학", "복학", "재입학", "전과", "복수전공", "융합전공", "마이크로디그리", "학기재수", "초과학기", "조기졸업", "졸업인증제", "졸업", "수강신청", "수강지도상담", "계절학기", "학점교류",
          "장학금", "등록금", "생활관", "기숙사", "교환학생", "어학연수", "글로벌 캠프", "동아리", "공모전", "멘토링", "사물함", "학생증", "예비군", "영어회화", "스피치 클리닉", "현장실습", "강의평가", "성적"]
NOT_APPLY = {"성적": "성적 확인", "강의평가": "강의평가", "예비군": "예비군 훈련", "등록금": "등록금 분할납부", "졸업": "졸업"}  # 신청하는 일이 아닌 주제는 이 이름으로
GENERAL = ["이번 주에 마감되는 신청이나 제출 알려줘", "다음 주에 마감되는 신청이나 제출 알려줘", "지금 신청할 수 있는 장학금 알려줘", "지금 신청할 수 있는 공모전 알려줘", "지금 신청할 수 있는 동아리 알려줘"]

def suggestions(notices, card_of):
    found = []
    for topic in TOPICS:
        key = {"기숙사": "생활관"}.get(topic, topic).replace(" ", "")
        about = [n for n in notices if key in n["title"].replace(" ", "")]
        if not about:
            continue
        if topic in NOT_APPLY:
            found += [f"{NOT_APPLY[topic]} 일정이 언제야?", f"{NOT_APPLY[topic]} 방법 알려줘" if topic != "졸업" else "졸업 요건이 뭐야?"]
            continue
        kinds = {r["kind"] for n in about for r in card_of(n)["rows"] if r["actor"] in ("", "학생")}
        name = topic if topic.endswith("신청") or "신청" not in kinds else topic + " 신청"
        found += [f"{name} 언제부터 할 수 있어?", f"{name} 언제까지야?", f"{name} 어떻게 해?", f"{name} 누가 할 수 있어?"] if "신청" in kinds else [f"{topic} 일정이 언제야?", f"{topic} 방법 알려줘"]
    for major in majors(notices):
        found += [f"{major} 신청 언제까지야?", f"{major} 신청 어떻게 해?", f"{major} 신청 누가 할 수 있어?"]
    return found + GENERAL + [f"{name} 신청 기간이랑 방법 알려줘" for name in programs(notices, card_of)]

# 융합전공 공지 본문에 나오는 전공 이름: "반도체융합전공", "자율주행융합전공"...
def majors(notices):
    text = " ".join(n["body"] + n.get("image_text", "") + n.get("file_text", "") for n in notices if "융합전공" in n["title"])
    names = dict.fromkeys(re.findall(r"(?<![가-힣A-Za-z·])[가-힣A-Za-z·]{2,12}융합전공(?![가-힣]*과목)", text))
    return [name for name in names if not re.search("대학|연계|복수|부전공|소속", name)]

# 학생이 신청하는 공지의 이름: "충남학사관 입사생", "KAU 프런티어 프로그램"... (최근 공지부터, 반년 안의 것만)
def programs(notices, card_of):
    names = {}
    oldest = str(date.fromisoformat(max(n["date"] for n in notices)) - timedelta(days=180))
    for n in sorted(notices, key=lambda n: n["date"], reverse=True):
        if n["date"] < oldest:
            break
        if any(r["kind"] == "신청" and r["actor"] in ("", "학생") for r in card_of(n)["rows"]):
            name = re.sub(r"\s*(?:(?:참여자|참가자|참가|참여|수강생|교육생|멘토/멘티)?\s*(?:모집|신청|접수)|참여자|참가자|참가|참여|실시)$", "", re.sub(r"^(?:\d|20\d\d)\.? (?=\D)", "", title_name(n["title"])))
            if 3 <= len(name) <= 40 and name not in TOPICS and not re.search("명단|신고|폐강|조사|강의평가|연장|변경|등록금|성적|시행|마감|까지|홍보| 및$|[-_]|[)]$", name):
                names.setdefault(name.replace(" ", ""), name)
    return list(names.values())

# 치고 있는 글자는 파이썬이 알 수 없어서, 이 부분만 브라우저에서 도는 자바스크립트로 만들었어
JS = """
export default function({ data, parentElement, setTriggerValue }) {
  // 질문 칸은 화면이 바뀔 때 새로 만들어질 수 있어서, 쓸 때마다 다시 찾기
  const ours = (e) => e.target.closest && e.target.closest('[data-testid="stChatInput"]');
  let list = document.getElementById('kau-suggest');
  if (!list) { list = document.createElement('div'); list.id = 'kau-suggest'; document.body.appendChild(list); }
  list.style.cssText = 'position:fixed;z-index:1000000;display:none;border-radius:12px;overflow:hidden;box-shadow:0 4px 20px rgba(0,0,0,.35);border:1px solid rgba(128,128,128,.35);';
  const plain = (t) => t.toLowerCase().replace(/\\s+/g, '');

  const draw = () => {
    const box = document.querySelector('[data-testid="stChatInput"]');
    const input = box && box.querySelector('textarea');
    if (!input) return;
    // 앞에서부터 치니까, 친 글자로 시작하는 질문이 먼저. 그다음은 낱말의 앞부분이 맞는 질문 ("창업동" → "학부생 창업동아리...")
    const match = (typed) => {
      const all = plain(typed), words = typed.toLowerCase().split(/\\s+/).filter(Boolean);
      if (!all) return [];
      const others = data.questions.filter((q) => plain(q) !== all);
      const front = others.filter((q) => plain(q).startsWith(all));
      const inside = all.length < 2 ? [] : others.filter((q) => !front.includes(q) && words.every((w) => q.toLowerCase().split(' ').some((part) => part.startsWith(w))));
      return [...front, ...inside].slice(0, 3);
    };
    const typed = input.value.trim();
    let found = match(typed);
    if (!found.length && typed.length > 1) found = match(typed.slice(0, -1));  // 한글은 "휴하"처럼 덜 친 글자가 있어서 마지막 글자를 빼고 한 번 더
    if (!found.length) {  // "휴학은 혹시"처럼 길게 쳤으면 그 안에 든 주제의 질문 보여 주기 (긴 이름부터)
      const topic = data.topics.filter((name) => plain(typed).includes(plain(name))).sort((a, b) => b.length - a.length)[0];
      if (topic) found = match(topic);
    }
    list.replaceChildren(...found.map((q) => {
      const row = document.createElement('div');
      row.textContent = q;
      row.setAttribute('role', 'button');
      row.style.cssText = 'padding:10px 16px;cursor:pointer;font-size:15px;';
      row.onmouseenter = () => { row.style.background = 'rgba(128,128,128,.25)'; };
      row.onmouseleave = () => { row.style.background = ''; };
      row.onpointerdown = (e) => {  // 누르면 바로 그 질문을 보내고 칸은 비우기
        e.preventDefault();
        Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set.call(input, '');
        input.dispatchEvent(new Event('input', { bubbles: true }));
        list.style.display = 'none';
        setTriggerValue('picked', q);
      };
      return row;
    }));
    const at = box.getBoundingClientRect();
    list.style.left = at.left + 'px';
    list.style.width = at.width + 'px';
    list.style.bottom = (window.innerHeight - at.top + 6) + 'px';
    list.style.background = getComputedStyle(document.querySelector('.stApp')).backgroundColor;
    list.style.color = getComputedStyle(input).color;
    list.style.fontFamily = getComputedStyle(input).fontFamily;
    list.style.display = found.length ? 'block' : 'none';
  };
  const hide = () => { list.style.display = 'none'; };
  const jobs = {
    input: (e) => ours(e) && draw(),
    focusin: (e) => ours(e) && draw(),
    focusout: (e) => ours(e) && setTimeout(hide, 150),
    keydown: (e) => ours(e) && ['Enter', 'Escape'].includes(e.key) && hide(),
  };
  for (const name in jobs) document.addEventListener(name, jobs[name]);
  if (document.activeElement && ours({ target: document.activeElement })) draw();
  return () => {
    for (const name in jobs) document.removeEventListener(name, jobs[name]);
    hide();
  };
}
"""

# 누른 질문을 돌려주기 (안 눌렀으면 None). 이 기능이 안 돼도 질문은 할 수 있어야 하니까 오류는 넘어가기
def suggest(questions):
    try:
        show = st.components.v2.component("suggest", js=JS)
        return show(data={"questions": questions, "topics": TOPICS}, key="suggest", on_picked_change=lambda: None).picked
    except Exception as e:
        print("예상 질문 실패:", type(e).__name__, e)
