'''
file open and parse - 

1. 파일 저장할 데이터클래스
2. 리스트는 여기서 만들어서 채우고 넘기기

text data bss 3개의 list 만들기
'''

'''
TODO:
Sanity Check 어떻게할지 모르겠음 - 정해야됨
'''

DEBUG = True


from abc import ABC, abstractmethod

from common import AsmError

class Parser(ABC):
    @abstractmethod
    def parse_line(self, op, args):
        pass

class InstructionParser(Parser):
    def parse_line(self, op, args):
        # TODO: 아직 안만듦
        if DEBUG: print("instruction:", op, args)

class DirectiveParser(Parser):
    def parse_line(self, op, args):
        # TODO: 아직 안만듦
        if DEBUG: print("directive:", op, args)


'''
파싱 방식 결정 기록 (2026-11-26, Claude와 논의)
참고: https://claude.ai/code/project/chan_01K47WkXdKur6wFGCBkiegkY
[처음 설계] line.split() 후 첫 단어로 파서 선택 ('.'→지시어, OPTAB→InstructionParser)
[문제점] 구분자가 단어에 붙어 나옴 ("t0,t1,t2", ":add", "1#주석"), 상태 관리 복잡
[최종] # 제거 → ':' 라벨 분리 → 니모닉/나머지 → ',' 인자 분리 → '.'/OPTAB 분기

그냥 split이랑 partition을 합친 함수를 새로 만들어서
긴 list에다가 각 word랑 word 사이에 기호가 있으면 그 기호는 새 list element에 넣고 해도 됐을듯
'''
def parse(file_in_path):
    with open(file_in_path, "r", encoding="utf-8") as file:
        for line in file:
            line = line.split('#', 1)[0] # 주석 제거
            if not line:
                continue

            label = None
            if ':' in line:
                label, _, line = line.partition(':')
                label = label.strip()
            line = line.strip()

            if label:
                if DEBUG: print("label:", label)
                #TODO:여기다가 label 주소 저장하는거 써야될듯?
                #어케할지 모르겠다

            if not line:
                continue

            if line.startswith('.'):
                P = DirectiveParser()
            else:
                P = InstructionParser()

            line = line.split(None, 1)
            op = line[0]
            args = [s.strip() for s in line[1].split(',')] if len(line) > 1 else []

            P.parse_line(op, args)

'''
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
                    pass
                if DEBUG:
                    print(f'"{word}", ', end="")
            print()
'''


if __name__ == "__main__":
    _FILE_IN_PATH = 'code.s'
    parse(_FILE_IN_PATH)

