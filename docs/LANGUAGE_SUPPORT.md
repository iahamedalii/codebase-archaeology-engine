# Language support (engine 0.7.0)

Syntax only. Nothing is run, preprocessed or type-checked. "Good" means declarations and imports are read reliably, not that the code is understood.

| Language | Files | Level | Declarations | Imports resolved inside the repository |
|---|---|---|---|---|
| Python | `.py`, `.pyi` | Good | classes, functions, methods, decorators, bases | absolute and relative |
| TypeScript, TSX | `.ts`, `.tsx`, `.mts`, `.cts` | Good | the above plus interfaces, type aliases, enums, namespaces | relative paths |
| JavaScript | `.js`, `.jsx`, `.mjs`, `.cjs` | Good with gaps | classes, functions, methods, function-valued variables and assignments | relative `import`, `require`, `import()` |
| Java | `.java` | Good | classes, interfaces, enums, records, annotations, methods, constructors, annotations used | by package and class name |
| C++ | `.cpp`, `.cc`, `.cxx`, `.hpp`, `.hh`, `.h`, `.hxx` | **Partial** | namespaces, classes, structs, unions, enums, aliases, function definitions, member declarations, bases | includes by relative path or unique ending |

## Not covered
- **All:** calls, references, variables and constants; anything decided while a program runs.
- **Python:** `importlib`, `__import__`, changes to `sys.path`.
- **JavaScript and TypeScript:** `tsconfig` path aliases (`@/`, `~/`, `#` are `unresolved`), workspace package names (`external`), computed `require` or `import()`, methods of object literals.
- **Java:** a class used from the same package without an import is not seen as a dependency.
- **C++:** macros are not expanded; `.h` files are read as C++ even when they are C; `.c` files are not parsed; free function prototypes are left out; include directories from build files are not known. Template specialisations keep their arguments in the name.

## Measured on public repositories (2026-12-24, before the function-pointer fix)

| Repository | Parsed fully / partly / failed | Declarations | Imports: unresolved |
|---|---|---|---|
| pallets/click | 91 / 0 / 0 | 2,107 | 0 of 683 |
| spring-projects/spring-petclinic | 50 / 0 / 0 | 245 | 0 of 468 |
| expressjs/express | 142 / 0 / 0 | 234 | 0 of 405 |
| colinhacks/zod | 524 / 4 / 0 | 4,289 | 38 of 1,492 (`@/` aliases) |
| numpy/numpy | 849 / 223 / 0 | 33,907 | 183 of 10,925 (compiled modules, generated headers) |
| fmtlib/fmt | 41 / 39 / 0 | 7,065 | 0 of 797 |

`partly` means some lines fell inside constructs the grammar could not read; for C and C++ headers full of macros this is common. In an earlier parser measurement, such regions covered 44% of the lines of `fmt`'s headers. Declarations inside them can be missing or oddly named.
