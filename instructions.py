
from dataclasses import dataclass, field
from abc import ABC, abstractmethod
from enum import enum, auto
from enum import Enum

class InsType(Enum):
    R = auto()
    I = auto()
    S = auto()
    B = auto()
    U = auto()
    J = auto()
    PSEUDO = auto()


@dataclass
class InsElement:
    name: str
    type: InsType
    operand: list[str] = field(default_factory=list)


class Oper(ABC):
    def __init__(self, name: str, type: InsType):
        self.name = name
        self.type = type

    @abstractmethod
    def build_machine_code(self, ):
        pass


class OperR(Oper):
    def __init__(self, name: str):
        super.__init__(name, type = InsType.R)

class OperI(Oper):
    def __init__(self, name: str):
            super.__init__(name, type = InsType.I)

class OperS(Oper):
    def __init__(self, name: str):
            super.__init__(name, type = InsType.S)

class OperB(Oper):
     def __init__(self, name: str):
             super.__init__(name, type = InsType.B)

class OperU(Oper):
     def __init__(self, name: str):
             super.__init__(name, type = InsType.U)

class OperJ(Oper):
     def __init__(self, name: str):
             super.__init__(name, type = InsType.J)

class OperPseudo(Oper):
    def __init__(self, name: str):
            super.__init__(name, type = InsType.PSEUDO)


# 0x008 ~ 00f 0  