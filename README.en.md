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
Cerune v0.11.0 ──▶ Ribuné A ──┐
                               ├─ Compare program.s from the same input.ceru
Cerune v0.12.0 ──▶ Ribuné B ──┘
                               ↓
                        Clang assembles and links
                               ↓
                          Output 17, -3
```

Use `project build native` with either version of Cerune to build stage 1 locally. CI builds both and compares the instructions Ribuné selects from the input. Compiling Ribuné itself with stage 1 to produce stage 2 is a future milestone.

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

## Call functions with the same name

[station.ceru](examples/station.ceru) imports [tide.ceru](examples/tide.ceru) and [tower.ceru](examples/tower.ceru). All three files define `level`.

```text
1 station.ceru ── tide ──▶ 2 tide.ceru
     │                         ▲
     └─ tower ─▶ 3 tower.ceru ─┘ pub import … as sea
```

| Call | Calculation | Output |
| --- | --- | ---: |
| `tide::level(4)` | Double the tide reading | 8 |
| `tower::level(4)` | Add the tower height of 3 to the tide level | 11 |
| `tower::sea::level(2)` | Reach the same tide function through the public alias `sea` | 4 |
| `level(4)` | The local function returns its argument | 4 |

Use Ribuné from the Linux example above. Continue with Clang after seeing `ribune-v1 ok`.

```sh
mkdir target/station-src
cp examples/station.ceru examples/tide.ceru examples/tower.ceru target/station-src/
target/stage1/program --cerune-runtime-v1 --file-root target/station-src -- "$target" station.ceru station.s
clang --target="$target" target/station-src/station.s -o target/station
target/station
```

In `station.s`, each `# rb import` records the importing file number, UTF-8 byte offset, alias and destination. Both `tide` and `sea` refer to file 2. Instruction offsets start at zero in the defining file. For example, `bytes=51..54 file=2 source=hazard.ceru` in the [failure test](tests/compile.ceru) points to `8/n` in the second file.

- Put `import "tide.ceru" as tide;` at the start of the file. Use `pub fn` to expose a function, `pub type` or `pub enum` to expose a type and `pub import` to expose an alias.
- Put the files directly under the same `--file-root`. Use ASCII letters, digits, `_` and `-` followed by `.ceru`. Use consistent spelling. The loader walks imports depth first and reads each distinct name once.
- The entry and imports together can use up to 128 files and 16 KiB. The compiler reports cycles and top-level statements in imported files at their source positions. Standard input mode (`--check`) reads one source and reports `import-needs-file` at an import.

## Check a program before generating assembly

`--check` reads UTF-8 source from standard input and checks names, types and branch destinations. Try it with the executable above. It needs no file access grant.

```sh
target/stage1/program --check < examples/beacons.ceru
# ribune-v1 checked instructions=58
```

The 58 internal operations include ten labels. Use the regular build and execution steps to check assembly size and program output. The input limit is 16 KiB including CR and LF. When a newline fills the last byte, one more read checks for EOF. Input failures stop with a Cerune input diagnostic. Syntax and type errors use the same `ribune-v1 error` and source offset as file input.

[Comment handling](src/lex.ceru) follows the [Cerune v0.12.0 comment rules](https://github.com/Cerune-Lang/Cerune/pull/589). `//` runs to the end of the line. A block comment ends at the matching `*/`. The [loop test](Cerune.test.toml) puts a brace and a nested `/* // */` inside a comment. The loop still takes 13 operations.

```cerune
print(1); /* outer /* inner */
```

The outer comment is still open, so `--check` reports `ribune-v1 error unterminated-block-comment byte=10`. The offset counts UTF-8 bytes from zero.

### Check the same file with a saved copy of Ribuné

A development build of Cerune that includes [#649](https://github.com/Cerune-Lang/Cerune/pull/649) can save Ribuné as IR and VM bytecode. Run these commands from the repository root with fresh output paths. Each JSON file includes Ribuné's own source code.

```sh
mkdir -p target
cerune project build ir ribune --manifest Cerune.toml --allow-read . --include-sources -o target/ribune.ir.json
cerune project build vm ribune --manifest Cerune.toml --allow-read . --include-sources -o target/ribune.vm.json

cerune run-image ir target/ribune.ir.json --allow-stdin -- --check < examples/beacons.ceru
cerune run-image vm target/ribune.vm.json --allow-stdin -- --check < examples/beacons.ceru
```

Both runs print `ribune-v1 checked instructions=58`, matching the executable above. The `--allow-stdin` flag lets the compiler read the program from standard input. Cerune passes `--check` after `--` to Ribuné.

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

A colon declares a name. The leading `let` is optional. You can write `i64`, `u8`, `bool`, `string`, `[u8]` or a named type, use `infer` or omit the type name. Only a name declared with `mut` accepts reassignment. Ribuné computes the entire right side before writing the result.

```text
                       Initial  Arrival   Saved   Departure
rsp+32   initial            15       15      15          15
rsp+40   ships              15       20      20          17
rsp+48   arrivals            5        5       5           5
rsp+56   snapshot            –        –      20          20
```

In `program.s`, `# rb local=1 name-bytes=95..100 rsp+40` connects the declaration of `ships` in the LF example to its stack address. The first 32 bytes are reserved for calls. Each `i64`, `u8`, `bool`, string address or byte array address takes eight bytes. Follow the `# rb` comments above the moves to find the expression or statement that read or wrote a value.

## How many bytes are in the subject?

The [letter example](examples/letters.ceru) saves a subject before assigning a new one. The function that retrieves the saved subject returns all seven original bytes.

```cerune
mut subject: string = "港\0A\r\n";
saved: = subject;
subject = "朝";
print(byte_len(saved));           // 7
print(saved == "\u{6E2F}\0A\r\n"); // true
print(saved != "港\0B\r\n");      // true
print("é" == "e\u{301}");         // false
```

```text
address → [length 7 in eight bytes] [E6 B8 AF  00  41  0D  0A] [0A]
                                        港      NUL  A   CR  LF   print newline
```

The [literal reader](src/literal.ceru) keeps `/*` and `}` inside quotes as text. Each `Text` instruction records the byte offsets of the opening quote and the byte just after the closing quote. The emitter sizes its decoding buffer from the bytes inside those quotes. In `("港" /* note */)`, the instruction still identifies the full expression, while the buffer holds just the three bytes of `港`. Ribuné emits numeric bytes into `.rdata` on Windows and `.rodata` on Linux. Both `==` and `!=` compare lengths and all content bytes. `print` includes one extra LF.

[Two functions in Ribuné](src/operator.ceru) use these strings to parse operators. The test recompiles their actual source and runs the result. `spelling(60, 61)` returns `"<="` and `precedence` maps it to `4`.

## Join two strings

[The dispatch example](examples/dispatch.ceru) puts a NUL between a port and a cargo code. Ribuné evaluates the left argument once and saves it before evaluating the right one.

```cerune
mut text: = concat("港", concat("\0", "A"));
saved: = text;
text = concat("", "B");
print(byte_len(saved));  // 5
print(saved[3]);         // 0
print(text);             // B
```

Ribuné uses `concat` in [its two entry point helpers](src/entry.ceru). The `emitmain` test asks Ribuné to compile that file, then runs the result to generate the Linux and Windows entry sequences and the instructions that restore the stack on exit. The comparison includes every line ending.

### Which strings and arrays stay in memory?

A program containing a `Concat` instruction gets [a string heap](src/heap.ceru). In the example above, `saved` still refers to the original five bytes after assignment to `text`. The table starting at `rbx` records the allocation for each local or temporary. Register `r8` tracks the current value. Numbers and literals use a zero entry.

Strings and arrays each have a 64 MiB limit. Before a new request would exceed either limit, or after 16,384 requests for nonempty values across both, the runtime marks referenced strings and arrays and frees the rest. It releases all remaining strings on exit. A request that still exceeds the limit reports `allocation-limit-exceeded`. A failed memory allocation reports `allocation-failed`. Both include the byte range of the expression.

In the [execution tests](tests/cases.ceru), `growth` doubles a one-byte string repeatedly. It stops at the same expression as Cerune when the previous 32 MiB must stay alive while creating a 64 MiB result. The `stress` case processes over 75 MiB in total by reclaiming old strings, then reads two fields saved at the start.

In `reuse` a 32 MiB copy becomes collectible on leaving an `if` block. The next record reuses the slot. Its field and the original string fit exactly in 64 MiB. In `own` the previous copy is still needed, so the third allocation stops at the expression creating that field.

## Copy and update a byte array

[The buffer example](examples/buffers.ceru) keeps the first byte of 港 and a snapshot taken before the second write.

```cerune
mut data: [u8] = array_repeat::<u8>(0, 3);
data[0] = "港"[0];
saved: = data;
data[1] = 9;
print(array_len(data)); // 3
print(data[0]);         // 230
print(saved[1]);        // 0
```

| Operation | What the generated program does |
| --- | --- |
| `array_repeat::<u8>(seed, count)` | Evaluate the seed and then the count, once each, even for zero elements. |
| `array_len(data)`, `data[i]` | Read the existing storage. An index has type `i64`. |
| `data[i] = expression;` | Check the index before evaluating the right side. An invalid index stops at `[i]`. |
| `saved: = data;`, `edit(data)`, `return data;` | Copy the local array. Each copy can change independently. |

In [the decimal formatter](src/width.ceru), `decimal_digits(12345)` allocates five elements and fills them from the right. Ribuné recompiles this function and checks that reading from the left gives `49 50 51 52 53`, the ASCII codes for `12345`.

Following [Cerune's array memory limit](https://github.com/Cerune-Lang/Cerune/blob/master/docs/design/owned-arrays.en.md), each element counts as eight bytes. The 64 MiB limit allows 8,388,608 live elements. The payload occupies one physical byte per element. Array fields in records and enums, printing or comparing whole arrays and other element types remain future work.

## Take a range from a byte array

The [circular scale](examples/byte_range.ceru) uses `(i + 8) % 10` to produce 8, 9, 0, 1, 2, 3. Calling `array_copy_range(readings, 1, 4)` copies 9, 0, 1. Changes to either array leave the other intact. Equal positions give an empty array. Ribuné evaluates the positions from left to right and checks `0 ≤ start ≤ end ≤ length`.

Ribuné itself uses both operations in [`directive_bytes`](src/width.ceru). To write an assembly `.byte` directive, it spells the bytes in decimal and returns the filled part of the buffer. For example, `"港\0A"` becomes `230,184,175,0,65,10`. The final 10 is the line feed used for printing.

## Read one byte at a time

The [indexing example](examples/byte_index.ceru) reads `"港\0A"` from left to right. The three bytes of 港 followed by NUL and A give `230 184 175 0 65`.

```cerune
text: = "港\0A";
print(text[1]);            // 184
print(i64(text[1]) + 100); // 284
print(text[3] == 0);       // true
```

The index is an `i64` and the result is a `u8`. For `text[5]`, two instructions point back to the same source range.

| Instruction | Result for this input |
| --- | --- |
| `ByteAt` | Index 5 reaches the length of 5. Return the internal value `-1` without reading the payload. |
| `ToByte` | The value `-1` falls outside 0 through 255. Stop with `integer-conversion-out-of-range`. |

`u8(256)` fails during conversion. The addition in `255u8 + 1` stops with `integer-overflow`. Convert to `i64` before adding when the result needs more than a byte.

Ribuné also recompiles [three functions in its lexer](src/lex.ceru). `peek` returns `-1` at the end, `comment_end` finds the end of a nested comment, and `skip` skips whitespace and comments.

## Compare gate readings before and after an update

The [gate example](examples/gates.ceru) records the water level and the lamp state at two gates.

```cerune
type Gate { level: i64, lit: bool }
type Pair { west: Gate, east: Gate }
```

First, `previous: = now;` saves both readings. To raise the western level by three and turn off its lamp, use `..now` to keep the eastern reading.

```cerune
mut now: Pair = Pair {
    east: Gate { lit: true, level: 8 },
    west: Gate { level: 2, lit: true },
};
previous: = now;
now = Pair {
    ..now,
    west: Gate { ..now.west, level: now.west.level + 3, lit: false },
};
```

| Field | Saved `previous` | Updated `now` |
| --- | ---: | ---: |
| `west.level` | 2 | 5 |
| `west.lit` | true | false |
| `east.level` | 8 | 8 |

Expressions run once in written order. Field positions follow declaration order. Each `# rb field` in `program.s` records the byte offset from the start of the enclosing value.

```text
             west             east
             level   lit      level   lit
now          rsp+32  rsp+40   rsp+48  rsp+56
previous     rsp+64  rsp+72   rsp+80  rsp+88
```

The [lock example](examples/locks.ceru) uses a public type from the [gauge module](examples/gauge.ceru). The output of `note` starts with `7 2 9 3`, showing the evaluation order of the lock number, lower level, upper level and increment. Use the stage 1 compiler from the Linux steps above.

```sh
mkdir target/locks
cp examples/locks.ceru examples/gauge.ceru target/locks/
target/stage1/program --cerune-runtime-v1 --file-root target/locks -- "$target" locks.ceru locks.s
clang --target="$target" target/locks/locks.s -o target/locks/run
target/locks/run
```

## Read the level after switching a lamp off

In [the signal example](examples/signals.ceru), a bright red lamp triggers an alarm. The program turns the lamp off and prints the level that triggered it.

```cerune
enum Signal { Dark, Light { level: i64, red: bool } }
mut lamp: = Signal::Light { red: true, level: 7 };

match lamp {
    Signal::Light { level: n, red: alarm } if alarm && n > 5 => {
        lamp = Signal::Dark {};
        print(n);
    },
    Signal::Light { level: n, red: _ } => { print(n + 1); },
    Signal::Dark {} => { print(0); },
}
```

`match` reads `lamp` once and saves its value on the stack. It tests the tag before evaluating each matching guard, in source order.

| Value | First 8 bytes | Next 8 bytes | Last 8 bytes |
| --- | --- | --- | --- |
| `lamp` after switch-off | 0 (Dark) | 0 | 0 |
| Saved value | 1 (Light) | 7 (n) | 1 (alarm) |

`print(n)` reads `7` from the saved value. The final `match` expression in the example reads the updated lamp and returns `false`. Look for `# rb variant=` in the assembly to find the declaration position and tag, and `# rb field=` to find each field offset.

Include one unguarded arm for each variant. Use `red: _` to ignore a field. All arms of a `match` expression must yield the same type.

[Ribuné’s instructions](src/ir.ceru) use `Calculate` for addition, subtraction, multiplication, division and remainder. To multiply the current value by 4, the instruction pairs `Arithmetic::Multiply` with an `Operand::Literal` holding `4`. Passing a comparison such as `Relation::Equal` as the operator produces a type diagnostic at that argument.

[The recompilation test](tests/compile.ceru) asks Ribuné to read this file and compile its own `callee` function, which finds calls among 24 kinds of instruction. Running the result returns the function number for `Call` and `-1` for `Load`, `Calculate`, `Print` and `Concat`.

## Compile functions from Ribuné itself

On each call, Ribuné reserves stack space for parameters, local names and temporary results. Ribuné can now compile the [three functions and result type it uses for this calculation](src/layout.ceru).

```cerune
pub fn slot_offset(slot: i64) -> i64 {
    return 32 + slot * 8;
}

pub fn frame_size(slots: i64) -> i64 {
    return 40 + slots / 2 * 16;
}
```

[The test](tests/compile.ceru) imports the actual source with `import "layout.ceru" as stack;` and calls `stack::slot_offset(12)` and the other cases. With 13 values, `slot_offset(12)` puts the last at `rsp+128`. The result of `frame_size(13)` is 136 bytes, including 32 for outgoing calls.

[The call example](examples/calls.ceru) shows how to check evaluation order.

```cerune
saved: = 100;
print(saved + join(mark(1), mark(seed()), mark(3), mark(4)));
```

`mark` prints its argument and returns it. The output starts with `1 2 3 4` in order, followed by `1334` from adding 100 and 1234. The caller keeps earlier results on the stack until all arguments are ready, then loads these registers.

| Argument | 1 | 2 | 3 | 4 |
| --- | --- | --- | --- | --- |
| Windows x64 | rcx | rdx | r8 | r9 |
| Linux x86-64 | rdi | rsi | rdx | rcx |

Between functions generated by Ribuné, arguments occupy one register per word in the order above. For five or more words the caller passes their address in `r11` and the callee copies them into its own frame.

An `i64`, `u8`, `bool`, string address or byte array address uses `rax`. For a named result type the caller reserves enough words for the larger of the arguments and the result, then passes the address in `r11`. The callee saves it and writes the result after reading all arguments. For `stack::frame(13, true)`, the saved address goes at `rsp+136` and the frame occupies 152 bytes.

A failed operation reports its reason and source location once and returns 1 in `edx`. If the first argument divides by zero, execution stops before any print in the second argument.

## Where does a loop resume?

[The beacon example](examples/beacons.ceru) prints `0 2 4 2 10`. The inner `row` lasts for one iteration. The update uses the counter declared by `for`. After the loop, the original `row` (10) is visible again.

```text
for   continue ──▶ update ──▶ test
while continue ─────────────▶ test
      break    ──▶ exit the innermost loop
```

The first `continue;` spans bytes `138..147` with LF line endings. Look it up in `bytes-ok.txt` below. On Linux the jump at offset 98 from `main` goes to the update at 359. On Windows it goes from 146 to 407.

`&&` and `||` check both operand types at compile time and skip the right operand at run time when the left decides the result. The tests compile the [two character checks](src/ascii.ceru) that use these operators and test all 256 bytes as digits and identifier initials. The [decimal digit counter](src/width.ceru) uses `while`. It gives 1, 1, 2, 5 and 19 for 0, 9, 10, 12345 and the largest `i64`.

## Verification

[CI on Windows and Linux](.github/workflows/native.yml) runs Cerune programs and Clang in this order.

| Step | What it checks |
| --- | --- |
| [Parser tests](tests/parser.ceru) | `cerune project test --manifest Cerune.toml --tests Cerune.test.toml --allow-read .` compares instruction counts, spans and errors on four routes. |
| [Registration](tests/configure.ceru) | Lists executables, working directories, timeouts and output limits for each phase. |
| [Instruction comparison](tests/compile.ceru) | Run two Native builds of Ribuné and the v0.11.0 HIR, MIR, SSA and VM executors. Compare all assembly for 81 programs and diagnostics for 178 rejected inputs. Check that both builds refuse to overwrite an existing file. |
| Clang | Assembles and links the output of the native Ribuné compiler. It provides an independent reference for future Cerune tools. |
| [Execution comparison](tests/execute.ceru) | Runs 81 executables and compares output, exit status, failure reason and position with both the Rust compiler's default executor and expected results. |

CI starts in a fresh directory. Each run can register up to 64 executables including the reference compiler. The first run saves successful exits in `completed.txt`. The second adds expected stops and writes the combined `verified.txt`.

| Report | What to look for |
| --- | --- |
| `stage1/compiled.txt` | Appears after all assembly and diagnostic comparisons pass. If a comparison stops early, look for the input and route in the preceding log. |
| `stage1/verified.txt` | One line per [test program](tests/cases.ceru) with the exit code and captured stdout. For runtime failures it includes the diagnostics from both Cerune and Ribuné. |

In `bytechain`, the final `u8` in `255 + 1 - 1u8` determines the type of the first addition too. The report shows the earlier output `10\n` and both executions stopping at `255 + 1` (`bytes=16..21`).

The input tests also feed nested type constructors and `match` expressions directly to both Native builds via `--check`. At 24 levels the two inputs produce 50 and 196 instructions respectively. At 25 levels Ribuné reports `expression-depth` at byte offsets 171 and 415. Cerune v0.11.0 itself limits delimiter nesting to 16 levels when reading source.

The guard in `E::A{} if … => true` can itself contain a `match`. The test generates 244 instructions at 15 levels. At 24 levels it exceeds the 256-instruction limit at byte 796. At 25 levels it reaches the expression depth limit first, while parsing the inner guard at byte 463.

### Check the source and executable for stage 1

The [verification plan](Cerune.release.toml) runs the parser suite, a loop, a misplaced `break` and an import from standard input on four routes each. It then gives the loop to the built compiler and checks that it reports 13 operations. Continue the Linux example above with a fresh receipt filename.

```sh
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
| [Parser](src/parser.ceru) | Collects [types and fields](src/products.ceru) and [function signatures](src/functions.ceru) before parsing [statements](src/statement.ceru), [enum patterns](src/patterns.ceru), branches and loops. In [expressions](src/expr.ceru), arithmetic binds first, followed by ordered comparisons, equality, logical AND and logical OR. Keeps UTF-8 byte offsets while skipping whitespace, `//` comments and nested `/* ... */` comments. |
| [Instruction selection](src/x64.ceru) | In the harbour example, `# rb 1 bytes=40..46` in `program.s` identifies `15 + 5`. The following `addq` performs the addition and `jo` checks overflow. |
| [Entry and exit](src/entry.ceru) | Reserves stack space, preserves output LF on Windows and returns an exit status. |
| [String concatenation](src/heap.ceru) | Copies the exact input byte counts and keeps strings referenced by locals and expressions alive. |
| [Output](src/runtime.ceru) | Prints decimal integers, `true` or `false`, and UTF-8 strings. Sends the remaining bytes after a short write via Windows `_write` or Linux `write`. |

The [overflow example](examples/overflow.ceru) prints `7`, writes `ribune-v1 integer-overflow bytes=16..39` to stderr and exits with status 1. Offsets start at zero and exclude the end byte.

## Trace machine code back to an expression

The [byte comparison project](Cerune.bytes.toml) uses the Cerune libraries from [Sashimi](https://github.com/Cerune-Lang/Sashimi/tree/3da39eb3fc94be818f973e0bfa50d7482f1a1fa7) and [Symnexa](https://github.com/Cerune-Lang/Symnexa/tree/8815585fb10ef1ca5f86157c80e7dbe21a3ba0ec). Counts exclude labels, which occupy no bytes.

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

The assembly marks this expression with `# rb 1 bytes=40..46`, followed by `.Lrb1:` on the next line. Before assembly, the [annotation check](tests/annotations.ceru) parses the source again and compares each instruction number, source span and label in order. It checks all 362 entry operations in the six examples above plus `byteat` and `byteops`, including labels that share an address. This catches a wrong source span even when the machine code is identical.

1. [The probe](tests/compile.ceru) appends label differences to a copy of the generated assembly. Clang resolves the offsets. Both hosts use ELF to extract the probe's `.text` bytes. The executable uses the original assembly.
2. [The checker](tests/bytes.ceru) parses the source and asks Symnexa to calculate the displacement from the end of each jump or call. It uses Sashimi to encode the complete instructions, including the register tests and jumps to the failure handler. A short branch must fit in a signed byte.
3. For each of the 266 operations, the checker changes one byte at a time across its entire instruction sequence. It checks each operation's end against the next label and records the counts in `bytes-ok.txt` after detecting all 2,084 changes. This includes the change from a one-byte stack displacement at `rsp+120` to four bytes at `rsp+128`.

For example, the [signals program](examples/signals.ceru) prints a value at source bytes `306..315`. In the Windows build, the call at 267 goes to the print routine at 602. The next instructions test `eax` and jump to 527 on failure. The `failure` column records that destination. Ribuné checks `edx` after calls to user functions.

For the [`byteops` example](tests/compile.ceru), the checker reads seven arithmetic operations including remainder from ELF on Linux and COFF on Windows. It changes each of the 161 bytes in turn and records how many changes it caught in `arithmetic-ok.txt`. For example, `n/2` spans source bytes `47..50` and `n%10` spans `58..62`. The table gives offsets from `main`. The end of each range is the start of the next instruction.

| Target | Expression and machine code | Overflow target | Zero divisor target |
| --- | ---: | ---: | ---: |
| Linux | `n/2` · `184..233` | 1013 | 944 |
| Linux | `n%10` · `263..298` | — | 1152 |
| Windows | `n/2` · `232..281` | 1061 | 992 |
| Windows | `n%10` · `311..346` | — | 1200 |

Dividing the minimum `i64` by −1 overflows the quotient and gives a remainder of zero. Ribuné checks the divisor with `cmpq $-1, %r10` for both `/` and `%`. The checker uses Sashimi’s `CmpImm8To64` to encode −1 as a one-byte immediate and compares the resulting four-byte instruction with Clang’s output.

For `%`, Ribuné first clears `rdx` with `xorl %edx, %edx`. If the divisor is −1, it jumps straight to `movq %rdx, %rax` to return zero. The checker encodes those two instructions with `Xor32` and `Mov64` and verifies that the jump lands at the start of `movq`. The `divmin`, `divzero` and `remzero` tests check the stop reason, expression span and prior output for overflow and for both operations with a zero divisor.

Cerune v0.12.0 runs the checker. It uses `std:bytes::read_le` to read three four-byte offsets per row. They locate the instruction, its destination and an optional error handler. The third field identifies a call or print failure or a zero divisor in division or remainder, and is zero when unused. [CI](.github/workflows/native.yml) checks out the manifests and Cerune sources from the commits above into `target/Sashimi` and `target/Symnexa`. [Cerune.lock](Cerune.lock) checks SHA-256 hashes including source line endings. For a local copy, keep the LF bytes stored in Git, for example with `git -c core.autocrlf=false archive`. The execution tests cover the platform-specific I/O routines.

For the [letter example](examples/letters.ceru), the test reads the string data from the same object file that goes to the linker. It changes one byte at a time across the seven lengths, payloads and extra line feeds. `text-ok.txt` records each offset and length and the 92 changes detected.

For `i64(text[index])`, Ribuné compares the index in rax with the byte count at the address in r10. It skips the eight-byte length to read a byte in range and loads −1 otherwise. An unsigned comparison against 255 sends the latter case to the conversion failure handler.

[The checker](tests/bytes.ceru) uses Sashimi’s `CmpLoad64`, `MovzxIndexed8To64`, `MovImm32To64` and `CmpRaxImm32` to encode those four instructions. It checks where the read, byte conversion and widening start and where conversion failure branches. In `text-ok.txt`, `access` and `access-table` count the detected single-byte changes across 41 bytes of machine code and 40 bytes of offsets. The latter cover three rows plus the start of the instruction after widening.

## Scope and next steps

- The compiler reads `input.ceru` (UTF-8, up to 16 KiB) and creates a new `program.s` (up to 128 KiB). Decimal integer literals can have type `i64` or `u8`. Operations and branch labels count towards the combined limit of 256 instructions across the top level and all functions. Names start with an ASCII letter or `_` and may include digits after the first character.
- Fields of a `type` or `enum` can contain `i64`, `u8`, `bool`, `string` and other named types. Re-exporting the same definition preserves its identity. Two definitions with identical names and fields still denote distinct types. Named types in public signatures must also be public. Each named type and the combined arguments, locals and temporaries of each function can occupy up to 256 eight-byte words.
- Strings come from literals or `concat` and can pass through parameters, return values and fields. The string heap limit is currently fixed at 64 MiB.
- Field defaults and comparison or display of whole values of named types remain future work. Compare or print individual fields such as `now.west.level` today.
- A `fn` or `pub fn` takes zero to four parameters. Parameters and results can also use named types. Return at the end, in both arms of an `if`/`else` or in every arm of a `match`. Nesting of `if`, `else if`, `while`, `for` and `match` statements is limited to 24 levels. Top-level statements provide the entry point. Recursion and explicit `main` are unsupported. The expression parser allows 24 nested steps, counting entry into parentheses, arguments, field initializers, update bases, `match` expressions, subscripts, unary `-` and `!` and right operands.
- For rejected input the compiler returns `ribune-v1 error`, a reason and a byte offset when applicable. Both a successful compilation and a reported input error return status 0. Callers use a fresh directory and check for both `ribune-v1 ok` and a new output file.
- Ribuné can recompile seventeen functions, `Frame`, `Instruction`, `Effect` and the six instruction enums from seven of its own modules. The plan is to implement machine code and object generation in [Sashimi](https://github.com/Cerune-Lang/Sashimi) and linking in [Symnexa](https://github.com/Cerune-Lang/Symnexa) using Cerune. The check above uses both Cerune libraries. Clang still assembles and links the executable.
- Ouroboros will manage generations, provenance, launch and time limits, and route selection.

## License

[MIT](LICENSE-MIT) or [Apache-2.0](LICENSE-APACHE).
