"""Спецификация УВМ (вариант 29): поля команд, кодирование и декодирование."""

COMMAND_SIZE = 10          # байт на команду (80 бит)
ADDRESS_BITS = 23
MEMORY_SIZE = 1 << ADDRESS_BITS
WORD_BITS = 32             # разрядность ячейки памяти (для bitreverse)

OP_LOAD, OP_READ, OP_WRITE, OP_BITREVERSE = 10, 4, 13, 2

A_FIELD = ("A", 0, 3)      # (имя, младший бит, старший бит), границы включительно

# мнемоника -> (код операции A, поля операндов)
COMMANDS = {
    "load":       (OP_LOAD,       [("B", 4, 26), ("C", 27, 45)]),  # mem[B] = C
    "read":       (OP_READ,       [("B", 4, 26), ("C", 27, 49)]),  # mem[C] = mem[mem[B]]
    "write":      (OP_WRITE,      [("B", 4, 26), ("C", 27, 31), ("D", 32, 54)]),
    "bitreverse": (OP_BITREVERSE, [("B", 4, 26), ("C", 27, 31), ("D", 32, 54)]),
}
# write:      mem[mem[D] + C] = mem[B]
# bitreverse: mem[mem[D] + C] = bitreverse(mem[B])

BY_OPCODE = {code: (name, fields) for name, (code, fields) in COMMANDS.items()}


class UvmError(Exception):
    """Базовая ошибка инструментов УВМ."""


def field_max(lo, hi):
    return (1 << (hi - lo + 1)) - 1


def encode(ir):
    """Промежуточное представление (dict полей) -> 10 байт (little-endian)."""
    _, fields = BY_OPCODE[ir["A"]]
    value = ir["A"]
    for name, lo, _hi in fields:
        value |= ir[name] << lo
    return value.to_bytes(COMMAND_SIZE, "little")


def decode(raw):
    """10 байт -> промежуточное представление."""
    if len(raw) != COMMAND_SIZE:
        raise UvmError(f"команда должна занимать {COMMAND_SIZE} байт, получено {len(raw)}")
    value = int.from_bytes(raw, "little")
    opcode = value & 0xF
    if opcode not in BY_OPCODE:
        raise UvmError(f"неизвестный код операции A={opcode}")
    ir = {"A": opcode}
    for name, lo, hi in BY_OPCODE[opcode][1]:
        ir[name] = (value >> lo) & field_max(lo, hi)
    return ir


def format_ir(ir):
    return ", ".join(f"{k}={v}" for k, v in ir.items())


def format_bytes(raw):
    return ", ".join(f"0x{b:02X}" for b in raw)
