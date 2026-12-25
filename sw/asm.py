"""Two-pass assembler for the EdgeCommit pin sequencer. No dependencies."""
import argparse
from pathlib import Path
import re

# Operands are (field, bit position). Unused bits are always zero.
FORMATS = {
    "HALT": (0,),
    "OUT": (1, ("byte", 0)),
    "OE": (2, ("byte", 0)),
    "TX": (3, ("byte", 0)),
    "COUNT": (4, ("count", 0)),
    "DELAY": (5, ("cycles", 0)),
    "LOOP": (6, ("target", 0)),
    "JMP": (7, ("target", 0)),
    "WAIT": (8, ("pin", 5), ("level", 9)),
    "IN": (9, ("pin", 5), ("order", 9)),
    "SEND": (10, ("byte", 0), ("order", 8), ("kind", 9)),
    "BNE": (11, ("target", 0)),
    "PUSH": (12,),
    "BR": (13, ("pin", 5), ("level", 9), ("target", 0)),
    "STATUS": (14, ("byte", 0)),
    "XOR": (15, ("byte", 0), ("bank", 8)),
}
CHOICES = {"order": ["MSB", "LSB"], "kind": ["OUT", "OD"], "bank": ["OUT", "OE"]}
LIMITS = {
    "byte": (0, 255), "count": (1, 255), "cycles": (1, 4096),
    "level": (0, 1), "target": (0, 31),
}


def operand(kind, token, labels):
    if kind in CHOICES:
        return CHOICES[kind].index(token.upper())
    if kind == "pin":
        match = re.fullmatch(r"(UIO?)([0-7])", token.upper())
        if not match:
            raise ValueError(f"invalid input pin {token}")
        return (8 if match[1] == "UIO" else 0) + int(match[2])
    if kind == "target" and token in labels:
        return labels[token]
    value = int(token, 0)
    lo, hi = LIMITS[kind]
    if not lo <= value <= hi:
        raise ValueError(f"{kind} must be {lo}..{hi}")
    return value - 1 if kind == "cycles" else value


def assemble(source):
    """Return 1..32 16-bit words. All encoded targets must be in the image."""
    labels, lines = {}, []
    for n, line in enumerate(source.splitlines(), 1):
        line = line.partition("#")[0].strip()
        if ":" in line:
            label, _, line = line.partition(":")
            if label in labels or not re.fullmatch(r"[A-Za-z_]\w*", label):
                raise ValueError(f"line {n}: duplicate or invalid label {label}")
            labels[label] = len(lines)
        fields = line.replace(",", " ").split()
        if fields:
            lines.append((n, fields[0].upper(), fields[1:]))
    if not 1 <= len(lines) <= 32:
        raise ValueError("expected 1..32 instructions")
    words = []
    for n, mnemonic, args in lines:
        try:
            opcode, *fields = FORMATS[mnemonic]
            if len(args) != len(fields):
                raise ValueError(f"{mnemonic} expects {len(fields)} operands")
            word = opcode << 12
            for token, (kind, pos) in zip(args, fields):
                value = operand(kind, token, labels)
                if kind == "target" and value >= len(lines):
                    raise ValueError("branch target outside image")
                word |= value << pos
            words.append(word)
        except (KeyError, ValueError) as error:
            raise ValueError(f"line {n} ({mnemonic}): {error}") from error
    if len(words) < 32 and lines[-1][1] not in ("HALT", "JMP"):
        raise ValueError("end with HALT or JMP to avoid executing uninitialized memory")
    return words


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    try:
        for word in assemble(args.source.read_text()):
            print(f"{word:04x}")
    except ValueError as error:
        parser.error(str(error))
