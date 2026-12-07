'''
Pass 2: parser(pass 1)가 만든 ParseResult를 받아 실제 바이너리 이미지를 만든다

1. 레이아웃: 섹션 시작 주소 확정 (text = 0x10000, data/bss는 앞 섹션 끝을 16바이트로 올림)
2. 라벨 계산: symbol이 남은 명령어의 imm을 reloc 종류대로 계산 + 범위 검사
3. 인코딩:   OPTAB[name].build_machine_code(entry) -> 32비트, 리틀엔디언으로 text에 기록
4. .word 라벨(word_fixups) 채우기
5. 이미지:   text | 0 패딩 | data   (bss는 파일에 없음)
'''

from dataclasses import dataclass, field

from common import AsmError
from instructions import InsEntry, SymEntry, ParseResult
from isa_RV32 import OPTAB
from parser import TEXT_START


def align16(x: int) -> int:
    return (x + 15) & ~15


@dataclass
class Image:
    """pass 2 결과"""
    base: dict[str, int]                 # 섹션 시작 주소 {"text": 0x10000, "data": ..., "bss": ...}
    text: bytearray
    data: bytearray
    binary: bytes                        # prog.bin 내용
    words: dict[int, int] = field(default_factory=dict)   # 명령어 주소 -> 기계어 (리스팅용)
    errors: list[AsmError] = field(default_factory=list)


def _layout(res: ParseResult) -> dict[str, int]:
    """섹션 시작 주소를 정하고, 미리 정의 심볼 _data_start/_bss_start/_bss_end 등록"""
    base = {"text": TEXT_START}
    base["data"] = align16(base["text"] + res.sizes["text"])
    base["bss"] = align16(base["data"] + res.sizes["data"])
    layout_syms = {"_data_start": base["data"], "_bss_start": base["bss"],
                   "_bss_end": base["bss"] + res.sizes["bss"]}
    for name, value in layout_syms.items():
        res.symbols[name] = SymEntry(defined=True, faddress=value, is_directive=True)
    return base


def symbol_value(res: ParseResult, base: dict[str, int], name: str, line) -> int:
    """심볼의 실제 값: .equ면 그 값, 라벨이면 섹션 시작 + 섹션 내 주소"""
    sym = res.symbols.get(name)
    if sym is None or not sym.defined:
        raise AsmError(line, f"정의되지 않은 심볼: {name}")
    if sym.is_directive:
        return sym.faddress
    return base[sym.section] + sym.faddress


def _hi_lo(v: int) -> tuple[int, int]:
    """v = (hi << 12) + lo,  lo는 -2048~2047. lo가 음수가 되면 hi에 1을 더해 보정"""
    hi = (v + 0x800) >> 12
    lo = v - (hi << 12)
    return hi & 0xFFFFF, lo


def _resolve(e: InsEntry, pc: int, res: ParseResult, base: dict[str, int]):
    """e.symbol이 있으면 e.reloc 종류대로 e.imm을 계산해서 채움"""
    if e.symbol is None:
        return
    target = symbol_value(res, base, e.symbol, e.line)
    if e.reloc == "pcrel":                  # 분기 / jal: 목적지 - 이 명령어
        e.imm = target - pc
    elif e.reloc == "pcrel_hi":             # auipc
        e.imm, _ = _hi_lo(target - pc)
    elif e.reloc == "pcrel_lo":             # auipc 바로 다음 명령: 기준 PC는 앞의 auipc
        _, e.imm = _hi_lo(target - (pc - 4))
    elif e.reloc == "hi":                   # li 심볼: lui
        e.imm, _ = _hi_lo(target & 0xFFFFFFFF)
    elif e.reloc == "lo":                   # li 심볼: addi
        _, e.imm = _hi_lo(target & 0xFFFFFFFF)
    else:                                   # "abs": addi t0, t0, SOME_EQU 처럼 값 그대로
        e.imm = target


def assemble(res: ParseResult) -> Image:
    errors: list[AsmError] = []
    base = _layout(res)

    text = bytearray(res.section_bytes["text"])
    text.extend(b'\0' * (res.sizes["text"] - len(text)))
    data = bytearray(res.section_bytes["data"])
    data.extend(b'\0' * (res.sizes["data"] - len(data)))
    sections = {"text": text, "data": data}

    # 명령어: 라벨 계산 -> 범위 검사 -> 인코딩
    words = {}
    for e in res.instructions:
        pc = base["text"] + e.faddress
        try:
            _resolve(e, pc, res, base)
            op = OPTAB[e.name]
            if e.imm is not None:
                op.check_imm(e.imm, e.line)
            word = op.build_machine_code(e) & 0xFFFFFFFF
        except AsmError as err:
            errors.append(err)
            continue
        text[e.faddress:e.faddress + 4] = word.to_bytes(4, "little")
        words[pc] = word

    # .word 라벨
    for sec, off, name, line in res.word_fixups:
        try:
            v = symbol_value(res, base, name, line) & 0xFFFFFFFF
        except AsmError as err:
            errors.append(err)
            continue
        sections[sec][off:off + 4] = v.to_bytes(4, "little")

    # prog.bin = text | 0 패딩 | data  (파일 오프셋 = 주소 - 0x10000)
    # data가 없으면 패딩도 붙이지 않음 (파일 끝 = data 끝)
    binary = bytes(text)
    if data:
        binary += b'\0' * (base["data"] - base["text"] - len(text)) + bytes(data)

    return Image(base=base, text=text, data=data, binary=binary, words=words, errors=errors)
