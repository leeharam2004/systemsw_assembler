class AsmError(Exception):
    def __init__(self, line_no = None, msg = "Error"):
        super().__init__(f"line {line_no}: {msg}")

'''
        match Op.type:
            case InsType.R:
            case InsType.I:
            case InsType.S:
            case InsType.B:
            case InsType.U:
            case InsType.J:
'''