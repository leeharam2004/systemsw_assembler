
from typing import Optional
from dataclasses import dataclass, field
from abc import ABC, abstractmethod
from enum import Enum, auto

from common import AsmError

class InsType(Enum):
    R = auto()
    I = auto()
    S = auto()
    B = auto()
    U = auto()
    J = auto()
    PSEUDO = auto()

class OperandType(Enum):
    rd = auto()
    rs1 = auto()
    rs2 = auto()
    imm = auto()
    csr = auto()   # csrrw 등의 CSR 번호 (mstatus, mtvec ...)


@dataclass
class InsEntry:
    name: str
    line: int
    type: InsType
    section: str
    faddress: int
    rd: Optional[int] = None   # 5bit
    rs1: Optional[int] = None  # 5bit
    rs2: Optional[int] = None  # 5bit
    imm: Optional[int] = None  # 12/20bit
    csr: Optional[int] = None  # 12bit CSR 번호
    # imm 자리에 아직 값을 모르는 심볼(라벨)이 오면 여기 기록 -> pass 2에서 imm 계산
    symbol: Optional[str] = None
    # pass 2가 symbol로 imm을 어떻게 만들지:
    #   "pcrel"    : 분기/jal  -> 심볼주소 - 이 명령어 주소
    #   "pcrel_hi" : auipc     -> (심볼주소 - 이 명령어 주소)의 상위 20비트
    #   "pcrel_lo" : auipc 바로 다음 addi/jalr -> (심볼주소 - 앞 auipc 주소)의 하위 12비트
    #   "hi" / "lo": lui/addi  -> 심볼 절대값의 상위 20 / 하위 12비트
    #   "abs"      : 그 외 (심볼 값을 그대로)
    reloc: Optional[str] = None

@dataclass
class SymEntry:
    defined: bool
    section: Optional[str] = None # 시간없음, str로 possible values [text, data, bss] or None
    faddress: Optional[int] = None # fake(상대)address
    is_directive: bool = False # False면 label

    # 일단 지금은 이거만 defined상관없이 값을 가질수 있음
    is_global: bool = False

    def define(self, section = None, faddress = None, is_directive = False):
        if self.defined:
            raise RuntimeError("define called twice")
        self.section = section
        self.faddress = faddress
        self.is_directive = is_directive
        self.defined = True


class Oper(ABC):
    """명령어 하나의 정의: 이름, 피연산자 모양, 인코딩에 필요한 opcode/funct3/funct7"""
    # imm 허용 범위 (min, max). 서브클래스마다 기본값, 필요하면 생성자에서 덮어씀
    imm_range: Optional[tuple[int, int]] = None

    def __init__(self, name: str, operands: list[OperandType], imm_range: Optional[tuple[int, int]] = None,
                 opcode: int = 0, funct3: int = 0, funct7: int = 0, fixed: Optional[int] = None):
        self.name = name
        self.operands = operands
        if imm_range is not None:
            self.imm_range = imm_range
        self.opcode = opcode
        self.funct3 = funct3
        self.funct7 = funct7
        self.fixed = fixed          # ecall/mret처럼 인코딩이 통째로 고정된 명령

    def check_imm(self, imm: int, line: int):
        """imm이 이 형식의 범위 안인지 (B/J는 짝수인지도) 검사"""
        if self.imm_range is not None:
            lo, hi = self.imm_range
            if not lo <= imm <= hi:
                raise AsmError(line, f"'{self.name}' 즉시값 범위 초과: {imm} ({lo}~{hi})")
        if self.type in (InsType.B, InsType.J) and imm % 2:
            raise AsmError(line, f"'{self.name}' 오프셋은 짝수여야 합니다: {imm}")

    def build_machine_code(self, e: "InsEntry") -> int:
        """InsEntry(imm까지 숫자로 다 채워진 것) -> 32비트 기계어"""
        if self.fixed is not None:
            return self.fixed
        return self._encode(e.rd or 0, e.rs1 or 0, e.rs2 or 0, e.imm or 0)

    @abstractmethod
    def _encode(self, rd: int, rs1: int, rs2: int, imm: int) -> int:
        pass


class OperR(Oper):
    type = InsType.R
    def _encode(self, rd, rs1, rs2, imm):
        return (self.funct7 << 25) | (rs2 << 20) | (rs1 << 15) | (self.funct3 << 12) | (rd << 7) | self.opcode

class OperI(Oper):
    type = InsType.I
    imm_range = (-2048, 2047)
    def build_machine_code(self, e):
        if self.fixed is not None:
            return self.fixed
        if e.csr is not None:
            # CSR 명령: imm[11:0] 자리에 CSR 번호, rs1 자리에 레지스터 또는 5비트 상수(csrr*i)
            rs1 = e.rs1 if e.rs1 is not None else (e.imm or 0)
            return self._encode(e.rd or 0, rs1, 0, e.csr)
        return self._encode(e.rd or 0, e.rs1 or 0, 0, e.imm or 0)

    def _encode(self, rd, rs1, rs2, imm):
        imm &= 0xFFF
        if self.funct7:             # srai: imm[11:5] = 0100000, imm[4:0] = shamt
            imm = (self.funct7 << 5) | (imm & 0x1F)
        return (imm << 20) | (rs1 << 15) | (self.funct3 << 12) | (rd << 7) | self.opcode

class OperS(Oper):
    type = InsType.S
    imm_range = (-2048, 2047)
    def _encode(self, rd, rs1, rs2, imm):
        return (((imm >> 5) & 0x7F) << 25) | (rs2 << 20) | (rs1 << 15) | (self.funct3 << 12) \
             | ((imm & 0x1F) << 7) | self.opcode

class OperB(Oper):
    type = InsType.B
    imm_range = (-4096, 4094)
    def _encode(self, rd, rs1, rs2, imm):
        return (((imm >> 12) & 0x1) << 31) | (((imm >> 5) & 0x3F) << 25) | (rs2 << 20) | (rs1 << 15) \
             | (self.funct3 << 12) | (((imm >> 1) & 0xF) << 8) | (((imm >> 11) & 0x1) << 7) | self.opcode

class OperU(Oper):
    type = InsType.U
    imm_range = (-(1 << 19), (1 << 20) - 1)
    def _encode(self, rd, rs1, rs2, imm):
        return ((imm & 0xFFFFF) << 12) | (rd << 7) | self.opcode

class OperJ(Oper):
    type = InsType.J
    imm_range = (-(1 << 20), (1 << 20) - 2)
    def _encode(self, rd, rs1, rs2, imm):
        return (((imm >> 20) & 0x1) << 31) | (((imm >> 1) & 0x3FF) << 21) | (((imm >> 11) & 0x1) << 20) \
             | (((imm >> 12) & 0xFF) << 12) | (rd << 7) | self.opcode

class OperPseudo(Oper):
    # 가상 명령어: 피연산자 모양만 선언하고, 실제 명령어로 바꾸는 건 isa_RV32.PSEUDO 테이블이 함
    # parser가 항상 확장하므로 인코딩까지 오면 버그
    type = InsType.PSEUDO
    def _encode(self, rd, rs1, rs2, imm):
        raise RuntimeError(f"가상 명령어 {self.name}가 확장되지 않고 인코딩에 들어옴")


@dataclass
class ParseResult:
    """pass 1(parser) -> pass 2(assembler)로 넘기는 것 전부"""
    symbols: dict[str, SymEntry]
    instructions: list[InsEntry]                # 실제 명령어만 (가상 명령어는 이미 확장됨)
    section_bytes: dict[str, bytearray]         # text/data 바이트 (text는 .align 등 데이터만, 명령어 자리는 0)
    word_fixups: list[tuple[str, int, str, int]]  # .word 라벨: (섹션, 섹션 내 주소, 라벨, 줄번호)
    sizes: dict[str, int]                       # text/data/bss 크기 (= 마지막 locctr)
    errors: list[AsmError] = field(default_factory=list)
