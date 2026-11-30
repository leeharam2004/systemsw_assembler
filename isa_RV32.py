from instructions import OperR, OperI, OperS, OperB, OperU, OperJ, OperPseudo

_OPTAB_LIST = [
    OperR("add"),
]
OPTAB = {op.name: op for op in _OPTAB_LIST}

assert len(OPTAB) == len(_OPTAB_LIST), "명령어 이름이 중복되었습니다."