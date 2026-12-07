from instructions import OperandType as OT
from instructions import InsEntry
from instructions import OperR, OperI, OperS, OperB, OperU, OperJ, OperPseudo

rd, rs1, rs2, imm, csr = OT.rd, OT.rs1, OT.rs2, OT.imm, OT.csr

# 피연산자 목록 = 어셈블리에 쓰는 순서. 이름이 InsEntry 필드 이름과 같아서 parser가 zip + setattr로 채움
# 메모리 피연산자 off(reg)는 parser가 [off, reg] 두 개로 쪼개서 imm, rs1 자리에 넣음
_SHAMT = (0, 31)

# opcode
OP, OP_IMM, LOAD, STORE, BRANCH = 0b0110011, 0b0010011, 0b0000011, 0b0100011, 0b1100011
LUI, AUIPC, JAL, JALR, SYSTEM, MISC_MEM = 0b0110111, 0b0010111, 0b1101111, 0b1100111, 0b1110011, 0b0001111

def _R(name, f3, f7=0):
    return OperR(name, [rd, rs1, rs2], opcode=OP, funct3=f3, funct7=f7)

def _I(name, f3, f7=0, imm_range=None):
    return OperI(name, [rd, rs1, imm], imm_range, opcode=OP_IMM, funct3=f3, funct7=f7)

def _LOAD(name, f3):
    return OperI(name, [rd, imm, rs1], opcode=LOAD, funct3=f3)

def _STORE(name, f3):
    return OperS(name, [rs2, imm, rs1], opcode=STORE, funct3=f3)

def _BR(name, f3):
    return OperB(name, [rs1, rs2, imm], opcode=BRANCH, funct3=f3)

def _CSR(name, f3):
    return OperI(name, [rd, csr, rs1], opcode=SYSTEM, funct3=f3)

def _CSRI(name, f3):   # imm = 5비트 상수 (인코딩할 때 rs1 자리에 들어감)
    return OperI(name, [rd, csr, imm], _SHAMT, opcode=SYSTEM, funct3=f3)

def _FIXED(name, word):
    return OperI(name, [], fixed=word)

_OPTAB_LIST = [
    # ---------------- RV32I R형 10개 ----------------
    _R("add", 0b000), _R("sub", 0b000, 0b0100000),
    _R("sll", 0b001), _R("slt", 0b010), _R("sltu", 0b011), _R("xor", 0b100),
    _R("srl", 0b101), _R("sra", 0b101, 0b0100000),
    _R("or",  0b110), _R("and", 0b111),
    # ---------------- RV32M 8개 (funct7 = 0000001) ----------------
    _R("mul",  0b000, 1), _R("mulh",  0b001, 1), _R("mulhsu", 0b010, 1), _R("mulhu", 0b011, 1),
    _R("div",  0b100, 1), _R("divu",  0b101, 1), _R("rem",    0b110, 1), _R("remu",  0b111, 1),
    # ---------------- I형 산술 9개 ----------------
    _I("addi", 0b000), _I("slti", 0b010), _I("sltiu", 0b011),
    _I("xori", 0b100), _I("ori",  0b110), _I("andi",  0b111),
    _I("slli", 0b001, imm_range=_SHAMT),
    _I("srli", 0b101, imm_range=_SHAMT),
    _I("srai", 0b101, 0b0100000, imm_range=_SHAMT),
    # ---------------- 로드 5개 (lw rd, off(rs1)) ----------------
    _LOAD("lb", 0b000), _LOAD("lh", 0b001), _LOAD("lw", 0b010), _LOAD("lbu", 0b100), _LOAD("lhu", 0b101),
    # ---------------- 스토어 3개 (sw rs2, off(rs1)) ----------------
    _STORE("sb", 0b000), _STORE("sh", 0b001), _STORE("sw", 0b010),
    # ---------------- 분기 6개 ----------------
    _BR("beq", 0b000), _BR("bne", 0b001), _BR("blt", 0b100),
    _BR("bge", 0b101), _BR("bltu", 0b110), _BR("bgeu", 0b111),
    # ---------------- U형 / 점프 ----------------
    OperU("lui",   [rd, imm], opcode=LUI),
    OperU("auipc", [rd, imm], opcode=AUIPC),
    OperJ("jal",   [rd, imm], opcode=JAL),
    OperI("jalr",  [rd, rs1, imm], opcode=JALR, funct3=0b000),   # jalr rd, rs1, off 또는 jalr rd, off(rs1)
    # ---------------- 시스템 (고정 인코딩) ----------------
    _FIXED("ecall",  0x00000073), _FIXED("ebreak", 0x00100073), _FIXED("fence", 0x0FF0000F),
    _FIXED("mret",   0x30200073), _FIXED("wfi",    0x10500073),
    # ---------------- CSR 6개 ----------------
    _CSR("csrrw", 0b001), _CSR("csrrs", 0b010), _CSR("csrrc", 0b011),
    _CSRI("csrrwi", 0b101), _CSRI("csrrsi", 0b110), _CSRI("csrrci", 0b111),

    # ================ 가상 명령어 (아래 PSEUDO 테이블에서 실제 명령어로 확장) ================
    # 같은 이름인데 피연산자 개수가 다른 경우(jal label / jalr rs)는 "이름/개수"로 등록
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
    OperPseudo("j",    [imm]),
    OperPseudo("jal/1",  [imm]),
    OperPseudo("jr",     [rs1]),
    OperPseudo("jalr/1", [rs1]),
    OperPseudo("ret",  []),
    OperPseudo("call", [imm]),
    OperPseudo("tail", [imm]),
    OperPseudo("csrr",  [rd, csr]),
    OperPseudo("csrw",  [csr, rs1]), OperPseudo("csrs",  [csr, rs1]),
    OperPseudo("csrc",  [csr, rs1]),
    OperPseudo("csrwi", [csr, imm]), OperPseudo("csrsi", [csr, imm]),
    OperPseudo("csrci", [csr, imm]),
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

ZERO, RA, T1 = 0, 1, 6

# 예제에 나오는 머신 모드 CSR (숫자로 직접 써도 됨: csrr t0, 0x342)
CSRS = {
    "mstatus": 0x300, "misa": 0x301, "mie": 0x304, "mtvec": 0x305,
    "mscratch": 0x340, "mepc": 0x341, "mcause": 0x342, "mtval": 0x343, "mip": 0x344,
    "mhartid": 0xF14,
}


# ================ 가상 명령어 확장 ================
def make(src: InsEntry, name: str, **ops) -> InsEntry:
    """src(가상 명령어)의 줄번호/섹션을 물려받은 실제 명령어 하나 만들기. 주소는 parser가 다시 매김"""
    return InsEntry(name=name, line=src.line, type=OPTAB[name].type,
                    section=src.section, faddress=src.faddress, **ops)

def _target(src):
    """분기/점프 목적지: 숫자면 imm, 라벨이면 symbol + pcrel"""
    if src.symbol is not None:
        return dict(symbol=src.symbol, reloc="pcrel")
    return dict(imm=src.imm)

def _split_hi_lo(v):
    """32비트 값 v를 lui용 hi(20비트) + addi용 lo(부호 있는 12비트)로. (hi << 12) + lo == v (mod 2^32)"""
    v &= 0xFFFFFFFF
    lo = ((v & 0xFFF) ^ 0x800) - 0x800      # 하위 12비트를 부호 확장
    hi = ((v - lo) >> 12) & 0xFFFFF         # lo가 음수면 hi에 1을 더해 보정하는 효과
    return hi, lo

def _li(s):
    if s.symbol is not None:   # 아직 값을 모르는 심볼 -> 항상 2개, 값은 pass 2에서
        return [make(s, "lui",  rd=s.rd, symbol=s.symbol, reloc="hi"),
                make(s, "addi", rd=s.rd, rs1=s.rd, symbol=s.symbol, reloc="lo")]
    if -2048 <= s.imm <= 2047:
        return [make(s, "addi", rd=s.rd, rs1=ZERO, imm=s.imm)]
    hi, lo = _split_hi_lo(s.imm)
    return [make(s, "lui",  rd=s.rd, imm=hi),
            make(s, "addi", rd=s.rd, rs1=s.rd, imm=lo)]

def _la(s):
    if s.symbol is None:       # .equ 상수처럼 이미 숫자인 경우는 li와 같음
        return _li(s)
    return [make(s, "auipc", rd=s.rd, symbol=s.symbol, reloc="pcrel_hi"),
            make(s, "addi",  rd=s.rd, rs1=s.rd, symbol=s.symbol, reloc="pcrel_lo")]

def _far_jump(s, link_rd, tmp):
    """call / tail: auipc tmp, %pcrel_hi(sym) ; jalr link_rd, tmp, %pcrel_lo(sym)"""
    if s.symbol is None:
        raise ValueError("call/tail에는 라벨이 필요합니다")
    return [make(s, "auipc", rd=tmp, symbol=s.symbol, reloc="pcrel_hi"),
            make(s, "jalr",  rd=link_rd, rs1=tmp, symbol=s.symbol, reloc="pcrel_lo")]

PSEUDO = {
    "nop":  lambda s: [make(s, "addi", rd=ZERO, rs1=ZERO, imm=0)],
    "li":   _li,
    "la":   _la,
    "mv":   lambda s: [make(s, "addi",  rd=s.rd, rs1=s.rs1, imm=0)],
    "not":  lambda s: [make(s, "xori",  rd=s.rd, rs1=s.rs1, imm=-1)],
    "neg":  lambda s: [make(s, "sub",   rd=s.rd, rs1=ZERO, rs2=s.rs1)],
    "seqz": lambda s: [make(s, "sltiu", rd=s.rd, rs1=s.rs1, imm=1)],
    "snez": lambda s: [make(s, "sltu",  rd=s.rd, rs1=ZERO, rs2=s.rs1)],
    "sltz": lambda s: [make(s, "slt",   rd=s.rd, rs1=s.rs1, rs2=ZERO)],
    "sgtz": lambda s: [make(s, "slt",   rd=s.rd, rs1=ZERO, rs2=s.rs1)],
    # 0과 비교하는 분기
    "beqz": lambda s: [make(s, "beq",  rs1=s.rs1, rs2=ZERO, **_target(s))],
    "bnez": lambda s: [make(s, "bne",  rs1=s.rs1, rs2=ZERO, **_target(s))],
    "blez": lambda s: [make(s, "bge",  rs1=ZERO, rs2=s.rs1, **_target(s))],
    "bgez": lambda s: [make(s, "bge",  rs1=s.rs1, rs2=ZERO, **_target(s))],
    "bltz": lambda s: [make(s, "blt",  rs1=s.rs1, rs2=ZERO, **_target(s))],
    "bgtz": lambda s: [make(s, "blt",  rs1=ZERO, rs2=s.rs1, **_target(s))],
    # 두 레지스터 순서만 바꾸는 분기
    "bgt":  lambda s: [make(s, "blt",  rs1=s.rs2, rs2=s.rs1, **_target(s))],
    "ble":  lambda s: [make(s, "bge",  rs1=s.rs2, rs2=s.rs1, **_target(s))],
    "bgtu": lambda s: [make(s, "bltu", rs1=s.rs2, rs2=s.rs1, **_target(s))],
    "bleu": lambda s: [make(s, "bgeu", rs1=s.rs2, rs2=s.rs1, **_target(s))],
    # 점프
    "j":      lambda s: [make(s, "jal",  rd=ZERO, **_target(s))],
    "jal/1":  lambda s: [make(s, "jal",  rd=RA,   **_target(s))],
    "jr":     lambda s: [make(s, "jalr", rd=ZERO, rs1=s.rs1, imm=0)],
    "jalr/1": lambda s: [make(s, "jalr", rd=RA,   rs1=s.rs1, imm=0)],
    "ret":    lambda s: [make(s, "jalr", rd=ZERO, rs1=RA,    imm=0)],
    "call":   lambda s: [make(s, "jal", rd=RA, **_target(s))],   # 스펙: ±1 MiB 가정, 1명령
    "tail":   lambda s: _far_jump(s, ZERO, T1),
    # CSR
    "csrr":  lambda s: [make(s, "csrrs",  rd=s.rd, csr=s.csr, rs1=ZERO)],
    "csrw":  lambda s: [make(s, "csrrw",  rd=ZERO, csr=s.csr, rs1=s.rs1)],
    "csrs":  lambda s: [make(s, "csrrs",  rd=ZERO, csr=s.csr, rs1=s.rs1)],
    "csrc":  lambda s: [make(s, "csrrc",  rd=ZERO, csr=s.csr, rs1=s.rs1)],
    "csrwi": lambda s: [make(s, "csrrwi", rd=ZERO, csr=s.csr, imm=s.imm)],
    "csrsi": lambda s: [make(s, "csrrsi", rd=ZERO, csr=s.csr, imm=s.imm)],
    "csrci": lambda s: [make(s, "csrrci", rd=ZERO, csr=s.csr, imm=s.imm)],
}

# OPTAB에 가상 명령어로 선언된 것과 PSEUDO 확장 함수가 1:1로 맞는지 확인
assert set(PSEUDO) == {op.name for op in _OPTAB_LIST if isinstance(op, OperPseudo)}, "PSEUDO 테이블 불일치"
