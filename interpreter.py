#!/usr/bin/env python3
"""Интерпретатор УВМ.

Использование: python interpreter.py program.bin dump.csv --range START:END
Дамп содержит ячейки памяти данных START..END-1 (конец не включается), формат CSV.
"""
import argparse
import csv
import sys

import spec
from spec import UvmError


class VMError(UvmError):
    pass


def bitreverse(value):
    return int(format(value, f"0{spec.WORD_BITS}b")[::-1], 2)


class VM:
    def __init__(self, code):
        if len(code) % spec.COMMAND_SIZE:
            raise VMError(f"размер программы ({len(code)} байт) не кратен "
                          f"размеру команды ({spec.COMMAND_SIZE})")
        self.code = bytes(code)   # память команд
        self.mem = {}             # память данных (разделена с памятью команд)
        self.executed = 0

    def read(self, addr):
        self._check(addr)
        return self.mem.get(addr, 0)

    def write(self, addr, value):
        self._check(addr)
        self.mem[addr] = value

    @staticmethod
    def _check(addr):
        if not 0 <= addr < spec.MEMORY_SIZE:
            raise VMError(f"адрес {addr} вне памяти данных (0..{spec.MEMORY_SIZE - 1})")

    def execute(self, ir):
        a = ir["A"]
        if a == spec.OP_LOAD:
            self.write(ir["B"], ir["C"])
        elif a == spec.OP_READ:
            self.write(ir["C"], self.read(self.read(ir["B"])))
        elif a == spec.OP_WRITE:
            self.write(self.read(ir["D"]) + ir["C"], self.read(ir["B"]))
        elif a == spec.OP_BITREVERSE:
            self.write(self.read(ir["D"]) + ir["C"], bitreverse(self.read(ir["B"])))

    def run(self):
        for off in range(0, len(self.code), spec.COMMAND_SIZE):
            try:
                ir = spec.decode(self.code[off:off + spec.COMMAND_SIZE])
                self.execute(ir)
            except VMError as e:
                raise VMError(f"команда #{off // spec.COMMAND_SIZE + 1}: {e}")
            except UvmError as e:
                raise VMError(f"смещение {off}: {e}")
            self.executed += 1


def parse_range(text):
    try:
        start_s, end_s = text.split(":")
        start, end = int(start_s, 0), int(end_s, 0)
    except ValueError:
        raise VMError(f"диапазон '{text}': ожидался формат START:END, например 100:110")
    if not (0 <= start < end <= spec.MEMORY_SIZE):
        raise VMError(f"диапазон {start}:{end} некорректен (0 <= START < END <= {spec.MEMORY_SIZE})")
    return start, end


def write_dump(vm, path, start, end):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["address", "value"])
        for addr in range(start, end):
            w.writerow([addr, vm.mem.get(addr, 0)])


def main(argv=None):
    ap = argparse.ArgumentParser(description="Интерпретатор УВМ")
    ap.add_argument("binary", help="путь к двоичному файлу с программой")
    ap.add_argument("dump", help="путь к CSV-файлу для дампа памяти")
    ap.add_argument("--range", required=True, dest="rng",
                    help="диапазон адресов дампа START:END (END не включается)")
    args = ap.parse_args(argv)
    try:
        start, end = parse_range(args.rng)
        with open(args.binary, "rb") as f:
            code = f.read()
        vm = VM(code)
        vm.run()
        write_dump(vm, args.dump, start, end)
    except (UvmError, OSError) as e:
        print(f"Ошибка: {e}", file=sys.stderr)
        return 1
    print(f"Выполнено команд: {vm.executed}; дамп {start}:{end} записан в {args.dump}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
