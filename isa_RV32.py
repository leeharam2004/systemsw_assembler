from instructions import OperandType as OT
rd, rs1, rs2, imm = OT.rd, OT.rs1, OT.rs2, OT.imm
'''
rd = auto()
rs1 = auto()
rs2 = auto()
imm = auto()
'''
from instructions import OperR, OperI, OperS, OperB, OperU, OperJ, OperPseudo
from instructions import InsEntry

_OPTAB_LIST = [
    OperR("add", [rd, rs1, rs2]),

    # ---- 가상 명령어가 확장될 때 쓰는 실제 명령어 (make()가 OPTAB[name].type을 봐야 해서 필요) ----
    OperR("sub",  [rd, rs1, rs2]), OperR("slt",  [rd, rs1, rs2]), OperR("sltu", [rd, rs1, rs2]),
    OperI("addi", [rd, rs1, imm]), OperI("xori", [rd, rs1, imm]), OperI("sltiu", [rd, rs1, imm]),
    OperB("beq",  [rs1, rs2, imm]), OperB("bne",  [rs1, rs2, imm]),
    OperB("blt",  [rs1, rs2, imm]), OperB("bge",  [rs1, rs2, imm]),
    OperB("bltu", [rs1, rs2, imm]), OperB("bgeu", [rs1, rs2, imm]),
    OperU("lui",  [rd, imm]), OperU("auipc", [rd, imm]),
    OperJ("jal",  [rd, imm]),
    OperI("jalr", [rd, rs1, imm]),

    # ---- 가상 명령어 (아래 PSEUDO 테이블에서 실제 명령어로 확장) ----
    # 같은 이름인데 피연산자 개수가 다른 것(jal label / jalr rs)은 "이름/개수"로 등록
    OperPseudo("nop",  []),
    OperPseudo("li",   [rd, imm]),
    OperPseudo("la",   [rd, imm]),
    OperPseudo("mv",   [rd, rs1]),
    OperPseudo("not",  [rd, rs1]),
    OperPseudo("neg",  [rd, rs1]),
    OperPseudo("seqz", [rd, rs1]), OperPseudo("snez", [rd, rs1]),
    OperPseudo("sltz", [rd, rs1]), OperPseudo("sgtz", [rd, rs1]),
    OperPseudo("beqz", [rs1, imm]), OperPseudo("bnez", [rs1, imm]),
    OperPseudo("blez", [rs1, imm]), OperPseudo("bgez", [rs1, imm]),
    OperPseudo("bltz", [rs1, imm]), OperPseudo("bgtz", [rs1, imm]),
    OperPseudo("bgt",  [rs1, rs2, imm]), OperPseudo("ble",  [rs1, rs2, imm]),
    OperPseudo("bgtu", [rs1, rs2, imm]), OperPseudo("bleu", [rs1, rs2, imm]),
    OperPseudo("j",      [imm]),
    OperPseudo("jal/1",  [imm]),
    OperPseudo("jr",     [rs1]),
    OperPseudo("jalr/1", [rs1]),
    OperPseudo("ret",    []),
    OperPseudo("call",   [imm]),
    OperPseudo("tail",   [imm]),
]
OPTAB = {op.name: op for op in _OPTAB_LIST}

assert len(OPTAB) == len(_OPTAB_LIST), "명령어 이름이 중복되었습니다."


_ABI = ["zero","ra","sp","gp","tp","t0","t1","t2",
        "s0","s1","a0","a1","a2","a3","a4","a5",
        "a6","a7","s2","s3","s4","s5","s6","s7",
        "s8","s9","s10","s11","t3","t4","t5","t6"]

REGS = {name: i for i, name in enumerate(_ABI)}
REGS |= {f"x{i}": i for i in range(32)}
REGS["fp"] = 8

REGS["sp"]   # 2


# ================ 가상 명령어 확장 ================
ZERO, RA, T1 = REGS["zero"], REGS["ra"], REGS["t1"]

def make(src: InsEntry, name: str, **ops) -> InsEntry:
    """src(가상 명령어)의 줄번호/섹션을 물려받은 실제 명령어 하나. 주소(faddress)는 parser가 다시 매김"""
    return InsEntry(name=name, line=src.line, type=OPTAB[name].type,
                    section=src.section, faddress=src.faddress, **ops)

def _target(src):
    """분기/점프 목적지: 숫자면 imm 그대로, 라벨이면 symbol + pcrel (pass 2에서 계산)"""
    if src.symbol is not None:
        return dict(symbol=src.symbol, reloc="pcrel")
    return dict(imm=src.imm)

def _split_hi_lo(v):
    """32비트 값 -> lui용 hi(20비트) + addi용 lo(부호 있는 12비트). (hi << 12) + lo == v"""
    v &= 0xFFFFFFFF
    lo = ((v & 0xFFF) ^ 0x800) - 0x800      # 하위 12비트를 부호 확장 (0x800 이상이면 음수)
    hi = ((v - lo) >> 12) & 0xFFFFF         # lo가 음수면 hi가 1 커져서 보정됨
    return hi, lo

def _li(s):
    if s.symbol is not None:   # 아직 값을 모르는 심볼 -> 항상 2개, 값은 pass 2에서
        return [make(s, "lui",  rd=s.rd, symbol=s.symbol, reloc="hi"),
                make(s, "addi", rd=s.rd, rs1=s.rd, symbol=s.symbol, reloc="lo")]
    if -2048 <= s.imm <= 2047:  # 12비트에 들어가면 addi 하나
        return [make(s, "addi", rd=s.rd, rs1=ZERO, imm=s.imm)]
    hi, lo = _split_hi_lo(s.imm)
    return [make(s, "lui",  rd=s.rd, imm=hi),
            make(s, "addi", rd=s.rd, rs1=s.rd, imm=lo)]

def _la(s):
    if s.symbol is None:       # .equ 상수처럼 이미 숫자면 li와 같음
        return _li(s)
    return [make(s, "auipc", rd=s.rd, symbol=s.symbol, reloc="pcrel_hi"),
            make(s, "addi",  rd=s.rd, rs1=s.rd, symbol=s.symbol, reloc="pcrel_lo")]

def _far_jump(s, link_rd, tmp):
    """call / tail: auipc tmp, %pcrel_hi(라벨) ; jalr link_rd, tmp, %pcrel_lo(라벨)"""
    if s.symbol is None:
        raise ValueError(f"{s.name}에는 라벨이 필요합니다")
    return [make(s, "auipc", rd=tmp, symbol=s.symbol, reloc="pcrel_hi"),
            make(s, "jalr",  rd=link_rd, rs1=tmp, symbol=s.symbol, reloc="pcrel_lo")]

PSEUDO = {
    "nop":  lambda e: [make(e, "addi",  rd=ZERO, rs1=ZERO, imm=0)],
    "li":   _li,
    "la":   _la,
    "mv":   lambda e: [make(e, "addi",  rd=e.rd, rs1=e.rs1, imm=0)],
    "not":  lambda e: [make(e, "xori",  rd=e.rd, rs1=e.rs1, imm=-1)],
    "neg":  lambda e: [make(e, "sub",   rd=e.rd, rs1=ZERO, rs2=e.rs1)],
    "seqz": lambda e: [make(e, "sltiu", rd=e.rd, rs1=e.rs1, imm=1)],
    "snez": lambda e: [make(e, "sltu",  rd=e.rd, rs1=ZERO, rs2=e.rs1)],
    "sltz": lambda e: [make(e, "slt",   rd=e.rd, rs1=e.rs1, rs2=ZERO)],
    "sgtz": lambda e: [make(e, "slt",   rd=e.rd, rs1=ZERO, rs2=e.rs1)],
    # 0과 비교하는 분기
    "beqz": lambda e: [make(e, "beq",  rs1=e.rs1, rs2=ZERO, **_target(e))],
    "bnez": lambda e: [make(e, "bne",  rs1=e.rs1, rs2=ZERO, **_target(e))],
    "blez": lambda e: [make(e, "bge",  rs1=ZERO, rs2=e.rs1, **_target(e))],
    "bgez": lambda e: [make(e, "bge",  rs1=e.rs1, rs2=ZERO, **_target(e))],
    "bltz": lambda e: [make(e, "blt",  rs1=e.rs1, rs2=ZERO, **_target(e))],
    "bgtz": lambda e: [make(e, "blt",  rs1=ZERO, rs2=e.rs1, **_target(e))],
    # 레지스터 순서만 바꾸는 분기
    "bgt":  lambda e: [make(e, "blt",  rs1=e.rs2, rs2=e.rs1, **_target(e))],
    "ble":  lambda e: [make(e, "bge",  rs1=e.rs2, rs2=e.rs1, **_target(e))],
    "bgtu": lambda e: [make(e, "bltu", rs1=e.rs2, rs2=e.rs1, **_target(e))],
    "bleu": lambda e: [make(e, "bgeu", rs1=e.rs2, rs2=e.rs1, **_target(e))],
    # 점프
    "j":      lambda e: [make(e, "jal",  rd=ZERO, **_target(e))],
    "jal/1":  lambda e: [make(e, "jal",  rd=RA,   **_target(e))],
    "jr":     lambda e: [make(e, "jalr", rd=ZERO, rs1=e.rs1, imm=0)],
    "jalr/1": lambda e: [make(e, "jalr", rd=RA,   rs1=e.rs1, imm=0)],
    "ret":    lambda e: [make(e, "jalr", rd=ZERO, rs1=RA,    imm=0)],
    "call":   lambda e: _far_jump(e, RA, RA),
    "tail":   lambda e: _far_jump(e, ZERO, T1),
}

# OPTAB의 가상 명령어 선언과 PSEUDO 확장 함수가 1:1인지 확인
assert set(PSEUDO) == {op.name for op in _OPTAB_LIST if isinstance(op, OperPseudo)}, "PSEUDO 테이블 불일치"
