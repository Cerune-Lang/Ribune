# Verify Ribuné

[Ribuné](../README.en.md) · [日本語](verification.ja.md)

Compile identical source through several routes and compare the instructions and their output. If a check fails, inspect the [source expression](#trace-an-expression) and [machine code](#trace-machine-code-back-to-an-expression).

## Verification

[CI on Windows and Linux](../.github/workflows/native.yml) runs Cerune programs and Clang in this order.

| Step | What it checks |
| --- | --- |
| [Parser tests](../tests/parser.ceru) | `cerune project test --manifest Cerune.toml --tests Cerune.test.toml --allow-read .` compares instruction counts, spans and errors on four routes. [Find the input by output line](#find-the-input-by-output-line). |
| [Registration](../tests/configure.ceru) | Lists executables, working directories, timeouts and output limits for each phase. |
| [Instruction comparison](../tests/compile.ceru) | Run two Native builds of Ribuné and the v0.11.0 HIR, MIR, SSA and VM executors. Compare all assembly for 83 programs and diagnostics for 179 rejected inputs. Check that both builds refuse to overwrite an existing file. |
| Clang | Assembles and links the output of the native Ribuné compiler. It provides an independent reference for future Cerune tools. |
| [Execution comparison](../tests/execute.ceru) | Runs 82 executables and compares output, exit status, failure reason and position with both the Rust compiler's default executor and expected results. |

CI starts in a fresh directory. Each run can register up to 64 executables including the reference compiler. The first run saves successful exits in `completed.txt`. The second adds expected stops and writes the combined `verified.txt`.

| Report | What to look for |
| --- | --- |
| `stage1/compiled.txt` | Appears after all assembly and diagnostic comparisons pass. If a comparison stops early, look for the input and route in the preceding log. |
| `stage1/verified.txt` | One line per [test program](../tests/cases.ceru) with the exit code and captured stdout. For runtime failures it includes the diagnostics from both Cerune and Ribuné. |

In `bytechain`, the final `u8` in `255 + 1 - 1u8` determines the type of the first addition too. The report shows the earlier output `10\n` and both executions stopping at `255 + 1` (`bytes=16..21`).

The input tests also feed nested type constructors and `match` expressions directly to both Native builds via `--check`. At 24 levels the two inputs produce 50 and 196 instructions respectively. At 25 levels Ribuné reports `expression-depth` at byte offsets 171 and 415. Cerune v0.11.0 itself limits delimiter nesting to 16 levels when reading source.

The guard in `E::A{} if … => true` can itself contain a `match`. The test generates 244 instructions at 15 levels. At 24 levels it exceeds the 256-instruction limit at byte 796. At 25 levels it reaches the expression depth limit first, while parsing the inner guard at byte 463.

Check the reason for stopping too. The [input test](../tests/compile.ceru) builds a 967-byte expression with 24 levels. Windows exit code `0xc00000fd` means the stage 1 process exhausted its stack before Ribuné could report the offending byte. The [expression parser](../src/expr.ceru) handles calls and constructors first. Only a name lookup calls `reference`, so the temporaries for that lookup occupy a frame only when needed.

### Find the input by output line

In [Cerune.test.toml](../Cerune.test.toml), `stdout` under `[tests.parser.expect]` holds all 96 expected lines. To support both Cerune v0.11.0 and v0.12.0, we use a multiline string with an LF after every line, including the last.

In development builds of Cerune, `project test` reports the first differing output line, counting from 1. Use the table to find the input in [`tests/parser.ceru`](../tests/parser.ceru). For example, `line 65` comes from the second pass through the loop over the bindings in `vars`. The expected value of `binding.mutable` for `_a2` is `false`.

| Output lines | Inputs to check |
| --- | --- |
| 1–11 | [`byte_comparisons`](../tests/parser.ceru#L4-L19), [`array_repeat`, function names and calls](../tests/parser.ceru#L55-L68) |
| 12–37 | [`match` expressions, `u8` arithmetic and comparisons using `choice` and `pair`](../tests/parser.ceru#L69-L96) |
| 38–46 | [Minimum `i64` and parenthesis depth](../tests/parser.ceru#L97-L109) |
| 47–55 | [`main` declarations and `return`](../tests/parser.ceru#L110-L122) |
| 56–66 | [Instruction count and spans for `print(15+5-3)`, instruction count and bindings `let` and `_a2` in `vars`](../tests/parser.ceru#L123-L134) |
| 67–72 | [Missing operand or semicolon, out-of-range literal and unknown name](../tests/parser.ceru#L135-L141) |
| 73–83 | [Nested calls and parentheses, recursion and the slots for three bindings named `n`](../tests/parser.ceru#L142-L156) |
| 84–90 | [`if` depth, `break` outside a loop, type errors and missing `return`](../tests/parser.ceru#L157-L166) |
| 91–95 | [Nested and unclosed comments](../tests/parser.ceru#L168-L176) |
| 96 | [Constant declarations and references in `scalar_constants`](../tests/parser.ceru#L26-L52) |

### Check function order and measure parsing time

As each file is indexed, the [parser](../src/parser.ceru) reserves space for its function headers up to a total of 128. It then reserves one body per registered function. Both arrays use `array_try_push` so adding a function can reuse the space holding earlier entries.

The `headers` test fills the 256 instructions with 126 local functions and two in `tail.ceru`. It checks the source positions of the last two names in the assembly. Adding one local function makes the `pub` after `/*港*/` in `tail.ceru` the start of declaration 129. Every route must report `instruction-limit byte=29 source=tail.ceru`. These two tests compare compilation results. The execution suite runs the same 82 programs.

Use Cerune v0.12.0 for its `std:time` module. [Measure parsing time](../tests/parse_time.ceru) with one warmup and five timed calls to `parser::parse` per input. The first command measures elapsed time. The second replays 40 clock readings to check the order of the samples.

```sh
cerune run-vm tests/parse_time.ceru --file-root src
cerune run-vm tests/parse_time.ceru --file-root src --clock-samples-ns "0,1,1,3,3,6,6,10,10,15,15,21,21,28,28,36,36,45,45,55,55,66,66,78,78,91,91,105,105,120,120,136,136,153,153,171,171,190,190,210"
```

The first line of each pair gives the function count, input bytes and instruction count. The second gives five durations in nanoseconds. With the fixed clock the durations run from 1 through 20 in order. The eight functions come from Ribuné itself. The 32- and 64-function inputs add short functions. The 128-function input uses only functions that return their sole argument. Input preparation and result checks take place outside the timed calls.

### Check the source and executable for stage 1

The [verification plan](../Cerune.release.toml) runs the parser suite, a loop, a misplaced `break` and an import from standard input on four routes each. It then gives the loop to the built compiler and checks that it reports 13 operations. Use `target/stage1` from the [Linux build](examples.en.md#build-and-run-on-linux) and a fresh receipt filename.

```sh
target=x86_64-unknown-linux-gnu
cerune project release verify --manifest Cerune.toml --tests Cerune.test.toml --release Cerune.release.toml --target "$target" --allow-read . --build target/stage1 --receipt target/stage1-verification.json
```

CI builds the same Ribuné sources twice, once with [v0.11.0](https://github.com/Cerune-Lang/Cerune/releases/tag/v0.11.0) and once with [v0.12.0](https://github.com/Cerune-Lang/Cerune/releases/tag/v0.12.0). Both builds are stage 1.

| CI artifact | What to look for |
| --- | --- |
| `stage1-…-cerune-…` | The name includes the released kit version, kit SHA-256 and Ribuné commit. |
| `distribution-…` | Verification report after packaging and extracting the v0.12.0 build. The archive stays on the runner. |
| `compiler-inputs-…` | Both `project check --sources --json` reports. Compare the names and SHA-256 hashes under `sources.ribune.files` to identify changed inputs. |

Each receipt's `candidate` records the input digest in `source_sha256`, the executable digest in `sha256` and the result in `observed`. The inputs include bundled standard modules. For example, v0.12.0 has an updated `std:string` that also imports `std:option`. This changes the combined digest even when every Ribuné file matches.

In two local Windows builds with the same compiler, only `TimeDateStamp` in the PE header changed. Check the executable against the `sha256` in its own receipt. To compare compiler behavior, check the assembly and diagnostics produced for the same inputs.

### Run the extracted compiler

On Windows and Linux, CI packages and extracts stage 1 built with Cerune v0.12.0 and runs `--check` again. Cerune v0.11.0 predates support for packaging large reports. Use Cerune v0.12.0 to repeat the [Cerune #600](https://github.com/Cerune-Lang/Cerune/issues/600) check.

```sh
cerune project release package --receipt target/stage1-verification.json --build target/stage1 --archive target/ribune.tar.gz --json
```

Build and verify with Cerune v0.12.0 as above, then supply a new archive name. Compare `candidate.sha256` with `extracted.executable_sha256` and look for `ribune-v1 checked instructions=13` in `extracted.observed.stdout`. CI frees the temporary packaging and extraction directories before starting the build with v0.11.0.

## Trace an expression

| Step | What to look for |
| --- | --- |
| [Parser](../src/parser.ceru) | Collects [types and fields](../src/products.ceru) and [function signatures](../src/functions.ceru) before parsing [statements](../src/statement.ceru), [enum patterns](../src/patterns.ceru), branches and loops. In [expressions](../src/expr.ceru), arithmetic binds first, followed by ordered comparisons, equality, logical AND and logical OR. Keeps UTF-8 byte offsets while skipping whitespace, `//` comments and nested `/* ... */` comments. |
| [Instruction selection](../src/x64.ceru) | In the harbour example, `# rb 1 bytes=40..46` in `program.s` identifies `15 + 5`. The following `addq` performs the addition and `jo` checks overflow. |
| [Entry and exit](../src/entry.ceru) | Reserves stack space, preserves output LF on Windows and returns an exit status. |
| [String concatenation](../src/heap.ceru) | Copies the exact input byte counts and keeps strings referenced by locals and expressions alive. |
| [Output](../src/runtime.ceru) | Prints decimal integers, `true` or `false`, and UTF-8 strings. Sends the remaining bytes after a short write via Windows `_write` or Linux `write`. |

The [overflow example](../examples/overflow.ceru) prints `7`, writes `ribune-v1 integer-overflow bytes=16..39` to stderr and exits with status 1. Offsets start at zero and exclude the end byte.

## Trace machine code back to an expression

The [byte comparison project](../Cerune.bytes.toml) uses the Cerune libraries from [Sashimi](https://github.com/Cerune-Lang/Sashimi/tree/3da39eb3fc94be818f973e0bfa50d7482f1a1fa7) and [Symnexa](https://github.com/Cerune-Lang/Symnexa/tree/8815585fb10ef1ca5f86157c80e7dbe21a3ba0ec). Counts exclude labels, which occupy no bytes.

| Test | Harbour | 13 variables | Calls | Beacons | Gates | Signals | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Operations checked | 7 | 52 | 32 | 48 | 63 | 64 | 266 |
| Changed bytes | 87 | 429 | 305 | 403 | 392 | 468 | 2,084 |

Compare the same expression in the `instruction-offsets-…` CI artifacts for the two targets.

```text
Target     Source span   Expression    Offset from main   Overflow target
Linux         40..46       15 + 5            14                105
Windows       40..46       15 + 5            54                145
```

Source spans count UTF-8 bytes. On Windows, the instructions that disable output newline translation take 40 bytes before the expression in this example. The target column shows the destination of a call (including the print routine) and zero for a load or store.

The assembly marks this expression with `# rb 1 bytes=40..46`, followed by `.Lrb1:` on the next line. Before assembly, the [annotation check](../tests/annotations.ceru) parses the source again and compares each instruction number, source span and label in order. It checks all 362 entry operations in the six examples above plus `byteat` and `byteops`, including labels that share an address. This catches a wrong source span even when the machine code is identical.

1. [The probe](../tests/compile.ceru) appends label differences to a copy of the generated assembly. Clang resolves the offsets. Both hosts use ELF to extract the probe's `.text` bytes. The executable uses the original assembly.
2. [The checker](../tests/bytes.ceru) parses the source and asks Symnexa to calculate the displacement from the end of each jump or call. It uses Sashimi to encode the complete instructions, including the register tests and jumps to the failure handler. A short branch must fit in a signed byte.
3. For each of the 266 operations, the checker changes one byte at a time across its entire instruction sequence. It checks each operation's end against the next label and records the counts in `bytes-ok.txt` after detecting all 2,084 changes. This includes the change from a one-byte stack displacement at `rsp+120` to four bytes at `rsp+128`.

For example, the [signals program](../examples/signals.ceru) prints a value at source bytes `306..315`. In the Windows build, the call at 267 goes to the print routine at 602. The next instructions test `eax` and jump to 527 on failure. The `failure` column records that destination. Ribuné checks `edx` after calls to user functions.

For the [`byteops` example](../tests/compile.ceru), the checker reads seven arithmetic operations including remainder from ELF on Linux and COFF on Windows. It changes each of the 161 bytes in turn and records how many changes it caught in `arithmetic-ok.txt`. For example, `n/2` spans source bytes `47..50` and `n%10` spans `58..62`. The table gives offsets from `main`. The end of each range is the start of the next instruction.

| Target | Expression and machine code | Overflow target | Zero divisor target |
| --- | ---: | ---: | ---: |
| Linux | `n/2` · `184..233` | 1013 | 944 |
| Linux | `n%10` · `263..298` | — | 1152 |
| Windows | `n/2` · `232..281` | 1061 | 992 |
| Windows | `n%10` · `311..346` | — | 1200 |

Dividing the minimum `i64` by −1 overflows the quotient and gives a remainder of zero. Ribuné checks the divisor with `cmpq $-1, %r10` for both `/` and `%`. The checker uses Sashimi’s `CmpImm8To64` to encode −1 as a one-byte immediate and compares the resulting four-byte instruction with Clang’s output.

For `%`, Ribuné first clears `rdx` with `xorl %edx, %edx`. If the divisor is −1, it jumps straight to `movq %rdx, %rax` to return zero. The checker encodes those two instructions with `Xor32` and `Mov64` and verifies that the jump lands at the start of `movq`. The `divmin`, `divzero` and `remzero` tests check the stop reason, expression span and prior output for overflow and for both operations with a zero divisor.

For the [letter example](../examples/letters.ceru), the test reads the string data from the same object file that goes to the linker. It changes one byte at a time across the seven lengths, payloads and extra line feeds. `text-ok.txt` records each offset and length and the 92 changes detected.

For `i64(text[index])`, Ribuné compares the index in rax with the byte count at the address in r10. It skips the eight-byte length to read a byte in range and loads −1 otherwise. An unsigned comparison against 255 sends the latter case to the conversion failure handler.

[The checker](../tests/bytes.ceru) uses Sashimi’s `CmpLoad64`, `MovzxIndexed8To64`, `MovImm32To64` and `CmpRaxImm32` to encode those four instructions. It checks where the read, byte conversion and widening start and where conversion failure branches. In `text-ok.txt`, `access` and `access-table` count the detected single-byte changes across 41 bytes of machine code and 40 bytes of offsets. The latter cover three rows plus the start of the instruction after widening.

Cerune v0.12.0 runs the checker. It uses `std:bytes::read_le` to read three four-byte offsets per row. They locate the instruction, its destination and an optional error handler. The third field identifies a call or print failure or a zero divisor in division or remainder, and is zero when unused. [CI](../.github/workflows/native.yml) checks out the manifests and Cerune sources from the commits above into `target/Sashimi` and `target/Symnexa`. [Cerune.lock](../Cerune.lock) checks SHA-256 hashes including source line endings. For a local copy, keep the LF bytes stored in Git, for example with `git -c core.autocrlf=false archive`. The execution tests cover the platform-specific I/O routines.

## Progress toward self-hosting

The [compilation tests](../tests/compile.ceru) read eight of Ribuné’s own modules.

| Source | Functions recompiled |
| --- | ---: |
| [`ascii.ceru`](../src/ascii.ceru) | 2 |
| [`entry.ceru`](../src/entry.ceru) | 2 |
| [`ir.ceru`](../src/ir.ceru) | 2 |
| [`layout.ceru`](../src/layout.ceru) | 3 |
| [`lex.ceru`](../src/lex.ceru) | 3 |
| [`operator.ceru`](../src/operator.ceru) | 2 |
| [`runtime.ceru`](../src/runtime.ceru) | 4 |
| [`width.ceru`](../src/width.ceru) | 3 |

- Ribuné can recompile 21 functions, `Frame`, `Instruction`, `Effect` and the six instruction enums from eight of its own modules. The plan is to implement machine code and object generation in [Sashimi](https://github.com/Cerune-Lang/Sashimi) and linking in [Symnexa](https://github.com/Cerune-Lang/Symnexa) using Cerune. The check above uses both Cerune libraries. Clang still assembles and links the executable.
- [Ouroboros](https://github.com/Cerune-Lang/Cerune/issues/249) will manage generations, provenance, launch and time limits, and route selection.
