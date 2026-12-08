#!/usr/bin/env python3
"""Ассемблер УВМ: CSV-текст -> промежуточное представление -> двоичный файл.

Использование: python assembler.py program.csv out.bin [--test]
"""
import argparse
import csv
import io
import sys

import spec
from spec import UvmError


class AsmError(UvmError):
    pass


def parse_number(text, line):
    try:
        n = int(text.strip(), 0)  # десятичные и 0x...
    except ValueError:
        raise AsmError(f"строка {line}: '{text}' не является числом")
    if n < 0:
        raise AsmError(f"строка {line}: число не может быть отрицательным ({n})")
    return n


def parse_source(text):
    """CSV -> список команд в промежуточном представлении (dict полей)."""
    program = []
    reader = csv.reader(io.StringIO(text))
    for row in reader:
        line = reader.line_num
        cells = [c.strip() for c in row]
        while cells and not cells[-1]:
            cells.pop()
        if not cells or cells[0].startswith("#"):
            continue
        mnemonic, operands = cells[0].lower(), cells[1:]
        if mnemonic not in spec.COMMANDS:
            raise AsmError(f"строка {line}: неизвестная команда '{cells[0]}' "
                           f"(доступны: {', '.join(spec.COMMANDS)})")
        opcode, fields = spec.COMMANDS[mnemonic]
        if len(operands) != len(fields):
            names = ",".join(f[0] for f in fields)
            raise AsmError(f"строка {line}: команда '{mnemonic}' принимает "
                           f"{len(fields)} операнда(ов) ({names}), получено {len(operands)}")
        ir = {"A": opcode}
        for (name, lo, hi), raw in zip(fields, operands):
            value = parse_number(raw, line)
            if value > spec.field_max(lo, hi):
                raise AsmError(f"строка {line}: поле {name}={value} не помещается "
                               f"в {hi - lo + 1} бит (максимум {spec.field_max(lo, hi)})")
            ir[name] = value
        program.append(ir)
    return program


def assemble(text):
    program = parse_source(text)
    return program, b"".join(spec.encode(ir) for ir in program)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Ассемблер УВМ")
    ap.add_argument("source", help="путь к исходному CSV-файлу с программой")
    ap.add_argument("output", help="путь к двоичному файлу-результату")
    ap.add_argument("--test", action="store_true",
                    help="режим тестирования: вывести поля и байты команд")
    args = ap.parse_args(argv)
    try:
        with open(args.source, encoding="utf-8-sig") as f:
            text = f.read()
        program, data = assemble(text)
        with open(args.output, "wb") as f:
            f.write(data)
    except (UvmError, OSError, UnicodeDecodeError) as e:
        print(f"Ошибка: {e}", file=sys.stderr)
        return 1
    if args.test:
        for ir in program:
            print(spec.format_ir(ir))
            print(spec.format_bytes(spec.encode(ir)))
    print(f"Размер двоичного файла: {len(data)} байт")
    return 0


if __name__ == "__main__":
    sys.exit(main())
