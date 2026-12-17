# Ribuné

[日本語](README.md)

Ribuné is a compiler written in Cerune that targets native x86-64 programs. The goal is to compile its own sources into the next generation of Ribuné. The command and repository use the spelling `ribune`.

[Ouroboros](https://github.com/Cerune-Lang/Cerune/issues/249) aims to record how each generation was built and compare results across routes. Ribuné is intended to supply the native compiler for those experiments.

## Try the first program

In [the harbour example](examples/harbour.ceru), five boats arrive and three leave a harbour that had fifteen. The second line prints a negative balance.

```cerune
print(15 + 5 - 3);
print(9 - 12);
```

```text
Rust Cerune v0.11.0 ── project build native ──▶ Ribuné (stage 1)
                                                    │
input.ceru ──▶ parse expressions ──▶ select x86-64 instructions ──▶ program.s
                                                                     │ Clang assembles and links
                                                                     ▼
                                                              output 17, -3
```

The first build uses the released Rust compiler. The resulting Ribuné executable parses the input and selects the instructions. Compiling Ribuné itself to produce stage 2 is a future milestone.

## Run it

Install [Cerune v0.11.0](https://github.com/Cerune-Lang/Cerune/releases/tag/v0.11.0) and Clang on x86-64 Windows (with MSVC link tools) or Linux (GNU). This example runs on Linux. Start with a fresh output directory each time.

```sh
target=x86_64-unknown-linux-gnu
mkdir -p target/input
cp examples/harbour.ceru target/input/input.ceru
cerune project build native ribune --manifest Cerune.toml --allow-read . --target "$target" --linker "$(command -v clang)" -o target/stage1
target/stage1/program --cerune-runtime-v1 --file-root target/input -- "$target"
# Check for ribune-v1 ok before continuing.
clang --target="$target" target/input/program.s -o target/harbour
target/harbour
```

On Windows use `x86_64-pc-windows-msvc`. The compiler is `target/stage1/program.exe`. An optional pair of file names after the target selects the input and output, defaulting to `input.ceru` and `program.s`.

## Verification

[CI on Windows and Linux](.github/workflows/native.yml) runs Cerune programs and Clang in this order.

| Step | What it checks |
| --- | --- |
| [Parser tests](tests/parser.ceru) | `cerune project test --manifest Cerune.toml --tests Cerune.test.toml --allow-read .` compares instruction counts, spans and errors on four routes. |
| [Registration](tests/configure.ceru) | Lists executables, working directories, timeouts and output limits for each phase. |
| [Instruction comparison](tests/compile.ceru) | Runs **Ribuné itself** on Native, HIR, MIR, SSA and VM. Checks complete assembly for a given target, six invalid inputs and exclusive creation. |
| Clang | Assembles and links the output of the native Ribuné compiler. It provides an independent reference for future Cerune tools. |
| [Execution comparison](tests/execute.ceru) | Runs five executables and compares output, exit status, failure reason and position with both the Rust compiler's default executor and expected results. |

Only a full pass creates `stage1/verified.txt`. CI starts in a fresh directory and fails if that file is missing.

## Trace an expression

| Step | What to look for |
| --- | --- |
| [Parser](src/parser.ceru) | Reads `print`, decimal integers and left-associative `+` and `-`. Keeps UTF-8 byte offsets while skipping whitespace and `//` comments. |
| [Instruction selection](src/x64.ceru) | In the harbour example, `# rb 1 bytes=40..46` in `program.s` identifies `15 + 5`. The following `addq` performs the addition and `jo` checks overflow. |
| [Output](src/runtime.ceru) | Converts signed 64-bit integers to decimal and sends the remaining bytes after a short write via Windows `_write` or Linux `write`. |

The [overflow example](examples/overflow.ceru) prints `7`, writes `ribune-v1 integer-overflow bytes=16..39` to stderr and exits with status 1. Offsets start at zero and exclude the end byte.

## Scope and next steps

- The compiler reads `input.ceru` (UTF-8, up to 16 KiB) and creates a new `program.s` (up to 128 KiB). Literals range from 0 to 9223372036854775807. Each literal and each print count as one of the 256 instructions available.
- For rejected input the compiler returns `ribune-v1 error`, a reason and a byte offset when applicable. Both a successful compilation and a reported input error return status 0. Callers use a fresh directory and check for both `ribune-v1 ok` and a new output file.
- Next, support variable names and types, functions, branches and loops, then try recompiling small functions from Ribuné. The plan is to implement machine code and object generation in [Sashimi](https://github.com/Cerune-Lang/Sashimi) and linking in [Symnexa](https://github.com/Cerune-Lang/Symnexa) using Cerune. Both currently use Rust.
- Ouroboros will manage generations, provenance, launch and time limits, and route selection.

## License

[MIT](LICENSE-MIT) or [Apache-2.0](LICENSE-APACHE).
