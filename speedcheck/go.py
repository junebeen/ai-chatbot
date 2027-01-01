"""속도 실험 실행: .env의 첫 번째 GEMINI_API_KEY(사이트 주인 키)를 환경 변수로만 넘긴다. 키는 출력하지 않는다.
쓰는 법: python go.py <.env 경로> <speedtest.py에 줄 것들...>"""
import os, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__))
keys = [l.split("=", 1)[1].strip().strip("\"'") for l in open(sys.argv[1], encoding="utf-8-sig") if l.strip().startswith("GEMINI_API_KEY")]
which = int(os.environ.get("KEY_LINE", "1"))  # 몇 번째 키 줄을 쓸지 (1 = 사이트 주인, 2 = 팀원)
print("키 줄 수:", len(keys), "-", which, "번째 것을 써요")
env = {**os.environ, "GEMINI_API_KEY": keys[which - 1], "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
sys.exit(subprocess.run([sys.executable, os.path.join(here, os.environ.get("SCRIPT", "speedtest.py")), *sys.argv[2:]], env=env).returncode)
