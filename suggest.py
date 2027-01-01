# 질문 칸에 글자를 치는 동안 그 위에 예상 질문 보여 주기 (사이트에서만 써. AI 안 부름)
# 치고 있는 글자는 파이썬이 알 수 없어서, 브라우저에서 도는 짧은 자바스크립트로 만들었어
import streamlit as st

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
    const match = (typed) => {
      const all = plain(typed), words = typed.split(/\\s+/).map(plain).filter(Boolean);
      if (!all) return [];
      const found = data.questions.filter((q) => plain(q) !== all && words.every((w) => plain(q).includes(w)));
      found.sort((a, b) => plain(b).startsWith(all) - plain(a).startsWith(all));  // 친 글자로 시작하는 것부터
      return found.slice(0, 3);
    };
    const typed = input.value.trim();
    let found = match(typed);
    if (!found.length && typed.length > 1) found = match(typed.slice(0, -1));  // 한글은 "휴하"처럼 덜 친 글자가 있어서 마지막 글자를 빼고 한 번 더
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
        return show(data={"questions": questions}, key="suggest", on_picked_change=lambda: None).picked
    except Exception as e:
        print("예상 질문 실패:", type(e).__name__, e)
