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

DEBUG = 3 # debug 2 일단 안쓸거임

'''
DEBUG 1: debug msg print
DEBUG 2: unknown oper 그냥 넘어가기
''' 

from abc import ABC, abstractmethod

from common import AsmError
from instructions import InsType, InsEntry, SymEntry
from instructions import OperandType as OT
from isa_RV32 import OPTAB, REGS


class Parser(ABC):
    shared_ins_table = []
    shared_sym_table = {}
    shared_data_table = []
    shared_bss_table = []
    current_mode = "text" # 시간없음, str로 possible values [text, data, bss]
    locctr = {"text": 0, "data": 0, "bss": 0}
    def __init__(self, line_no: int):
        self.line_no = line_no

    @abstractmethod
    def parse_line(self, name, args):
        # TODO: 여기(이 메서드의 모든 구현)서 sanitization 진행해야됨 여기서 하는게 아니라 child class 모두에서 현재 0/3
        pass

class InstructionParser(Parser):
    def parse_line(self, name, args):
        if Parser.current_mode != 'text':
            if DEBUG == 2:
                print("--Instruction-- Not in text mode")
                return
            raise AsmError(self.line_no, "명령어는 텍스트 모드에서만 사용 가능합니다.")

        op = OPTAB.get(name)
        if op is None:
            raise AsmError(self.line_no, f"--instruction-- {name} missing")


        entry = InsEntry(name=name, line=self.line_no, type=op.type, section=Parser.current_mode, faddress=Parser.locctr[Parser.current_mode])


        if len(args) != len(op.operands):
            raise AsmError(self.line_no, f"'{name}' needs {len(op.operands)} operands")

        for ot, value in zip(op.operands, args):   # args = 파싱한 숫자들
            if ot != OT.imm:
                value = REGS.get(value)
                if value is None:
                    raise AsmError(self.line_no, f"--instruction debug--wtf?? tsnotsupposedtodothis {ot.name}")
            setattr(entry, ot.name, value)

        Parser.shared_ins_table.append(entry)
        if entry.type == InsType.PSEUDO:
            #TODO: size 결정 어떻게??
            Parser.locctr[Parser.current_mode] += 8 # TODO:Remove ASAP
        else:
            Parser.locctr[Parser.current_mode] += 4

        if DEBUG: print("instruction:", op.name, entry)

class DirectiveParser(Parser):
    def parse_line(self, op, args):
        if op[0] == ".":
            op = op[1:]
        else:
            raise AsmError(self.line_no, "--directive debug-- something is wrong")

        if op in ['text', 'data', 'bss']:
            Parser.current_mode = op
            return

        elif op in ['equ', 'global', 'globl']:
            if op == 'equ':
                Parser.shared_sym_table[args[0]] = SymEntry(defined=True, faddress=int(args[1], 0), is_directive=True) # TODO: try-catch!! args size 확인/검증!! 기존엔트리 덮어쓸수있음
            else:
                for arg in args:
                    if arg in Parser.shared_sym_table:
                        Parser.shared_sym_table[arg].is_global=True
                    else:
                        Parser.shared_sym_table[arg] = SymEntry(defined=False, is_global=True)

        # TODO: 나머지 지시어도 받아야됨
        
        else:
            raise AsmError(self.line_no, f"잘못된 Directive: {op}")

        

        if DEBUG: print("directive:", op, args)

class LabelParser(Parser):
    def parse_line(self, name, args):
        if name in Parser.shared_sym_table:
            if Parser.shared_sym_table[name].defined:
                raise AsmError(self.line_no, "label 중복")
            else:
                Parser.shared_sym_table[name].define(section=Parser.current_mode, faddress=Parser.locctr[Parser.current_mode])
    
        else:
            Parser.shared_sym_table[name] = SymEntry(defined=True, section=Parser.current_mode, faddress=Parser.locctr[Parser.current_mode])
            
        if DEBUG: print("label:", Parser.shared_sym_table[name])

        


'''
파싱 방식 결정 기록 (2026-11-26, Claude와 논의)
참고: https://claude.ai/code/project/chan_01K47WkXdKur6wFGCBkiegkY
[처음 설계] line.split() 후 첫 단어로 파서 선택 ('.'→지시어, OPTAB→InstructionParser)
[문제점] 구분자가 단어에 붙어 나옴 ("t0,t1,t2", ":add", "1#주iu석"), 상태 관리 복잡
[최종] # 제거 → ':' 라벨 분리 → 니모닉/나머지 → ',' 인자 분리 → '.'/OPTAB 분기

그냥 split이랑 partition을 합친 함수를 새로 만들어서
긴 list에다가 각 word랑 word 사이에 기호가 있으면 그 기호는 새 list element에 넣고 해도 됐을듯
'''
def parse(file_in_path):
    
    with open(file_in_path, "r", encoding="utf-8") as file:
        for lineno, line in enumerate(file, 1):
            line = line.split('#', 1)[0] # 주석 제거
            if not line:
                continue

            label = None
            if ':' in line:
                label, _, line = line.partition(':')
                label = label.strip()
            line = line.strip()

            if label:
                try:
                    LabelParser(lineno).parse_line(label, None)
                except AsmError as e:
                    if DEBUG == 3:
                        print(e); continue
                    raise

            if not line:
                continue

            if line.startswith('.'):
                P = DirectiveParser(lineno)
            else:
                P = InstructionParser(lineno)

            line = line.split(None, 1)
            op = line[0]
            args = [s.strip() for s in line[1].split(',')] if len(line) > 1 else []

            try:
                P.parse_line(op, args) # unsanitized!!!!
            except AsmError as e:
                if DEBUG == 3:
                    print(e); continue
                raise

    '''
    TODO:
    # parse()의 for 루프 끝난 뒤
    for name, sym in Parser.shared_sym_table.items():
        if not sym.defined:
            raise AsmError(None, f"'{name}' is declared .global but never defined")
    '''

    return Parser.shared_sym_table, Parser.shared_ins_table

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
    import pprint
    _FILE_IN_PATH = 'code.s'
    _, ins_table = parse(_FILE_IN_PATH)

    pprint.pprint(ins_table)

