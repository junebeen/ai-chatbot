import importlib
import os
import re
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
    return importlib.import_module("answer"), importlib.import_module("answer_add"), importlib.import_module("view").readable

CODE = sorted(name for name in os.listdir() if name.endswith(".py") and name != "app.py")
FILES = ["data/data.json", "data/cards.json", "data/pieces.json", "data/vectors.json"] + CODE
bot, add, readable = load_answer(tuple(os.path.getmtime(name) for name in FILES))
answer = bot.answer

MAX_QUESTIONS = 30
VERSION = "0.9"  # 질문 칸 아래에 작은 회색 글씨로 보여. 예선 제출 때 1.0, 그 뒤 작은 수정은 1.0.1, 새 기능은 1.1

# 휴대폰에서는 제목을 작게 하고, 낱말 가운데서 줄이 바뀌지 않게 하기
st.markdown("<style>h1 {font-size: clamp(1.6rem, 7vw, 2.75rem) !important; word-break: keep-all;} [data-testid='stChatMessage'] :is(p, li) {word-break: keep-all; overflow-wrap: anywhere;}</style>", unsafe_allow_html=True)
st.markdown(f"<style>[data-testid='stBottomBlockContainer'] {{position: relative;}} [data-testid='stBottomBlockContainer']::after {{content: 'KAU 공지 챗봇 v{VERSION}'; position: absolute; left: 0; right: 0; bottom: 1.4rem; text-align: center; font-size: 0.6rem; color: #888;}}</style>", unsafe_allow_html=True)
st.title("✈️ KAU 공지 챗봇")
st.caption("한국항공대 일반공지와 학사공지에서 찾아 답해요.")

# 2. 지금까지 나눈 대화 보여주기
if "chat" not in st.session_state:
    st.session_state.chat = []

# 되물을지 정하기. 여기서 오류가 나도 답은 나가야 하니까 그냥 넘어가기
def ask_again(question, before):
    try:
        return add.ask_back(question, bot.data, bot.card_of, bot.now_kst(), talking=bool(before))
    except Exception as e:
        print("되묻기 실패:", type(e).__name__)

def show(message):
    if not message["text"]:  # 답 없이 되묻기만 한 것
        return
    with st.chat_message(message["role"]):
        # 대화에는 원래 답을 저장해 두고, 보여 줄 때만 읽기 쉽게 꾸미기
        if message["role"] == "user":
            st.markdown(message["text"])
            return
        text, more = readable(message["text"], bot.now_kst().year)
        st.markdown(text)
        if more:
            with st.expander("⚠️ 주의사항 보기"):
                st.markdown(more)
        # 출처는 눈에 덜 띄게 작은 링크로 (제목의 [ ]가 링크 모양과 섞이지 않게 막기)
        links = ["[" + re.sub(r"([\[\]*_~])", r"\\\1", s["title"].strip()) + "](" + s["url"] + ")" for s in message.get("sources", [])]
        if links:
            st.caption("📄 원문 공지  \n" + "  \n".join(links))

for message in st.session_state.chat:
    show(message)

# 3. 질문 받기
question = st.chat_input("궁금한 걸 물어보세요", max_chars=300)
# 글자를 치는 동안 예상 질문을 보여 주고, 누르면 그것을 질문으로 쓰기
picked = add.suggest(add.suggestions(bot.data, bot.card_of))
question = question or picked
# 마지막 답 밑에서 되묻거나 이어서 물어볼 질문을 보여 주고, 누른 버튼을 다음 질문으로 쓰기
again = st.session_state.chat[-1].get("again") if st.session_state.chat else None
if again and not question:
    with st.chat_message("assistant"):
        st.markdown(again["text"])
        with st.container(horizontal=True):
            for name, full in again["options"]:
                if st.button(name, key=f"{len(st.session_state.chat)}-{name}"):
                    question = full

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
    elif (again := ask_again(question, before)) and again["first"]:  # 무엇에 대한 질문인지 모르면 답하기 전에 되묻기
        reply = {"role": "assistant", "text": "", "again": again}
    else:
        with st.status("공지를 찾고 있어요...") as box:
            try:
                result = answer(question, before, tell=lambda text: box.update(label=text))
                reply = {"role": "assistant", "text": result["answer"], "sources": result["sources"],
                         "again": again or add.follow_ups(question, result["answer"], result["sources"], bot.data, bot.card_of)}
            except Exception as e:
                print("답변 실패:", type(e).__name__)
                reply = {"role": "assistant", "text": "지금은 답을 만들 수 없어요. 잠시 뒤 다시 물어봐 주세요."}
    st.session_state.chat.append(reply)
    st.rerun()
