# Run, translate and inspect Ribuné itself

[README](../README.en.md) · [日本語](routes.ja.md)

Give [Cerune v0.12.0](https://github.com/Cerune-Lang/Cerune/releases/tag/v0.12.0) the compiler source, [src/main.ceru](../src/main.ceru). The running compiler reads [examples/beacons.ceru](../examples/beacons.ceru) from standard input. The `--` separator passes `--check` to Ribuné. For programs with imports, use [file input](examples.en.md).

## Check one input on four routes

Run these commands from the repository root. They run Ribuné on HIR, MIR, SSA and the bytecode VM, in that order. The `run-ir` alias uses the same HIR executor as `run`.

```sh
cerune run src/main.ceru -- --check < examples/beacons.ceru
cerune run-mir src/main.ceru -- --check < examples/beacons.ceru
cerune run-mir src/main.ceru --ssa -- --check < examples/beacons.ceru
cerune run-vm src/main.ceru -- --check < examples/beacons.ceru
```

Each prints `ribune-v1 checked instructions=58`. This is the number of instructions Ribuné counted while checking the input. To run the program that counts lights, follow the [assembly and linking steps](examples.en.md).

On Linux, try leaving the outer comment open. The first `/*` starts at byte offset 10, counting from zero. A line starting with `ribune-v1 error` means Ribuné rejected the input, even when the process exits with status 0.

```sh
printf 'print(1); /* outer /* inner */' | cerune run src/main.ceru -- --check
# ribune-v1 error unterminated-block-comment byte=10
```

## Trace an instruction back to an expression

These commands target x86-64 Linux. Choose fresh output paths.

```sh
mkdir -p target
triple=x86_64-unknown-linux-gnu
cerune observe src/main.ceru --ssa --target "$triple" -o target/ribune.observed
```

| What to inspect | Files under `target/ribune.observed/` |
| --- | --- |
| Loaded modules and the order of transformations | `sources.json` and `manifest.json` |
| Typed expressions and the branches they produce | `program.ceir` and `program.mir.txt` |
| SSA values and their original instructions | `program.ssa.txt` and `program.ssa-map.txt` |
| Instructions after lowering SSA and the corresponding map | `program.ssa-lowered.mir.txt` and `program.ssa-lowered-map.txt` |
| Assembly from the default and SSA routes | `program.origins.s` and `program.ssa.origins.s` |

These locations refer to the compiler source. The [verification guide](verification.en.md) shows how to trace expressions in a program that Ribuné reads.

You can also export individual stages. The last command compares the standalone IR with the observed IR byte for byte.

```sh
cerune emit-sources src/main.ceru -o target/ribune.json
cerune emit-ir src/main.ceru -o target/ribune.ceir
cerune emit-mir src/main.ceru -o target/ribune.mir
cerune emit-mir src/main.ceru --ssa -o target/ribune.ssa-mir
cerune emit-bytecode src/main.ceru -o target/ribune.cebc
cerune emit-lir src/main.ceru --target "$triple" -o target/ribune.lir
cmp target/ribune.ceir target/ribune.observed/program.ceir
```

## Run the generated compiler on Linux

Keep `triple` and the observation directory from above. QBE reads `ribune.ssa`. Cerune writes its own SSA to `ribune.ssa-mir`. We ran all seven variants on Ubuntu with Clang 18 and QBE. Each reported 58 instructions on the valid input and `byte=10` on the malformed one.

```sh
cerune emit-c src/main.ceru --target "$triple" -o target/ribune.c
cerune emit-llvm src/main.ceru --target "$triple" -o target/ribune.ll
cerune emit-qbe src/main.ceru --target "$triple" -o target/ribune.ssa
cerune emit-asm src/main.ceru --target "$triple" -o target/ribune.s
cerune emit-obj src/main.ceru --target "$triple" -o target/ribune.o

mkdir -p target/checks
qbe -t amd64_sysv -o target/checks/via-qbe.s target/ribune.ssa
for input in target/ribune.c target/ribune.ll target/checks/via-qbe.s \
             target/ribune.s target/ribune.o target/ribune.observed/program.origins.s \
             target/ribune.observed/program.ssa.origins.s
do
  exe="target/checks/${input##*/}.out"
  clang-18 --target="$triple" "$input" -lm -o "$exe" || exit 1
  "$exe" --check < examples/beacons.ceru
  printf 'print(1); /* outer /* inner */' | "$exe" --check
done
```

## Build a Windows executable

Use PowerShell with Clang and the MSVC link environment. The application name `ribune` comes from [Cerune.toml](../Cerune.toml). Our build used about 4 GB of storage, including instruction listings and source maps.

```powershell
cerune project build native ribune --manifest Cerune.toml --allow-read . --target x86_64-pc-windows-msvc --linker (Get-Command clang).Source -o target/win
Get-Content examples/beacons.ceru | .\target\win\program.exe --check
```

## Check the WebAssembly output

We used Windows PowerShell, Node.js 26 and WABT 1.0.39. In a fresh PowerShell session, point `$ceruneSrc` at the root of the [Cerune checkout](https://github.com/Cerune-Lang/Cerune/tree/685fd214). It includes the [test host](https://github.com/Cerune-Lang/Cerune/blob/685fd214/tests/support/run_wasm_input.cjs). The host passes standard input and `--check` to Ribuné with file access disabled.

```powershell
cerune emit-wat src/main.ceru -o target/ribune.wat
wat2wasm.cmd target/ribune.wat -o target/ribune.wasm
$env:CERUNE_TEST_WAT_ARGUMENTS='{"values":["--check"]}'
$env:CERUNE_TEST_WAT_FILES_FILE=Join-Path $PWD 'target/files.json'
Set-Content $env:CERUNE_TEST_WAT_FILES_FILE '{"configured":false}' -Encoding ascii
Get-Content examples/beacons.ceru | node "$ceruneSrc/tests/support/run_wasm_input.cjs" target/ribune.wasm
```

## Check input with saved IR and VM images

For this section use a development build that includes [Cerune #649](https://github.com/Cerune-Lang/Cerune/pull/649). Each JSON image includes the executable instructions and the compiler source. At replay time, `--allow-stdin` lets you supply the program to check.

```sh
cerune project build ir ribune --manifest Cerune.toml --allow-read . --include-sources -o target/ribune.ir.json
cerune project build vm ribune --manifest Cerune.toml --allow-read . --include-sources -o target/ribune.vm.json

cerune run-image ir target/ribune.ir.json --allow-stdin -- --check < examples/beacons.ceru
cerune run-image vm target/ribune.vm.json --allow-stdin -- --check < examples/beacons.ceru
```

Both images printed `ribune-v1 checked instructions=58`.
