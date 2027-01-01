"""답에 섞인 엉뚱한 낱말 찾기 (실험). AI를 부르지 않는다.
모든 공지 글과 질문에 없는 것만 걸러서, 멀쩡한 답을 다시 쓰게 하는 일을 줄인다.
공지에 있는 낱말을 엉뚱한 자리에 쓴 것은 찾지 못한다."""
import re

# 한글, 영어, 숫자, 문장 부호가 아닌 글자 (한자, 일본어, 러시아어, 아랍어, 태국어 등)와 깨진 글자
FOREIGN = re.compile(r"[\u0370-\u1cff\u3040-\u312f\u31a0-\u31ff\u3400-\u9fff\uf900-\ufaff\ufffd]+")
HANGUL_OLD = re.compile(r"[\u1100-\u11ff]")  # 풀어 쓴 한글은 외국 글자가 아님
LOOSE = re.compile(r"(?<![ㄱ-ㅎㅏ-ㅣ])[ㄱ-ㅎㅏ-ㅣ](?![ㄱ-ㅎㅏ-ㅣ])")  # "ㅏ"처럼 혼자 떨어진 글자
# 답을 쓸 때 늘 나오는 풀이말은 공지에 없어도 괜찮음
VERB = re.compile(r"(?:니다|니까|세요|어요|아요|에요|예요|해요|돼요|지만|므로|으며|이며|었고|였고|았고|는데|다면|으면|거나|도록|면서|지|고|서|면)$")
PLAIN = {"kst", "url", "pdf", "hwp", "faq"}

def strange(answer, known, question="", near=None):
    """known: 모든 공지 글을 합쳐 소문자로 만든 것, near: 답의 출처 공지 글만 합친 것 (외국 글자는 출처에 있을 때만 괜찮음)"""
    near = known if near is None else near
    known_all = lambda w: w in known or w in question.lower()
    text, found = re.sub(r"https?://\S+|[\w.+-]+@[\w.-]+", " ", answer), []
    found += [w for w in FOREIGN.findall(text) if not HANGUL_OLD.search(w) and w.lower() not in near and w not in question]
    found += [w for w in LOOSE.findall(text) if w not in near and w not in question]
    found += [w for w in re.findall(r"[A-Za-zÀ-ɏḀ-ỿ]{3,}", text) if w.lower() not in PLAIN and not known_all(w.lower())]
    found += [w for w in re.findall(r"(?<![\d가-힣])[가-힣]{2,}", text) if not known_all(w[:2]) and not VERB.search(w)]
    if re.search(r"(?m)^[*\s]*출력\s*:", text):
        found.append("출력:")
    return list(dict.fromkeys(found))
