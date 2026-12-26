# Language support (engine 0.7.5)

Syntax only. Nothing is run, preprocessed or type-checked. "Good" means declarations and imports are read reliably, not that the code is understood.

| Language | Files | Level | Declarations | Imports resolved inside the repository |
|---|---|---|---|---|
| Python | `.py`, `.pyi` | Good | classes, functions, methods, decorators, bases | absolute and relative |
| TypeScript, TSX | `.ts`, `.tsx`, `.mts`, `.cts` | Good | the above plus interfaces, type aliases, enums, namespaces | relative paths |
| JavaScript | `.js`, `.jsx`, `.mjs`, `.cjs` | Good with gaps | classes, functions, methods, function-valued variables and assignments | relative `import`, `require`, `import()` |
| Java | `.java` | Good | classes, interfaces, enums, records, annotations, methods, constructors, annotations used | by package and class name |
| C++ | `.cpp`, `.cc`, `.cxx`, `.hpp`, `.hh`, `.hxx`, and `.h` with C++ constructs | **Partial** | namespaces, classes, structs, unions, enums, aliases, function definitions, member declarations, bases | includes by relative path or unique ending |
| C | `.c`, other `.h` | **Partial** | functions, structs, unions, enums, typedefs, function-like macros, prototypes in headers | as C++ |
| Shell | `.sh` | Good with gaps | functions | `source` and `.` with a literal path |

## Shown as text, not parsed
`.json`, `.toml`, `.yaml`, `.yml`, `.md`, `.rst`, `.txt`, `Makefile`, `GNUmakefile`, `Dockerfile`, `Dockerfile.*`, `*.dockerfile`: one redacted excerpt of at most 8 KB. Images, binaries and other files are listed by name only.

## Not covered
- **All:** calls, references, variables and constants; anything decided while a program runs.
- **Python:** `importlib`, `__import__`, changes to `sys.path`.
- **JavaScript and TypeScript:** `tsconfig` path aliases (`@/`, `~/`, `#` are `unresolved`), workspace package names (`external`), computed `require` or `import()`, methods of object literals.
- **Java:** a class used from the same package without an import is not seen as a dependency.
- **C and C++:** macros are not expanded; free function prototypes in C++ are left out; include directories from build files are not known. Template specialisations keep their arguments in the name.

## Measured on public repositories (2026-12-24, engine 0.7.0)

| Repository | Parsed fully / partly / failed | Declarations | Imports: unresolved |
|---|---|---|---|
| pallets/click | 91 / 0 / 0 | 2,107 | 0 of 683 |
| spring-projects/spring-petclinic | 50 / 0 / 0 | 245 | 0 of 468 |
| expressjs/express | 142 / 0 / 0 | 234 | 0 of 405 |
| colinhacks/zod | 524 / 4 / 0 | 4,289 | 38 of 1,492 (`@/` aliases) |
| numpy/numpy | 849 / 223 / 0 | 33,907 | 183 of 10,925 (compiled modules, generated headers) |
| fmtlib/fmt | 41 / 39 / 0 | 7,065 | 0 of 797 |

`partly` means some lines fell inside constructs the grammar could not read; for C and C++ headers full of macros this is common. In an earlier parser measurement, such regions covered 44% of the lines of `fmt`'s headers. Declarations inside them can be missing or oddly named.

### C and Shell (2026-12-25, engine 0.7.5; all languages in each repository)

| Repository | Parsed fully / partly / failed | Declarations | Imports: unresolved |
|---|---|---|---|
| redis/redis | 587 / 404 / 0 | 21,161 | 217 of 3,856 (generated headers among them) |
| curl/curl | 918 / 306 / 0 | about 11,000 | 10 of 4,998 |
| acmesh-official/acme.sh | 300 / 9 / 0 | 1,822 | 17 of 17 (paths built from variables) |
| nvm-sh/nvm | 8 / 1 / 0 | 212 | 0 of 1 |

