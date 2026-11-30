'''
file open and parse - 

1. 파일 저장할 데이터클래스
2. 리스트는 여기서 만들어서 채우고 넘기기

text data bss 3개의 list 만들기
'''
DEBUG = True
_FILE_IN_PATH = 'code.s'

class Parser:
    pass
class InstructionParser(Parser):
    pass

def _chk_delimiter_letter(letter):
    if letter in ["#", ":", ","]:
        return letter
    else:
        return None
def _chk_delimiter(word):
    front = word[0]
    end = word[-1]

    if 

def parse(file_in_path):
    with open(file_in_path, "r", encoding="utf-8") as file:
        for line in file:
            _parser = None
            for word in line.split():
                # 주석 체크
                if word[0] == "#":
                    break
                if _parser is not None:
                    _parser.parse(word)
                else:

                if DEBUG:
                    print(f'"{word}", ', end="")
            print()

if __name__ == "__main__":
    