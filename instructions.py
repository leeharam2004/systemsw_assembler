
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
    symbol: Optional[str] = None
    rd: Optional[int] = None   # 5bit
    rs1: Optional[int] = None  # 5bit
    rs2: Optional[int] = None  # 5bit
    imm: Optional[int] = None  # 12/20bit

@dataclass
class SymEntry:
    symbol: str
    address: int
    ins: InsEntry
    is_directive: bool = False



class Oper(ABC):
    def __init__(self, name: str, operands: list[OperandType]):
        self.name = name
        self.type = type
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
    type = InsType.PSEUDO
    def build_machine_code(self, ):
        pass


# 0x008 ~ 00f 0  