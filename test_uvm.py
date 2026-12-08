import os
import tempfile
import unittest

import assembler
import interpreter
import spec
from interpreter import VM, VMError
from spec import UvmError

HERE = os.path.dirname(os.path.abspath(__file__))

# тесты из спецификации: (ячейка IR, байты)
SPEC_TESTS = [
    ({"A": 10, "B": 574, "C": 819},
     [0xEA, 0x23, 0x00, 0x98, 0x19, 0x00, 0x00, 0x00, 0x00, 0x00]),
    ({"A": 4, "B": 668, "C": 491},
     [0xC4, 0x29, 0x00, 0x58, 0x0F, 0x00, 0x00, 0x00, 0x00, 0x00]),
    ({"A": 13, "B": 829, "C": 22, "D": 462},
     [0xDD, 0x33, 0x00, 0xB0, 0xCE, 0x01, 0x00, 0x00, 0x00, 0x00]),
    ({"A": 2, "B": 480, "C": 29, "D": 682},
     [0x02, 0x1E, 0x00, 0xE8, 0xAA, 0x02, 0x00, 0x00, 0x00, 0x00]),
]


def prog(name):
    with open(os.path.join(HERE, "programs", name), encoding="utf-8") as f:
        return f.read()


def run(name):
    _, code = assembler.assemble(prog(name))
    vm = VM(code)
    vm.run()
    return vm


class SpecTests(unittest.TestCase):
    def test_encode(self):
        for ir, raw in SPEC_TESTS:
            self.assertEqual(list(spec.encode(ir)), raw, ir)

    def test_decode(self):
        for ir, raw in SPEC_TESTS:
            self.assertEqual(spec.decode(bytes(raw)), ir)

    def test_assembler_on_spec_program(self):
        ir_list, code = assembler.assemble(prog("spec_tests.csv"))
        self.assertEqual(ir_list, [t[0] for t in SPEC_TESTS])
        self.assertEqual(list(code), [b for t in SPEC_TESTS for b in t[1]])

    def test_format(self):
        self.assertEqual(spec.format_ir(SPEC_TESTS[2][0]), "A=13, B=829, C=22, D=462")
        self.assertEqual(spec.format_bytes(bytes(SPEC_TESTS[0][1])),
                         "0xEA, 0x23, 0x00, 0x98, 0x19, 0x00, 0x00, 0x00, 0x00, 0x00")


class AsmErrors(unittest.TestCase):
    def bad(self, src, fragment):
        with self.assertRaises(UvmError) as cm:
            assembler.assemble(src)
        self.assertIn(fragment, str(cm.exception))

    def test_unknown_command(self):
        self.bad("jump,1,2", "неизвестная команда")

    def test_operand_count(self):
        self.bad("load,1", "операнд")
        self.bad("write,1,2", "операнд")

    def test_not_a_number(self):
        self.bad("load,x,2", "не является числом")
        self.bad("load,,2", "не является числом")

    def test_negative(self):
        self.bad("load,-1,2", "отрицательным")

    def test_field_overflow(self):
        self.bad(f"load,{1 << 23},1", "не помещается")
        self.bad(f"load,1,{1 << 19}", "не помещается")
        self.bad("write,1,32,1", "не помещается")
        self.bad(f"read,1,{1 << 23}", "не помещается")

    def test_max_values_ok(self):
        assembler.assemble(f"load,{(1 << 23) - 1},{(1 << 19) - 1}\nwrite,0,31,0")

    def test_comments_hex_case(self):
        ir, _ = assembler.assemble("# c\n\nLOAD,0x10,0xFF\n")
        self.assertEqual(ir, [{"A": 10, "B": 16, "C": 255}])


class VMTests(unittest.TestCase):
    def test_bitreverse_function(self):
        self.assertEqual(interpreter.bitreverse(1), 0x80000000)
        self.assertEqual(interpreter.bitreverse(0), 0)
        self.assertEqual(interpreter.bitreverse(0xFFFFFFFF), 0xFFFFFFFF)
        self.assertEqual(interpreter.bitreverse(3), 0xC0000000)

    def test_load(self):
        _, code = assembler.assemble("load,5,77")
        vm = VM(code)
        vm.run()
        self.assertEqual(vm.mem[5], 77)

    def test_read(self):
        _, code = assembler.assemble("load,1,50\nload,50,99\nread,1,2")
        vm = VM(code)
        vm.run()
        self.assertEqual(vm.mem[2], 99)

    def test_write_with_offset(self):
        _, code = assembler.assemble("load,1,42\nload,2,100\nwrite,1,5,2")
        vm = VM(code)
        vm.run()
        self.assertEqual(vm.mem[105], 42)

    def test_copy_array(self):
        vm = run("copy_array.csv")
        self.assertEqual([vm.mem[300 + i] for i in range(5)], [11, 22, 33, 44, 55])
        self.assertEqual([vm.mem[100 + i] for i in range(5)], [11, 22, 33, 44, 55])

    def test_bitreverse_single(self):
        self.assertEqual(run("bitreverse_single.csv").mem[303], 0xF0000000)

    def test_vector_programs(self):
        expect1 = [int(format(v, "032b")[::-1], 2) for v in range(1, 11)]
        vm = run("vector1.csv")
        self.assertEqual([vm.mem[200 + i] for i in range(10)], expect1)
        self.assertEqual(vm.mem[200], 2147483648)   # bitreverse(1)
        self.assertEqual(vm.mem[202], 3221225472)   # bitreverse(3)
        vm = run("vector2.csv")
        self.assertEqual([vm.mem[200 + i] for i in range(10)],
                         [1 << (31 - i) for i in range(10)])
        vm = run("vector3.csv")
        for i, v in enumerate([0x0F0F, 0xFF, 0x1234, 0x5ABCD, 0, 0x7FFFF, 0x55555,
                               0x2AAAA, 0x10000, 0x3]):
            self.assertEqual(vm.mem[200 + i], int(format(v, "032b")[::-1], 2))

    def test_spec_program_runs(self):
        run("spec_tests.csv")

    def test_address_out_of_range(self):
        _, code = assembler.assemble(f"load,1,{(1 << 19) - 1}\nload,2,0\nwrite,2,0,1\nload,3,1")
        vm = VM(code)
        vm.run()  # mem[mem[1]+0] -> адрес 524287, допустим
        _, code = assembler.assemble("write,2,31,1")
        vm = VM(code)
        vm.mem[1] = (1 << 23) - 1
        with self.assertRaises(VMError):
            vm.run()

    def test_truncated_binary(self):
        with self.assertRaises(VMError):
            VM(b"\x00" * 7)

    def test_unknown_opcode(self):
        vm = VM(bytes([0x0F]) + bytes(9))
        with self.assertRaises(UvmError):
            vm.run()


class CliTests(unittest.TestCase):
    def test_end_to_end(self):
        with tempfile.TemporaryDirectory() as d:
            binp, dump = os.path.join(d, "p.bin"), os.path.join(d, "d.csv")
            self.assertEqual(assembler.main([os.path.join(HERE, "programs", "vector1.csv"), binp]), 0)
            self.assertEqual(os.path.getsize(binp), 21 * 10)
            self.assertEqual(interpreter.main([binp, dump, "--range", "200:210"]), 0)
            with open(dump, encoding="utf-8") as f:
                lines = f.read().splitlines()
            self.assertEqual(lines[0], "address,value")
            self.assertEqual(lines[1], "200,2147483648")
            self.assertEqual(len(lines), 11)

    def test_errors_return_1(self):
        self.assertEqual(assembler.main(["/nonexistent.csv", "/tmp/x.bin"]), 1)
        self.assertEqual(interpreter.main(["/nonexistent.bin", "/tmp/x.csv", "--range", "0:1"]), 1)
        self.assertEqual(interpreter.main(["/nonexistent.bin", "/tmp/x.csv", "--range", "5:1"]), 1)

    def test_range_parse(self):
        self.assertEqual(interpreter.parse_range("0x10:20"), (16, 20))
        for bad in ("1", "a:b", "5:5", "-1:3"):
            with self.assertRaises(VMError):
                interpreter.parse_range(bad)


if __name__ == "__main__":
    unittest.main()
