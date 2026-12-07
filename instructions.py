
from typing import Optional
from dataclasses import dataclass, field
from abc import ABC, abstractmethod
from enum import Enum, auto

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
    # imm 허용 범위 (min, max). 서브클래스마다 기본값, 필요하면 생성자에서 덮어씀
    imm_range: Optional[tuple[int, int]] = None

    def __init__(self, name: str, operands: list[OperandType], imm_range: Optional[tuple[int, int]] = None):
        self.name = name
        self.operands = operands
        if imm_range is not None:
            self.imm_range = imm_range

    @abstractmethod
    def build_machine_code(self, ):
        pass


class OperR(Oper):
    type = InsType.R
    def build_machine_code(self, ):
        pass

class OperI(Oper):
    type = InsType.I
    imm_range = (-2048, 2047)
    def build_machine_code(self, ):
        pass

class OperS(Oper):
    type = InsType.S
    imm_range = (-2048, 2047)
    def build_machine_code(self, ):
        pass

class OperB(Oper):
    type = InsType.B
    imm_range = (-4096, 4094)
    def build_machine_code(self, ):
        pass

class OperU(Oper):
    type = InsType.U
    imm_range = (-(1 << 19), (1 << 20) - 1)
    def build_machine_code(self, ):
        pass

class OperJ(Oper):
    type = InsType.J
    imm_range = (-(1 << 20), (1 << 20) - 2)
    def build_machine_code(self, ):
        pass

class OperPseudo(Oper):
    # 가상 명령어: 피연산자 모양만 선언하고, 실제 명령어로 바꾸는 건 isa_RV32.PSEUDO 테이블이 함
    type = InsType.PSEUDO
    def build_machine_code(self, ):
        pass


# 0x008 ~ 00f 0  