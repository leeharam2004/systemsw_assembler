'''
사용법: python main.py prog.s
  -> prog.bin (text | 0 패딩 | data, 0x00010000에 로드)
  -> prog.lst (주소 · 기계어 · 소스 + 심볼 테이블)
에러가 하나라도 있으면 전부 출력하고 .bin/.lst를 만들지 않는다
'''

import sys
from pathlib import Path

from common import AsmError
from parser import parse, _strip_comment
from assembler import assemble, symbol_value


def _print_errors(errors: list[AsmError]):
    for e in sorted(errors, key=lambda e: e.line_no if e.line_no is not None else 0):
        print(f"error: {e}", file=sys.stderr)
    print(f"{len(errors)}개의 오류 - .bin을 만들지 않았습니다", file=sys.stderr)


def make_listing(src_lines, res, img) -> str:
    """각 줄: 주소  기계어(16진 8자리)  원본 소스. 가상 명령은 확장된 명령을 모두 보여줌"""
    out = []
    shown_lines = set()

    # 주소 -> 그 주소에 붙은 라벨들 (data 줄 표시용)
    labels_at = {}
    for name, sym in res.symbols.items():
        if sym.defined and not sym.is_directive:
            labels_at.setdefault(img.base[sym.section] + sym.faddress, []).append(name)

    # .text: 명령어 (+ .align 등으로 들어간 바이트)
    line_of = {img.base["text"] + e.faddress: e.line for e in res.instructions}
    for off in range(0, len(img.text), 4):
        addr = img.base["text"] + off
        word = int.from_bytes(img.text[off:off + 4].ljust(4, b'\0'), "little")
        ln = line_of.get(addr)
        if ln is not None and ln not in shown_lines:
            shown_lines.add(ln)
            src = _strip_comment(src_lines[ln - 1]).rstrip().expandtabs(8)
        elif ln is None:
            src = "(데이터/정렬)"
        else:
            src = ""
        out.append(f"{addr:08X}   {word:08X}    {src}")

    # text 끝 ~ data 시작 패딩
    if img.data:
        for addr in range(img.base["text"] + len(img.text), img.base["data"], 4):
            out.append(f"{addr:08X}   00000000    (패딩)")

    # .data: 4바이트씩
    for off in range(0, len(img.data), 4):
        addr = img.base["data"] + off
        chunk = img.data[off:off + 4]
        hexs = chunk[::-1].hex().upper().rjust(8)   # 리틀엔디언 -> 워드 값으로 보이게
        names = labels_at.get(addr)
        out.append(f"{addr:08X}   {hexs}    {', '.join(n + ':' for n in names) if names else ''}".rstrip())

    # 심볼 테이블: 이름, 주소, 영역(T/D/B, .equ는 =), G
    out.append("")
    out.append("SYMBOLS")
    kind = {"text": "T", "data": "D", "bss": "B"}
    for name, sym in res.symbols.items():
        if not sym.defined:
            continue
        value = symbol_value(res, img.base, name, None) & 0xFFFFFFFF
        k = "=" if sym.is_directive else kind[sym.section]
        g = " G" if sym.is_global else ""
        out.append(f"{name:<16} {value:08X} {k}{g}")
    return "\n".join(out) + "\n"


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: python main.py <file.s>")
    path = Path(sys.argv[1])
    if not path.is_file():
        sys.exit(f"파일 없음: {path}")

    res = parse(path)                    # pass 1
    img = assemble(res)                  # pass 2 (pass 1 에러가 있어도 돌려서 미정의 라벨 등도 같이 보여줌)
    errors = res.errors + img.errors
    if errors:
        _print_errors(errors)
        sys.exit(1)

    bin_path = path.with_suffix(".bin")
    lst_path = path.with_suffix(".lst")
    bin_path.write_bytes(img.binary)     # 16진 텍스트가 아니라 실제 바이트
    src_lines = path.read_text(encoding="utf-8").splitlines()
    lst_path.write_text(make_listing(src_lines, res, img), encoding="utf-8")

    print(f"{bin_path} ({len(img.binary)} bytes), {lst_path}")
    print(f"text 0x{img.base['text']:08X} ({len(img.text)} B), "
          f"data 0x{img.base['data']:08X} ({len(img.data)} B), "
          f"bss 0x{img.base['bss']:08X} ({res.sizes['bss']} B)")


if __name__ == "__main__":
    main()
