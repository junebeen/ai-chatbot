import base64
import io
import json
import os
import re
import struct
import time
import xml.etree.ElementTree as ET
import zipfile
import zlib
import olefile
import openpyxl
import requests
from dotenv import load_dotenv
from google import genai
from pypdf import PdfReader, PdfWriter
from privacy import hide_people, people_file
from models import MAIN

# 1. 키와 공지 불러오기
load_dotenv()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"), http_options={"retry_options": {"attempts": 1}})

with open("data/data.json", encoding="utf-8") as f:
    data = json.load(f)

os.makedirs("data/file_text", exist_ok=True)
MAX_SIZE = 20 * 1024 * 1024  # 20MB보다 큰 파일은 안 읽기
MAX_SCANS = 10  # AI가 읽어야 하는 쪽이 이보다 많은 PDF나 zip은 안 읽기 (하루 사용량을 다 쓰지 않게)
MAX_ZIP_FILES = 30  # zip 안의 파일은 앞에서부터 이만큼만 읽기
MAX_ZIP_TEXT = 30000  # zip 안의 파일 하나가 이보다 길면 안 읽기 (다른 학교 과목 전체 목록 같은 것)
MAX_ZIP_ALL = 60000  # zip 하나에서 모두 이만큼까지만 읽기
MAX_ZIP_SIZE = 50 * 1024 * 1024  # 풀었을 때 50MB보다 큰 zip은 안 읽기

# 2. AI에게 두 번 읽히고, 숫자가 다르면 표시하기
def read_ai(raw, kind, mime):
    texts = []
    for i in range(2):
        answer = client.interactions.create(
            model=MAIN,
            input=[
                {"type": "text", "text": "여기 있는 글자를 제목부터 빠짐없이 그대로 적어 줘. 날짜와 요일은 특히 정확하게 적어. 없는 내용은 지어내지 마. 글자가 하나도 없으면 '없음'이라고만 적어."},
                {"type": kind, "data": base64.b64encode(raw).decode(), "mime_type": mime},
            ],
            store=False,
            timeout=90,  # 답이 안 오면 끊기 (안 정하면 끝없이 기다릴 수 있어)
        )
        texts.append(answer.output_text.strip())
        time.sleep(5)
    numbers = [sorted(re.findall(r"\d+", t)) for t in texts]
    if texts[0] == "없음":
        texts[0] = ""
    return texts[0], numbers[0] == numbers[1]

# 3. PDF: 글자가 있으면 그대로 꺼내고, 없는 쪽만 AI가 읽기
def readable(text):
    if "\ufffd" in text:  # 빠진 글자(�)가 하나라도 있으면 날짜가 틀릴 수 있어서 AI에게 맡기기
        return False
    letters = len(re.findall(r"[가-힣a-zA-Z0-9]", text))
    everything = len(re.sub(r"\s", "", text))
    strange = len(re.findall(r"[\u0100-\u10ff\u1200-\u1fff\ue000-\uf8ff\ufffd]", text))  # 글꼴이 깨지면 나오는 외국 글자
    return letters >= 20 and letters / everything > 0.5 and strange / everything < 0.1

def read_pdf(raw):
    texts, same = [], True
    pages = [(page, page.extract_text().replace("\x00", " ")) for page in PdfReader(io.BytesIO(raw)).pages]
    if sum(not readable(text) for page, text in pages) > MAX_SCANS:
        raise ValueError("AI가 읽을 쪽이 너무 많음")
    for page, text in pages:
        if not readable(text):
            one = PdfWriter()
            one.add_page(page)
            box = io.BytesIO()
            one.write(box)
            text, ok = read_ai(box.getvalue(), "document", "application/pdf")
            same = same and ok
        texts.append(text)
    return "\n".join(texts), same

# 4. hwp: 압축을 풀고 글자가 든 칸(67번)만 꺼내기
def read_hwp(raw):
    ole = olefile.OleFileIO(io.BytesIO(raw))
    flags = ole.openstream("FileHeader").read()[36]
    if flags & 0b110:
        raise ValueError("암호가 걸렸거나 배포용인 hwp")
    sections = [s for s in ole.listdir() if s[0] == "BodyText"]
    sections.sort(key=lambda s: int(s[1].replace("Section", "")))
    texts = []
    for s in sections:
        body = ole.openstream(s).read()
        if flags & 1:
            body = zlib.decompress(body, -15)
        pos = 0
        while pos + 4 <= len(body):
            head = struct.unpack_from("<I", body, pos)[0]
            tag, size = head & 0x3FF, head >> 20
            pos += 4
            if size == 0xFFF:
                size = struct.unpack_from("<I", body, pos)[0]
                pos += 4
            if tag == 67:
                texts.append(hwp_letters(body[pos:pos + size]))
            pos += size
    return "\n".join(texts), True

def hwp_letters(raw):
    codes = struct.unpack("<" + "H" * (len(raw) // 2), raw[:len(raw) // 2 * 2])
    out, i = [], 0
    while i < len(codes):
        c = codes[i]
        if c >= 32:
            out.append(c)
            i += 1
        elif c in (0, 10, 13) or c >= 24:
            out.append(32)
            i += 1
        else:  # 표나 그림 같은 특수 칸은 8글자를 차지해서 건너뛰기
            out.append(32)
            i += 8
    return struct.pack("<" + "H" * len(out), *out).decode("utf-16-le", "ignore").strip()

# 5. hwpx, docx, pptx: 압축 파일 안의 xml에서 글자만 꺼내기
def read_xml(raw):
    z = zipfile.ZipFile(io.BytesIO(raw))
    names = [n for n in z.namelist() if re.fullmatch(
        r"Contents/section\d+\.xml|word/document\.xml|ppt/slides/slide\d+\.xml", n)]
    names.sort(key=lambda n: int(re.sub(r"\D", "", n) or 0))
    out = []
    for name in names:
        for e in ET.fromstring(z.read(name)).iter():
            if e.tag.endswith("}p"):
                out.append("\n")
            elif e.tag.endswith("}t"):
                out.append("".join(e.itertext()))
    return "".join(out).strip(), True

# 6. 엑셀: 한 줄씩 " | "로 이어 붙이기
def read_xlsx(raw):
    book = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    lines = []
    for sheet in book:
        lines.append("[" + sheet.title + "]")
        for row in sheet.iter_rows(values_only=True):
            cells = [str(c) for c in row if c is not None]
            if cells:
                lines.append(" | ".join(cells))
    return "\n".join(lines), True

# 7. zip: 안에 든 파일을 하나씩 아래 READERS로 읽기 (컴퓨터에 풀지 않고 메모리에서만)
def zip_name(info):  # 깨진 한글 이름 고치기
    if info.flag_bits & 0x800:  # 이름이 이미 utf-8
        return info.filename
    try:
        return info.filename.encode("cp437").decode("cp949")
    except UnicodeError:
        return info.filename

def ai_pages(kind, raw):  # AI가 읽어야 하는 쪽이 몇 쪽인지
    if kind in (".jpg", ".png"):
        return 1
    if kind == ".pdf":
        return sum(not readable(page.extract_text()) for page in PdfReader(io.BytesIO(raw)).pages)
    return 0

def read_zip(raw):
    box = zipfile.ZipFile(io.BytesIO(raw))
    files = [f for f in box.infolist() if not f.is_dir()]
    files.sort(key=lambda f: f.filename.lower().endswith(".xlsx"))  # 안내문을 먼저, 표는 나중에
    files = files[:MAX_ZIP_FILES]
    if sum(f.file_size for f in files) > MAX_ZIP_SIZE:
        raise ValueError("zip을 풀면 너무 큼")
    texts, same, used, letters = [], True, 0, 0
    for f in files:
        name = zip_name(f)
        kind = os.path.splitext(name)[1].lower()
        if people_file(name) or kind not in READERS or kind == ".zip":
            print("zip 안에서 안 읽음:", "개인정보" if people_file(name) else name)
            continue
        try:
            inside = box.read(f)
            pages = ai_pages(kind, inside)
            if used + pages > MAX_SCANS:
                raise ValueError("AI가 읽을 쪽이 너무 많음")
            used += pages
            text, ok = READERS[kind](inside)
        except Exception as e:
            if try_later(e):  # AI가 잠깐 안 된 것이면 zip을 통째로 다음에 다시 읽기
                raise
            print("zip 안에서 실패:", name, "/", type(e).__name__, e)
            continue
        same = same and ok
        if len(text) > MAX_ZIP_TEXT or letters + len(text) > MAX_ZIP_ALL:
            print("zip 안에서 안 읽음: 너무 긺", name)
        elif text:
            letters += len(text)
            texts.append("[첨부: " + name + "]\n" + text)  # 밖의 첨부와 같은 모양이라서 나눌 때도 따로 나뉨
    return "\n\n".join(texts), same

# 8. 파일 종류마다 어떤 함수로 읽을지 정하기
READERS = {
    ".pdf": read_pdf,
    ".hwp": read_hwp,
    ".hwpx": read_xml,
    ".docx": read_xml,
    ".pptx": read_xml,
    ".xlsx": read_xlsx,
    ".zip": read_zip,
    ".jpg": lambda raw: read_ai(raw, "image", "image/jpeg"),
    ".png": lambda raw: read_ai(raw, "image", "image/png"),
}

# 9. 첨부파일을 하나씩 읽어서 저장하기

def text_path(file):
    return "data/file_text/" + os.path.splitext(file["url"].split("/")[-1])[0] + ".txt"

# 학교 사이트나 AI가 잠깐 안 된 것이면 True (다음에 다시 읽기). 없는 파일(404)처럼 다시 해도 안 되는 것은 False
def try_later(e):
    code = getattr(e, "status_code", 0) or getattr(getattr(e, "response", None), "status_code", 0)
    server = isinstance(e, requests.RequestException) or type(e).__module__.startswith("google.genai")
    return server and (code == 429 or not 400 <= code < 500)

def main():
    # 첨부 글자가 이미 들어 있는 공지는 건너뛰기 (지난번에 인터넷이나 AI가 안 된 공지는 다시 하기)
    todo = [n for n in data if n["files"] and ("file_text" not in n or n.get("file_failed"))]
    for n in todo:
        n.pop("file_failed", None)
        for file in n["files"]:
            path = text_path(file)
            kind = os.path.splitext(file["name"])[1].lower()
            if os.path.exists(path):
                continue
            if people_file(file["name"]):
                print("개인정보라서 안 읽음:", file["name"])
                continue
            if kind not in READERS:
                print("못 읽는 종류:", file["name"])
                continue
            if not file["url"].startswith("https://kau.ac.kr/"):
                print("학교 주소가 아님:", file["url"])
                continue
            try:
                answer = requests.get(file["url"], timeout=30)
                answer.raise_for_status()
                if len(answer.content) > MAX_SIZE:
                    raise ValueError("파일이 너무 큼")
                text, same = READERS[kind](answer.content)
            except Exception as e:
                print("실패:", file["name"], "/", type(e).__name__, e)
                if try_later(e):
                    n["file_failed"] = True
                continue
            with open(path, "w", encoding="utf-8") as f:
                f.write(hide_people(text))
            if same and text:
                print("저장:", file["name"], len(text), "글자")
            else:
                print("확인 필요:", file["name"])
                with open("data/file_check.txt", "a", encoding="utf-8") as f:
                    f.write(path + " / " + file["name"] + " / " + n["url"] + "\n")
            time.sleep(0.5)

    # 10. 읽은 글자를 data.json에 합치기
    for n in todo:
        texts = []
        for file in n["files"]:
            if os.path.exists(text_path(file)) and not people_file(file["name"]):
                with open(text_path(file), encoding="utf-8") as f:
                    texts.append("[첨부: " + file["name"] + "]\n" + f.read())
        if texts:
            n["file_text"] = "\n\n".join(texts)

    with open("data/data.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print("data.json에 합치기 완료")

if __name__ == "__main__":
    main()
