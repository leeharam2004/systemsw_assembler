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

DEBUG = 0  # 1이면 파싱 과정 출력 (에러는 DEBUG와 상관없이 모아서 ParseResult.errors로)


from abc import ABC, abstractmethod

from common import AsmError
from instructions import InsType, InsEntry, SymEntry, ParseResult
from instructions import OperandType as OT
import re
import ast
from isa_RV32 import OPTAB, REGS, CSRS, PSEUDO

_MEM_RE = re.compile(r'([^()]*)\(\s*([A-Za-z0-9_]+)\s*\)')
# 라벨/심볼 이름: 영문자·숫자·_·. , 숫자로 시작 불가
_SYM_RE = re.compile(r'[A-Za-z_.][A-Za-z0-9_.]*')

# 어셈블러가 미리 정의하는 상수 (나머지 _data_start/_bss_start/_bss_end는 pass 2 레이아웃에서 정의)
TEXT_START = 0x00010000
STACK_TOP = 0x00040000
PREDEFINED_CONST = {"TEXT_START": TEXT_START, "_stack_top": STACK_TOP}
PREDEFINED_LAYOUT = ("_data_start", "_bss_start", "_bss_end")

def is_symbol(tok):
    return _SYM_RE.fullmatch(tok) is not None

DATA_DIRECTIVES = ('byte', 'half', 'word', 'ascii', 'asciz', 'space', 'align')


# ---------------- 데이터 지시어용 헬퍼 ----------------
_ESCAPES = {'n': '\n', 't': '\t', '0': '\0', '\\': '\\', '"': '"', "'": "'", 'r': '\r', 'b': '\b'}

def _unescape(body, line_no):
    """따옴표 안쪽 문자열의 \\n 같은 이스케이프를 실제 문자로"""
    out, i = [], 0
    while i < len(body):
        c = body[i]
        if c == '\\':
            if i + 1 >= len(body) or body[i + 1] not in _ESCAPES:
                raise AsmError(line_no, f"지원하지 않는 이스케이프: {body[i:i+2]}")
            out.append(_ESCAPES[body[i + 1]])
            i += 2
        else:
            out.append(c)
            i += 1
    return ''.join(out)

def _to_int(tok, line_no):
    """숫자 / 'A' 문자 / 정의된 .equ 심볼 / 그걸로 만든 상수식(1 << IRQ_KEY 등) -> int
    라벨처럼 지금 값을 모르는 이름이 들어 있으면 None"""
    tok = tok.strip()
    if is_symbol(tok):
        sym = Parser.shared_sym_table.get(tok)
        if sym is not None and sym.defined and sym.is_directive:   # .equ / 미리 정의된 상수
            return sym.faddress
        return None
    try:
        tree = ast.parse(tok, mode='eval')
    except SyntaxError:
        raise AsmError(line_no, f"잘못된 값: {tok}")
    try:
        return _eval_const(tree.body, line_no, tok)
    except _Unknown:
        return None

class _Unknown(Exception):
    """식 안에 아직 값을 모르는 이름(라벨 등)이 있음"""

_BINOPS = {
    ast.Add: lambda a, b: a + b, ast.Sub: lambda a, b: a - b, ast.Mult: lambda a, b: a * b,
    ast.Div: None, ast.FloorDiv: None, ast.Mod: lambda a, b: a % b,
    ast.LShift: lambda a, b: a << b, ast.RShift: lambda a, b: a >> b,
    ast.BitAnd: lambda a, b: a & b, ast.BitOr: lambda a, b: a | b, ast.BitXor: lambda a, b: a ^ b,
}
_UNOPS = {ast.USub: lambda a: -a, ast.UAdd: lambda a: a, ast.Invert: lambda a: ~a}

def _eval_const(node, line_no, tok):
    """파이썬 ast로 파싱한 식을 정수/문자/심볼/사칙·비트 연산만 허용해서 계산"""
    if isinstance(node, ast.Constant):
        if isinstance(node.value, int) and not isinstance(node.value, bool):
            return node.value
        if isinstance(node.value, str) and len(node.value) == 1:   # 'A', '\n'
            return ord(node.value)
    elif isinstance(node, ast.Name):
        sym = Parser.shared_sym_table.get(node.id)
        if sym is not None and sym.defined and sym.is_directive:   # .equ
            return sym.faddress
        raise _Unknown
    elif isinstance(node, ast.UnaryOp) and type(node.op) in _UNOPS:
        return _UNOPS[type(node.op)](_eval_const(node.operand, line_no, tok))
    elif isinstance(node, ast.BinOp) and type(node.op) in _BINOPS:
        a = _eval_const(node.left, line_no, tok)
        b = _eval_const(node.right, line_no, tok)
        if isinstance(node.op, (ast.Div, ast.FloorDiv, ast.Mod)) and b == 0:
            raise AsmError(line_no, f"0으로 나눔: {tok}")
        if isinstance(node.op, (ast.Div, ast.FloorDiv)):
            q = abs(a) // abs(b)                       # 어셈블러처럼 0 쪽으로 자르는 나눗셈
            return q if (a < 0) == (b < 0) else -q
        return _BINOPS[type(node.op)](a, b)
    raise AsmError(line_no, f"잘못된 값: {tok}")

def _split_args(rest):
    """',' 로 나누되 "..." / '...' 안의 ',' 는 무시"""
    args, cur, quote, i = [], [], None, 0
    while i < len(rest):
        c = rest[i]
        if quote:
            cur.append(c)
            if c == '\\' and i + 1 < len(rest):
                cur.append(rest[i + 1]); i += 1
            elif c == quote:
                quote = None
        elif c in '"\'':
            quote = c; cur.append(c)
        elif c == ',':
            args.append(''.join(cur).strip()); cur = []
        else:
            cur.append(c)
        i += 1
    args.append(''.join(cur).strip())
    return args

def _split_mem_operands(args, op):
    """'off(reg)' 하나를 [off, reg] 두 개로. 순서는 op 선언(imm, rs1 중 뭐가 먼저인지)을 따름"""
    out = []
    for tok in args:
        m = _MEM_RE.fullmatch(tok)
        if m:
            off = m.group(1).strip() or '0'
            reg = m.group(2).strip()
            if OT.rs1 in op.operands and OT.imm in op.operands \
                    and op.operands.index(OT.rs1) < op.operands.index(OT.imm):
                out += [reg, off]      # jalr rd, off(rs1) -> [rd, rs1, imm]
            else:
                out += [off, reg]      # lw rd, off(rs1)   -> [rd, imm, rs1]
        else:
            out.append(tok)
    return out


class Parser(ABC):
    shared_ins_table = []
    shared_sym_table = {}
    current_mode = "text" # 시간없음, str로 possible values [text, data, bss]
    locctr = {"text": 0, "data": 0, "bss": 0}
    section_bytes = {"text": bytearray(), "data": bytearray()}  # 데이터 지시어가 만든 실제 바이트 (bss는 크기만)
    word_fixups = []  # .word 라벨: (section, faddress, symbol, line_no) -> pass 2에서 채우기
    def __init__(self, line_no: int):
        self.line_no = line_no

    @classmethod
    def reset(cls):
        """parse()를 다시 불러도 이전 결과가 안 남게 공유 테이블 초기화"""
        cls.shared_ins_table = []
        cls.shared_sym_table = {name: SymEntry(defined=True, faddress=v, is_directive=True)
                                for name, v in PREDEFINED_CONST.items()}
        cls.current_mode = "text"
        cls.locctr = {"text": 0, "data": 0, "bss": 0}
        cls.section_bytes = {"text": bytearray(), "data": bytearray()}
        cls.word_fixups = []

    @abstractmethod
    def parse_line(self, name, args):
        # TODO: 여기(이 메서드의 모든 구현)서 sanitization 진행해야됨 여기서 하는게 아니라 child class 모두에서 현재 0/3
        pass

class InstructionParser(Parser):
    def parse_line(self, name, args):
        ln = self.line_no
        if Parser.current_mode != 'text':
            raise AsmError(ln, "명령어는 텍스트 모드에서만 사용 가능합니다.")

        # jal label / jalr rs 처럼 같은 이름인데 피연산자 개수가 다른 가상 명령어는 "이름/개수"로 먼저 찾음
        key = f"{name}/{len(args)}"
        op = OPTAB.get(key) or OPTAB.get(name)
        if op is None:
            raise AsmError(ln, f"알 수 없는 명령어: {name}")

        args = _split_mem_operands(args, op)
        if len(args) != len(op.operands):
            raise AsmError(ln, f"'{name}'의 피연산자는 {len(op.operands)}개여야 합니다 (받은 것: {len(args)}개)")

        entry = InsEntry(name=op.name, line=ln, type=op.type,
                         section=Parser.current_mode, faddress=Parser.locctr[Parser.current_mode])

        for ot, tok in zip(op.operands, args):
            if ot == OT.imm:
                value = _to_int(tok, ln)
                if value is None:
                    if not is_symbol(tok):
                        raise AsmError(ln, f"잘못된 값: {tok}")
                    entry.symbol = tok          # 라벨 -> pass 2에서 해결
            elif ot == OT.csr:
                value = CSRS.get(tok)
                if value is None:
                    value = _to_int(tok, ln)
                if value is None or not 0 <= value <= 0xFFF:
                    raise AsmError(ln, f"알 수 없는 CSR: {tok}")
            else:
                value = REGS.get(tok)
                if value is None:
                    raise AsmError(ln, f"잘못된 레지스터: {tok}")
            setattr(entry, ot.name, value)

        # 가상 명령어면 실제 명령어 여러 개로 확장, 아니면 그대로 1개
        if entry.type == InsType.PSEUDO:
            if entry.name == "li" and entry.imm is not None and not -2**31 <= entry.imm < 2**32:
                raise AsmError(ln, f"li 값이 32비트 범위를 벗어남: {entry.imm}")
            try:
                real = PSEUDO[entry.name](entry)
            except ValueError as e:
                raise AsmError(ln, str(e))
        else:
            real = [entry]

        for e in real:
            if e.imm is not None:
                OPTAB[e.name].check_imm(e.imm, ln)   # 숫자로 정해진 것만. 라벨은 pass 2에서 검사
            if e.symbol is not None and e.reloc is None:
                # 실제 명령어에 라벨을 직접 쓴 경우 (beq t0, t1, LOOP / jal ra, FUNC)
                e.reloc = "pcrel" if e.type in (InsType.B, InsType.J) else "abs"
            e.faddress = Parser.locctr['text']
            Parser.shared_ins_table.append(e)
            Parser.locctr['text'] += 4
            if DEBUG: print("instruction:", e)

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
                self.parse_equ(args)
            else:
                for arg in args:
                    if not is_symbol(arg):
                        raise AsmError(self.line_no, f"잘못된 심볼 이름: {arg}")
                    if arg in Parser.shared_sym_table:
                        Parser.shared_sym_table[arg].is_global=True
                    else:
                        Parser.shared_sym_table[arg] = SymEntry(defined=False, is_global=True)

        elif op in DATA_DIRECTIVES:
            self.parse_data(op, args)

        else:
            raise AsmError(self.line_no, f"잘못된 Directive: {op}")

        

        if DEBUG: print("directive:", op, args)

    def parse_equ(self, args):
        """.equ NAME, value  (value는 숫자/문자/앞에서 정의된 .equ로 만든 상수식)"""
        ln = self.line_no
        if len(args) != 2:
            raise AsmError(ln, ".equ는 인자 2개 (.equ NAME, value)")
        name, tok = args
        if not is_symbol(name):
            raise AsmError(ln, f"잘못된 심볼 이름: {name}")
        value = _to_int(tok, ln)
        if value is None:
            raise AsmError(ln, f".equ 값을 계산할 수 없습니다 (앞에서 정의된 상수만 가능): {tok}")
        sym = Parser.shared_sym_table.get(name)
        if sym is None:
            Parser.shared_sym_table[name] = SymEntry(defined=True, faddress=value, is_directive=True)
        elif sym.defined:
            raise AsmError(ln, f"이미 정의된 심볼: {name}")
        else:   # .global이 먼저 만든 빈 엔트리
            sym.define(faddress=value, is_directive=True)

    # ---------- .byte .half .word .ascii .asciz .space .align ----------
    def _emit(self, data: bytes):
        """현재 섹션 LOCCTR 위치에 바이트를 쓰고 LOCCTR 증가 (bss는 크기만)"""
        sec = Parser.current_mode
        if sec != 'bss':
            buf = Parser.section_bytes[sec]
            gap = Parser.locctr[sec] - len(buf)   # text 섹션은 명령어 자리가 비어 있음 -> 0으로 메워 둠
            buf.extend(b'\0' * gap)               # (pass 2에서 명령어 바이트로 덮어씀)
            buf.extend(data)
        Parser.locctr[sec] += len(data)

    def parse_data(self, op, args):
        ln, sec = self.line_no, Parser.current_mode
        if not args or args == ['']:
            raise AsmError(ln, f".{op}에 인자가 없습니다")
        if sec == 'bss' and op not in ('space', 'align'):
            raise AsmError(ln, f".bss에서는 .space/.align만 쓸 수 있습니다 (.{op})")

        if op in ('byte', 'half', 'word'):
            size, lo, hi = {'byte': (1, -128, 255),
                            'half': (2, -32768, 65535),
                            'word': (4, -2**31, 2**32 - 1)}[op]
            if op == 'half' and Parser.locctr[sec] % 2:
                raise AsmError(ln, ".half가 2바이트 정렬이 아닙니다 (.align 1 필요)")
            for tok in args:
                v = _to_int(tok, ln)
                if v is None:
                    if op == 'word' and is_symbol(tok):
                        # 라벨 주소 -> pass 2에서 해결. 자리만 0으로 잡아 둠
                        Parser.word_fixups.append((sec, Parser.locctr[sec], tok, ln))
                        v = 0
                    else:
                        raise AsmError(ln, f".{op} 값을 해석할 수 없습니다: {tok}")
                if not lo <= v <= hi:
                    raise AsmError(ln, f".{op} 범위 초과: {tok}")
                self._emit((v & ((1 << size * 8) - 1)).to_bytes(size, 'little'))

        elif op in ('ascii', 'asciz'):
            for tok in args:
                if len(tok) < 2 or tok[0] != '"' or tok[-1] != '"':
                    raise AsmError(ln, f".{op}는 \"문자열\"이 필요합니다: {tok}")
                data = _unescape(tok[1:-1], ln).encode('utf-8')
                self._emit(data + (b'\0' if op == 'asciz' else b''))

        elif op == 'space':
            if len(args) != 1:
                raise AsmError(ln, ".space는 인자 1개 (크기)")
            n = _to_int(args[0], ln)
            if n is None or n < 0:
                raise AsmError(ln, f".space 크기가 잘못됨: {args[0]}")
            self._emit(b'\0' * n)

        elif op == 'align':
            if len(args) != 1:
                raise AsmError(ln, ".align은 인자 1개 (k -> 2^k 정렬)")
            k = _to_int(args[0], ln)
            if k is None or not 0 <= k <= 12:
                raise AsmError(ln, f".align 값이 잘못됨: {args[0]}")
            pad = (-Parser.locctr[sec]) % (1 << k)
            self._emit(b'\0' * pad)

class LabelParser(Parser):
    def parse_line(self, name, args):
        if not is_symbol(name):
            raise AsmError(self.line_no, f"잘못된 라벨 이름: {name}")
        if name in PREDEFINED_LAYOUT:
            raise AsmError(self.line_no, f"미리 정의된 심볼은 라벨로 쓸 수 없습니다: {name}")
        if name in Parser.shared_sym_table:
            if Parser.shared_sym_table[name].defined:
                raise AsmError(self.line_no, f"중복 라벨: {name}")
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
def _strip_comment(line):
    """'#'부터 줄 끝까지 제거. 단 "..." / '...' 안의 '#'는 그대로 ('#' 문자 상수, 문자열)"""
    quote = None
    i = 0
    while i < len(line):
        c = line[i]
        if quote:
            if c == '\\':
                i += 1
            elif c == quote:
                quote = None
        elif c in '"\'':
            quote = c
        elif c == '#':
            return line[:i]
        i += 1
    return line

def _split_label(line):
    """'라벨: 나머지' -> (라벨, 나머지). ':' 앞이 라벨 모양이 아니면(문자열 속 ':' 등) 라벨 없음"""
    head, sep, rest = line.partition(':')
    if sep and is_symbol(head.strip()):
        return head.strip(), rest
    return None, line

def parse(file_in_path) -> ParseResult:
    Parser.reset()
    errors = []

    with open(file_in_path, "r", encoding="utf-8") as file:
        for lineno, line in enumerate(file, 1):
            line = _strip_comment(line)
            label, line = _split_label(line)
            line = line.strip()

            try:
                if label:
                    LabelParser(lineno).parse_line(label, None)
                if not line:
                    continue

                if line.startswith('.'):
                    P = DirectiveParser(lineno)
                else:
                    P = InstructionParser(lineno)

                parts = line.split(None, 1)
                op = parts[0]
                args = _split_args(parts[1]) if len(parts) > 1 else []
                P.parse_line(op, args)
            except AsmError as e:
                errors.append(e)   # 계속 읽어서 에러를 한 번에 다 보여줌

    # .global만 하고 정의 안 된 심볼
    for name, sym in Parser.shared_sym_table.items():
        if not sym.defined:
            errors.append(AsmError(None, f"'{name}'이(가) .global로 선언됐지만 정의되지 않았습니다"))

    return ParseResult(
        symbols=Parser.shared_sym_table,
        instructions=Parser.shared_ins_table,
        section_bytes=Parser.section_bytes,
        word_fixups=Parser.word_fixups,
        sizes=dict(Parser.locctr),
        errors=errors,
    )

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
    result = parse(_FILE_IN_PATH)

    pprint.pprint(result.instructions)
    pprint.pprint(result.symbols)
    for e in result.errors:
        print(e)

