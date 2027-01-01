// 예상 질문을 질문 칸 위에 띄우기 (answer_add.py의 suggest가 불러와)
// 치고 있는 글자는 파이썬이 알 수 없어서, 이 부분만 브라우저에서 도는 자바스크립트로 만들었어
const MOST = 3;  // 3개까지 보여 주기
const BOX = '[data-testid="stChatInput"]';
const plain = (text) => text.toLowerCase().replace(/\s+/g, '');

// 1. 친 글자에 맞는 질문 고르기
// 친 글자로 시작하는 질문이 먼저. 그다음은 낱말의 앞부분이 맞는 질문 ("창업동" → "학부생 창업동아리...")
function match(typed, questions) {
  const all = plain(typed), words = typed.toLowerCase().split(/\s+/).filter(Boolean);
  if (!all) return [];
  const others = questions.filter((q) => plain(q) !== all);
  const front = others.filter((q) => plain(q).startsWith(all));
  if (all.length < 2) return front.slice(0, MOST);
  const hasWords = (q) => words.every((w) => q.toLowerCase().split(' ').some((part) => part.startsWith(w)));
  return [...front, ...others.filter((q) => !front.includes(q) && hasWords(q))].slice(0, MOST);
}

function choose(typed, { questions, topics }) {
  let found = match(typed, questions);
  // 한글은 "휴하"처럼 덜 친 글자가 있어서, 없으면 마지막 글자를 빼고 한 번 더
  if (!found.length) found = match(typed.slice(0, -1), questions);
  // "휴학은 혹시"처럼 길게 쳤으면 그 안에 든 주제의 질문 (긴 이름부터)
  if (!found.length) {
    const inside = topics.filter((name) => plain(typed).includes(plain(name)));
    const topic = inside.sort((a, b) => b.length - a.length)[0];
    if (topic) found = match(topic, questions);
  }
  return found;
}

// 2. 목록 그리기
function makeList() {
  let list = document.getElementById('kau-suggest');
  if (!list) {
    list = document.createElement('div');
    list.id = 'kau-suggest';
    document.body.appendChild(list);
  }
  list.style.cssText = `position: fixed; z-index: 1000000; display: none; overflow: hidden; border-radius: 12px;
    border: 1px solid rgba(128,128,128,.35); box-shadow: 0 4px 20px rgba(0,0,0,.35);`;
  return list;
}

function makeRow(question, pick) {
  const row = document.createElement('div');
  row.textContent = question;
  row.setAttribute('role', 'button');
  row.style.cssText = 'padding: 10px 16px; cursor: pointer; font-size: 15px;';
  row.onmouseenter = () => { row.style.background = 'rgba(128,128,128,.25)'; };
  row.onmouseleave = () => { row.style.background = ''; };
  row.onpointerdown = (e) => { e.preventDefault(); pick(question); };
  return row;
}

// 질문 칸 바로 위에, 사이트와 같은 색으로 놓기
function place(list, box, input) {
  const at = box.getBoundingClientRect(), look = getComputedStyle(input);
  list.style.left = at.left + 'px';
  list.style.width = at.width + 'px';
  list.style.bottom = (window.innerHeight - at.top + 6) + 'px';
  list.style.background = getComputedStyle(document.querySelector('.stApp')).backgroundColor;
  list.style.color = look.color;
  list.style.fontFamily = look.fontFamily;
}

function clear(input) {
  Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set.call(input, '');
  input.dispatchEvent(new Event('input', { bubbles: true }));
}

// 3. 글자를 칠 때마다 다시 그리고, 누르면 그 질문을 파이썬에 넘기기
export default function({ data, setTriggerValue }) {
  const list = makeList();
  const hide = () => { list.style.display = 'none'; };
  const draw = () => {
    // 질문 칸은 화면이 바뀔 때 새로 만들어질 수 있어서, 쓸 때마다 다시 찾기
    const box = document.querySelector(BOX);
    const input = box && box.querySelector('textarea');
    if (!input) return;
    const pick = (question) => { clear(input); hide(); setTriggerValue('picked', question); };
    const found = choose(input.value.trim(), data);
    list.replaceChildren(...found.map((question) => makeRow(question, pick)));
    place(list, box, input);
    list.style.display = found.length ? 'block' : 'none';
  };

  const ours = (target) => target && target.closest && target.closest(BOX);
  const jobs = {
    input: draw,
    focusin: draw,
    focusout: () => setTimeout(hide, 150),
    keydown: (e) => { if (['Enter', 'Escape'].includes(e.key)) hide(); },
  };
  const run = (e) => { if (ours(e.target)) jobs[e.type](e); };
  for (const name in jobs) document.addEventListener(name, run);
  if (ours(document.activeElement)) draw();
  return () => {
    for (const name in jobs) document.removeEventListener(name, run);
    hide();
  };
}
