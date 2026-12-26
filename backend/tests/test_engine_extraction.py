"""Each language, one fixture, the exact symbols and imports expected from it (ADR-0018)."""

import pytest

from app.analysis import engine, ir
from app.persistence import models

PYTHON = b"""\
import os, a.b as c
from . import x, y
from ..pkg.mod import Z

@dec
class A(Base, meta=1):
    @property
    def f(self) -> int:
        def g(): pass
        return 1

async def h(a, b=2): ...
"""
JAVASCRIPT = b"""\
import d, {a as b} from "./m";
export * from "../n";
const fs = require("fs");
const computed = require("./x/" + name);
async function load() { await import("./lazy"); }
class C extends B { constructor() {} m() {} handler = () => 1 }
const g = (a) => a;
app.use = function use(fn) {};
const options = { z() {} };
"""
TYPESCRIPT = b"""\
import type { T } from "@/t";
import legacy = require("y");
export interface I extends J<K> { m(a: string): void }
export type U = string | number;
enum E { A }
namespace N { export function q() {} }
abstract class D extends B implements I { abstract m(a: string): void; }
"""
JAVA = b"""\
package a.b;
import java.util.*;
import static a.c.D.e;

@Service
public class F extends G<String> implements H, I {
  public F() {}
  @Override
  public void run() {}
  record R(int a) {}
}
interface J extends K {}
"""
CPP = b"""\
#include <vector>
#include "a/b.h"
namespace n::m {
template <class T> class C : public B<T>, private D {
 public:
  C();
  ~C();
  int* get() const;
  T& ref() { return x; }
  struct Inner { int y; };
};
int* C<int>::get() const { return 0; }
using V = std::vector<int>;
typedef int Count;
enum class E { a };
int declared_only(int);
static int f(int a) { return a; }
}
"""


def _symbols(result: ir.ParsedFile) -> list[tuple[str, str]]:
    return [(s.kind, s.qualified_name) for s in result.symbols]


def _imports(result: ir.ParsedFile) -> list[tuple[str, str, tuple[str, ...]]]:
    return [(i.kind, i.specifier, i.names) for i in result.imports]


def test_python() -> None:
    result = engine.parse("python", PYTHON)

    assert (result.status, result.error_lines) == ("parsed", 0)
    assert _symbols(result) == [
        ("class", "A"),
        ("method", "A.f"),
        ("function", "A.f.g"),
        ("function", "h"),
    ]
    cls, method, inner, function = result.symbols
    assert (cls.bases, cls.annotations, cls.start_line, cls.end_line) == (
        ("Base",),
        ("dec",),
        5,
        10,
    )
    assert (method.signature, method.parent) == ("def f(self) -> int", 0)
    assert (inner.parent, function.signature) == (1, "async def h(a, b=2)")
    assert _imports(result) == [
        ("import", "os", ()),
        ("import", "a.b", ()),
        ("from", ".", ("x",)),
        ("from", ".", ("y",)),
        ("from", "..pkg.mod", ("Z",)),
    ]
    assert [i.level for i in result.imports] == [0, 0, 1, 1, 2]


def test_javascript() -> None:
    result = engine.parse("javascript", JAVASCRIPT)

    assert result.status == "parsed"
    assert _symbols(result) == [
        ("function", "load"),
        ("class", "C"),
        ("constructor", "C.constructor"),
        ("method", "C.m"),
        ("method", "C.handler"),
        ("function", "g"),
        ("function", "app.use"),
    ]  # the object literal's z() is not a declaration
    assert result.symbols[1].bases == ("B",)
    assert _imports(result) == [
        ("import", "./m", ("default", "a")),
        ("reexport", "../n", ("*",)),
        ("require", "fs", ()),  # a computed require is not followed
        ("dynamic", "./lazy", ()),
    ]


def test_typescript() -> None:
    result = engine.parse("typescript", TYPESCRIPT)

    assert result.status == "parsed"
    assert _symbols(result) == [
        ("interface", "I"),
        ("method", "I.m"),
        ("type_alias", "U"),
        ("enum", "E"),
        ("namespace", "N"),
        ("function", "N.q"),
        ("class", "D"),
        ("method", "D.m"),
    ]
    assert result.symbols[0].bases == ("J<K>",)
    assert result.symbols[6].bases == ("B", "I")
    assert _imports(result) == [("import", "@/t", ("T",)), ("require", "y", ())]


def test_tsx_needs_its_own_grammar() -> None:
    source = b"export const View = () => <div className='x'>{1}</div>;\n"

    assert engine.parse("tsx", source).status == "parsed"
    assert _symbols(engine.parse("tsx", source)) == [("function", "View")]


def test_java() -> None:
    result = engine.parse("java", JAVA)

    assert (result.status, result.package) == ("parsed", "a.b")
    assert _symbols(result) == [
        ("class", "a.b.F"),
        ("constructor", "a.b.F.F"),
        ("method", "a.b.F.run"),
        ("record", "a.b.F.R"),
        ("interface", "a.b.J"),
    ]
    assert result.symbols[0].bases == ("G<String>", "H", "I")
    assert result.symbols[0].annotations == ("Service",)
    assert _imports(result) == [("import", "java.util", ("*",)), ("static", "a.c.D.e", ())]


def test_cpp() -> None:
    result = engine.parse("cpp", CPP)

    assert result.status == "parsed"
    assert _symbols(result) == [
        ("namespace", "n::m"),
        ("class", "n::m::C"),
        ("constructor", "n::m::C::C"),
        ("method", "n::m::C::~C"),
        ("method", "n::m::C::get"),
        ("method", "n::m::C::ref"),
        ("struct", "n::m::C::Inner"),
        ("method", "n::m::C<int>::get"),
        ("type_alias", "n::m::V"),
        ("type_alias", "n::m::Count"),
        ("enum", "n::m::E"),
        ("function", "n::m::f"),
    ]  # the free prototype declared_only is left out on purpose
    assert result.symbols[1].bases == ("B<T>", "D")
    assert _imports(result) == [("include_system", "vector", ()), ("include_quote", "a/b.h", ())]


@pytest.mark.parametrize(
    ("language", "source"),
    [
        ("python", b"def ok():\n    pass\n\ndef broken(:\n    pass\n"),
        ("javascript", b"function ok() {}\nfunction broken( {\n"),
        ("typescript", b"const ok = 1;\ninterface {{{\n"),
        ("java", b"class Ok {}\nclass Broken { void (( }\n"),
        ("cpp", b"int ok() { return 1; }\nclass { = ;;; )\n"),
    ],
)
def test_a_syntax_error_is_localised_and_the_rest_is_still_read(
    language: str, source: bytes
) -> None:
    result = engine.parse(language, source)

    assert result.status == "partial"
    assert 1 <= result.error_lines < source.count(b"\n") + 1


def test_a_function_pointer_is_a_variable_not_a_method() -> None:
    result = engine.parse(
        "cpp",
        b"struct Bits {\n  void (*deleter)(Bits *self);\n  int (*next)(void *);\n"
        b"  void reset();\n};\n"
        b"void (*pick(int which))(int) { return 0; }\n",
    )

    assert _symbols(result) == [("struct", "Bits"), ("method", "Bits::reset"), ("function", "pick")]


def test_a_macro_the_grammar_cannot_read_marks_the_file_partial() -> None:
    # The preprocessor is not run: this is the honest limit of C++ support.
    result = engine.parse("cpp", b"BEGIN_NS(a)\nstruct S { int x; } MACRO_END(S);\nEND_NS\n")

    assert result.status == "partial"


def test_bad_bytes_and_nul_characters_do_not_reach_the_result() -> None:
    result = engine.parse("python", b"def f\xff\x00():\n    pass\n")

    for symbol in result.symbols:
        assert "\x00" not in symbol.name + symbol.signature


def test_deeply_nested_input_is_walked_without_recursion() -> None:
    depth = 3_000
    result = engine.parse("javascript", b"function f(){" * depth + b"}" * depth)

    assert len(result.symbols) == depth


def test_one_file_cannot_produce_unbounded_symbols() -> None:
    source = b"".join(b"def f%d(): pass\n" % n for n in range(ir.MAX_SYMBOLS_PER_FILE + 5))

    result = engine.parse("python", source)

    assert (len(result.symbols), result.truncated) == (ir.MAX_SYMBOLS_PER_FILE, True)


def test_a_result_survives_the_wire_and_a_forged_one_is_refused() -> None:
    result = engine.parse("java", JAVA)
    wire = ir.to_wire(result)

    assert ir.from_wire(wire) == result
    wire["symbols"][0]["parent"] = 7  # a parent must come first
    with pytest.raises(ValueError, match="impossible symbol"):
        ir.from_wire(wire)


def test_the_stored_vocabulary_matches_the_engine() -> None:
    assert models.SYMBOL_KINDS == ir.SYMBOL_KINDS
    assert models.IMPORT_KINDS == ir.IMPORT_KINDS
    assert models.PARSE_STATUSES == ir.PARSE_STATUSES


C_SOURCE = b"""#include <stdio.h>
#include "list.h"
#define MAX(a, b) ((a) > (b) ? (a) : (b))
#define LIMIT 10
typedef struct node { int value; void (*release)(void *); } node_t;
typedef int (*compare_fn)(const void *, const void *);
typedef char *text_t;
enum colour { RED };
int declared_only(int);
static int *make(int n) { return 0; }
"""

C_HEADER = b"""#ifndef LIST_H
#define LIST_H
int push(int value);
void (*on_signal(int which, void (*handler)(int)))(int);
extern int count;
void (*callback)(int);
#define SQUARE(x) ((x) * (x))
struct list { int length; BIT(sorted); };
#endif
"""

SHELL = b"""#!/bin/sh
. ./env.sh
source "$HERE/more.sh"
build() {
    helper() { :; }
}
function clean {
    rm -rf out
}
"""


def test_c_source() -> None:
    result = engine.parse("c", C_SOURCE)

    assert result.status == ir.PARSE_PARSED
    assert sorted(_symbols(result)) == sorted(
        [
            ("macro", "MAX"),
            ("type_alias", "node_t"),
            ("struct", "node"),
            ("type_alias", "compare_fn"),
            ("type_alias", "text_t"),
            ("enum", "colour"),
            ("function", "make"),  # the prototype above it is not a second declaration
        ]
    )
    assert _imports(result) == [("include_system", "stdio.h", ()), ("include_quote", "list.h", ())]
    macro = next(s for s in result.symbols if s.kind == "macro")
    assert (macro.start_line, macro.end_line, macro.signature) == (3, 3, "#define MAX(a, b)")


def test_a_c_header_lists_its_prototypes() -> None:
    result = engine.parse("c_header", C_HEADER)

    assert sorted(_symbols(result)) == sorted(
        [
            ("function", "push"),
            ("function", "on_signal"),  # returns a function pointer
            ("macro", "SQUARE"),
            ("struct", "list"),
        ]
    )


def test_shell() -> None:
    result = engine.parse("bash", SHELL)

    assert _symbols(result) == [
        ("function", "build"),
        ("function", "build.helper"),
        ("function", "clean"),
    ]
    assert _imports(result) == [
        ("source", "./env.sh", ()),
        ("source", "$HERE/more.sh", ()),
    ]
