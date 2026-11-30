'''
여기서는 path 검증 후 parser py에 보내주기
parser py에서 받아서 dataclass 돼있는 배열 보내기

'''


'''
path pathlib path 사용
# main.py
import sys
from pathlib import Path

if len(sys.argv) != 2:
    sys.exit("usage: python main.py <file.s>")
path = Path(sys.argv[1])
if not path.is_file():
    sys.exit(f"파일 없음: {path}")
text = path.read_text(encoding="utf-8")
lines = parse(text)   # 파서는 문자열만 받음
'''