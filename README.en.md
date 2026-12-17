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

The first build uses a release or development build of the Rust implementation of Cerune. The resulting Ribuné executable parses the input and selects the instructions. Compiling Ribuné itself to produce stage 2 is a future milestone.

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

## What changes after a copy?

[The ship log](examples/ships.ceru) saves the count just after the arrivals in `snapshot`. Use `examples/ships.ceru` as input in the steps above. It prints the current count, the saved count, the initial count and the change since the snapshot, in order (`17`, `20`, `15`, `-3`).

```cerune
let initial: i64 = 15;
let mut ships: = initial;
arrivals: infer = 5;
ships = ships + arrivals;
snapshot: = ships;
ships = ships - 3;
```

A colon declares a name. The leading `let` is optional. You can write `i64`, use `infer` or omit the type name. Only a name declared with `mut` accepts reassignment. Ribuné computes the entire right side before writing the result.

```text
                       Initial  Arrival   Saved   Departure
rsp+32   initial            15       15      15          15
rsp+40   ships              15       20      20          17
rsp+48   arrivals            5        5       5           5
rsp+56   snapshot            –        –      20          20
```

In `program.s`, `# rb local=1 name-bytes=95..100 rsp+40` connects the declaration of `ships` in the LF example to its stack address. The first 32 bytes are reserved for calls. Each declaration takes eight bytes in source order. Follow the `# rb` comments above the moves to find the expression or statement that read or wrote a value.

## Verification

[CI on Windows and Linux](.github/workflows/native.yml) runs Cerune programs and Clang in this order.

| Step | What it checks |
| --- | --- |
| [Parser tests](tests/parser.ceru) | `cerune project test --manifest Cerune.toml --tests Cerune.test.toml --allow-read .` compares instruction counts, spans and errors on four routes. |
| [Registration](tests/configure.ceru) | Lists executables, working directories, timeouts and output limits for each phase. |
| [Instruction comparison](tests/compile.ceru) | Runs **Ribuné itself** on Native, HIR, MIR, SSA and VM. Checks complete assembly for a given target, thirteen invalid inputs and exclusive creation. |
| Clang | Assembles and links the output of the native Ribuné compiler. It provides an independent reference for future Cerune tools. |
| [Execution comparison](tests/execute.ceru) | Runs seven executables and compares output, exit status, failure reason and position with both the Rust compiler's default executor and expected results. |

Only a full pass creates `stage1/verified.txt`. CI starts in a fresh directory and fails if that file is missing.

## Trace an expression

| Step | What to look for |
| --- | --- |
| [Parser](src/parser.ceru) | Reads declarations, reassignments, `print`, decimal integers and left-associative `+` and `-`. Keeps UTF-8 byte offsets while skipping whitespace and `//` comments. |
| [Instruction selection](src/x64.ceru) | In the harbour example, `# rb 1 bytes=40..46` in `program.s` identifies `15 + 5`. The following `addq` performs the addition and `jo` checks overflow. |
| [Output](src/runtime.ceru) | Converts signed 64-bit integers to decimal and sends the remaining bytes after a short write via Windows `_write` or Linux `write`. |

The [overflow example](examples/overflow.ceru) prints `7`, writes `ribune-v1 integer-overflow bytes=16..39` to stderr and exits with status 1. Offsets start at zero and exclude the end byte.

## Trace machine code back to an expression

The [byte comparison project](Cerune.bytes.toml) checks seven operations from the harbour example and 52 from a test with 13 variables using the Cerune libraries from [Sashimi](https://github.com/Cerune-Lang/Sashimi/tree/c057d38b941e9774f097c12b8ac544ef24777194) and [Symnexa](https://github.com/Cerune-Lang/Symnexa/tree/05762cedfa37a1c550d732c2ab67402fcac12676). Compare the same expression in the `instruction-offsets-…` CI artifacts for the two targets.

```text
Target     Source span   Expression    Offset from main   Overflow target
Linux         40..46       15 + 5            14                105
Windows       40..46       15 + 5            54                145
```

Source spans count UTF-8 bytes. On Windows, the instructions that disable output newline translation take 40 bytes before the expression in this example. The target column shows the print routine for a call and zero for a load or store.

1. [The probe](tests/compile.ceru) appends label differences to a copy of the generated assembly. Clang resolves the offsets. Both hosts use ELF to extract the probe's `.text` bytes. The executable uses the original assembly.
2. [The checker](tests/bytes.ceru) parses the source, asks Sashimi for the moves and arithmetic instructions, and uses Symnexa to calculate relative branch and call displacements. Short branches must also fit in a signed byte.
3. The checker changes one byte at a time in a private copy for each of the 59 operations. The tests include offsets `rsp+120` and `rsp+128`, where the displacement grows from one to four bytes. It writes `bytes-ok.txt` only after detecting every change.

Only this check needs the two libraries. [CI](.github/workflows/native.yml) checks out the manifests and Cerune sources from the commits above into `target/Sashimi` and `target/Symnexa`. [Cerune.lock](Cerune.lock) checks SHA-256 hashes including source line endings. For a local copy, keep the LF bytes stored in Git, for example with `git -c core.autocrlf=false archive`. The execution tests cover the platform-specific I/O routines.

## Scope and next steps

- The compiler reads `input.ceru` (UTF-8, up to 16 KiB) and creates a new `program.s` (up to 128 KiB). Literals range from 0 to 9223372036854775807. Each operand costs one instruction, as does the final store or print in each statement. The limit is 256 instructions. Names start with an ASCII letter or `_` and may include digits after the first character.
- For rejected input the compiler returns `ribune-v1 error`, a reason and a byte offset when applicable. Both a successful compilation and a reported input error return status 0. Callers use a fresh directory and check for both `ribune-v1 ok` and a new output file.
- Next, support functions, branches and loops, then try recompiling small functions from Ribuné. The plan is to implement machine code and object generation in [Sashimi](https://github.com/Cerune-Lang/Sashimi) and linking in [Symnexa](https://github.com/Cerune-Lang/Symnexa) using Cerune. The check above uses both Cerune libraries. Clang still assembles and links the executable.
- Ouroboros will manage generations, provenance, launch and time limits, and route selection.

## License

[MIT](LICENSE-MIT) or [Apache-2.0](LICENSE-APACHE).
