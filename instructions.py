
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
    # imm 자리에 아직 주소를 모르는 라벨이 오면 여기 기록 -> pass 2에서 imm 계산
    symbol: Optional[str] = None
    # pass 2가 symbol로 imm을 어떻게 만들지:
    #   "pcrel"    : 분기/jal  -> 라벨주소 - 이 명령어 주소
    #   "pcrel_hi" : auipc     -> (라벨주소 - 이 명령어 주소)의 상위 20비트
    #   "pcrel_lo" : auipc 바로 다음 addi/jalr -> (라벨주소 - 앞 auipc 주소)의 하위 12비트
    #   "hi" / "lo": lui/addi  -> 심볼 값의 상위 20 / 하위 12비트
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

'''
TODO:
.global이 만든 빈 엔트리와 실제로 정의된 라벨을 구분할 수 없어요. 그래서 "정의 안 된 global" 검사와 중복 라벨 검사를 할 수 없어요. defined: bool 필드를 하나 두면 둘 다 해결돼요.
'''

class Oper(ABC):
    def __init__(self, name: str, operands: list[OperandType]):
        self.name = name
        self.operands = operands

    @abstractmethod
    def build_machine_code(self, ):
        pass


class OperR(Oper):
    type = InsType.R
    def build_machine_code(self, ):
        pass

class OperI(Oper):
    type = InsType.I
    def build_machine_code(self, ):
        pass

class OperS(Oper):
    type = InsType.S
    def build_machine_code(self, ):
        pass

class OperB(Oper):
     type = InsType.B
     def build_machine_code(self, ):
        pass

class OperU(Oper):
     type = InsType.U
     def build_machine_code(self, ):
            pass

class OperJ(Oper):
     type = InsType.J
     def build_machine_code(self, ):
            pass

class OperPseudo(Oper):
    # 가상 명령어: 피연산자 모양만 선언. 실제 명령어로 바꾸는 건 isa_RV32.PSEUDO 테이블
    type = InsType.PSEUDO
    def build_machine_code(self, ):
        pass


# 0x008 ~ 00f 0  