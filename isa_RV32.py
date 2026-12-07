from instructions import OperandType as OT
rd, rs1, rs2, imm = OT.rd, OT.rs1, OT.rs2, OT.imm
'''
rd = auto()
rs1 = auto()
rs2 = auto()
imm = auto()
'''
from instructions import OperR, OperI, OperS, OperB, OperU, OperJ, OperPseudo

_OPTAB_LIST = [
    OperR("add", [rd, rs1, rs2]),
    OperPseudo("li", [rd, imm], split_thresh = 0xfffff000),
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