import importlib
import os
import sys
import streamlit as st

st.set_page_config(page_title="KAU 공지 챗봇", page_icon="✈️")

# 1. answer.py 불러오기 (API 키는 Streamlit Secrets에서 읽어)
# 공지 파일이나 코드가 새로 바뀌면(mark가 달라지면) 우리 코드를 모두 다시 불러와서 새것으로 답하기
@st.cache_resource(max_entries=1, show_spinner=False)
def load_answer(mark):
    for name in CODE:
        sys.modules.pop(name[:-3], None)
    importlib.invalidate_caches()
    return importlib.import_module("answer").answer

CODE = sorted(name for name in os.listdir() if name.endswith(".py") and name != "app.py")
FILES = ["data/data.json", "data/cards.json", "data/pieces.json", "data/vectors.json"] + CODE
answer = load_answer(tuple(os.path.getmtime(name) for name in FILES))

MAX_QUESTIONS = 30
EXAMPLES = [
    "현재 신청 가능한 교내 공모전 알려줘",
    "휴학 신청 언제까지야?",
    "겨울방학 생활관 신청 방법",
    "졸업인증제 제출 마감일",
]

# 휴대폰에서는 제목을 작게 하고, 낱말 가운데서 줄이 바뀌지 않게 하기
st.markdown("<style>h1 {font-size: clamp(1.6rem, 7vw, 2.75rem) !important; word-break: keep-all;}</style>", unsafe_allow_html=True)
st.title("✈️ KAU 공지 챗봇")
st.caption("한국항공대 일반공지와 학사공지에서 찾아 답해요. AI라서 틀릴 수 있으니 중요한 내용은 원문에서 확인하세요.")

# 2. 지금까지 나눈 대화 보여주기
if "chat" not in st.session_state:
    st.session_state.chat = []

def show(message):
    with st.chat_message(message["role"]):
        st.markdown(message["text"])
        for s in message.get("sources", []):
            st.link_button("📄 " + s["title"], s["url"])

for message in st.session_state.chat:
    show(message)

# 3. 질문 받기 (직접 쓰거나 예시 버튼 누르기)
question = st.chat_input("궁금한 걸 물어보세요", max_chars=300)
if not st.session_state.chat:
    for example in EXAMPLES:
        if st.button(example):
            question = example

# 4. 답하기
if question:
    asked = sum(m["role"] == "user" for m in st.session_state.chat)
    # 바로 앞 질문과 답 (이어지는 질문을 알아듣게 하려고. 답을 못 한 때는 빼기)
    before = None
    if len(st.session_state.chat) >= 2 and "sources" in st.session_state.chat[-1]:
        q, a = st.session_state.chat[-2:]
        before = {"question": q["text"], "answer": a["text"], "sources": a["sources"]}
    user = {"role": "user", "text": question}
    st.session_state.chat.append(user)
    show(user)

    if asked >= MAX_QUESTIONS:
        reply = {"role": "assistant", "text": "질문을 너무 많이 했어요. 잠시 뒤 새로고침하고 다시 물어봐 주세요."}
    else:
        with st.status("공지를 찾고 있어요...") as box:
            try:
                result = answer(question, before, tell=lambda text: box.update(label=text))
                reply = {"role": "assistant", "text": result["answer"], "sources": result["sources"]}
            except Exception as e:
                print("답변 실패:", type(e).__name__)
                reply = {"role": "assistant", "text": "지금은 답을 만들 수 없어요. 잠시 뒤 다시 물어봐 주세요."}
    st.session_state.chat.append(reply)
    st.rerun()
