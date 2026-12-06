from dataclasses import dataclass, field

class AsmError(Exception):
    def __init__(self, line_no, msg):
        super._init__(f"line {line_no}: {msg}")

@dataclass
class InsTable:
    name: str
    