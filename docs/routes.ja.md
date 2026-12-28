# Ribuné 自身を実行・変換・観測する

[README](../README.md) · [English](routes.en.md)

[Cerune v0.12.0](https://github.com/Cerune-Lang/Cerune/releases/tag/v0.12.0) に渡すのはコンパイラの [src/main.ceru](../src/main.ceru) です。起動した Ribuné に、検査したい [examples/beacons.ceru](../examples/beacons.ceru) を標準入力から渡します。`--` の後の `--check` は Ribuné が受け取ります。複数ファイルを `import` する例は[ファイルから読む手順](examples.ja.md)を参照してください。

## 同じファイルを4経路で検査する

リポジトリのルートで実行します。上から HIR、MIR、SSA、VM の順です。`run-ir` も `run` と同じ HIR を実行します。

```sh
cerune run src/main.ceru -- --check < examples/beacons.ceru
cerune run-mir src/main.ceru -- --check < examples/beacons.ceru
cerune run-mir src/main.ceru --ssa -- --check < examples/beacons.ceru
cerune run-vm src/main.ceru -- --check < examples/beacons.ceru
```

どれも `ribune-v1 checked instructions=58` を表示します。これは Ribuné が入力を調べて数えた命令です。灯りを数えるプログラム自体を実行するときは、[アセンブリを生成してリンクする手順](examples.ja.md)を使います。

Linux では、外側のコメントを閉じ忘れた場合も比べられます。先頭を 0 として、最初の `/*` が始まるバイト位置が 10 です。終了コードが 0 でも、出力が `ribune-v1 error` なら Ribuné は入力を拒否しています。

```sh
printf 'print(1); /* outer /* inner */' | cerune run src/main.ceru -- --check
# ribune-v1 error unterminated-block-comment byte=10
```

## どの式から命令ができたかを追う

以下は Linux x86-64 向けの例です。出力先には新しい名前を使います。

```sh
mkdir -p target
triple=x86_64-unknown-linux-gnu
cerune observe src/main.ceru --ssa --target "$triple" -o target/ribune.observed
```

| 知りたいこと | `target/ribune.observed/` で見るファイル |
| --- | --- |
| 読み込んだモジュールと変換の順番 | `sources.json` と `manifest.json` |
| 名前と型が決まった後の式、そこから作った分岐 | `program.ceir` と `program.mir.txt` |
| SSA で値に付いた番号と元の命令 | `program.ssa.txt` と `program.ssa-map.txt` |
| SSA から戻した命令と対応表 | `program.ssa-lowered.mir.txt` と `program.ssa-lowered-map.txt` |
| 通常の経路と SSA 経由で得た命令 | `program.origins.s` と `program.ssa.origins.s` |

ここでたどるのは Ribuné のソース位置です。Ribuné が読み取ったプログラムの式をたどる方法は[検証ガイド](verification.ja.md)にあります。

個々の段階だけを取り出すこともできます。最後の `cmp` で、単独で生成した IR と観測時の IR がバイト単位で一致するかを調べます。

```sh
cerune emit-sources src/main.ceru -o target/ribune.json
cerune emit-ir src/main.ceru -o target/ribune.ceir
cerune emit-mir src/main.ceru -o target/ribune.mir
cerune emit-mir src/main.ceru --ssa -o target/ribune.ssa-mir
cerune emit-bytecode src/main.ceru -o target/ribune.cebc
cerune emit-lir src/main.ceru --target "$triple" -o target/ribune.lir
cmp target/ribune.ceir target/ribune.observed/program.ceir
```

## 生成したコンパイラを Linux で動かす

上の `triple` と観測結果を使います。QBE の入力は `ribune.ssa`、Cerune の SSA は `ribune.ssa-mir` です。Ubuntu の Clang 18 と QBE で次の7通りを確認しました。どの実行ファイルも成功例で 58 命令、失敗例で `byte=10` を返します。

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

## Windows で実行ファイルを作る

PowerShell で Clang と MSVC のリンク環境を使います。アプリ名 `ribune` は [Cerune.toml](../Cerune.toml) で登録した名前です。観測用に命令や位置の対応表も保存するので、このビルドでは約 4 GB の空き容量を使いました。

```powershell
cerune project build native ribune --manifest Cerune.toml --allow-read . --target x86_64-pc-windows-msvc --linker (Get-Command clang).Source -o target/win
Get-Content examples/beacons.ceru | .\target\win\program.exe --check
```

## WebAssembly で照合する

Windows の PowerShell、Node.js 26、WABT 1.0.39 で確認しました。新しい PowerShell セッションで `$ceruneSrc` に [Cerune のソース](https://github.com/Cerune-Lang/Cerune/tree/685fd214)のルートを指定します。テスト用ホストはそこにある [run_wasm_input.cjs](https://github.com/Cerune-Lang/Cerune/blob/685fd214/tests/support/run_wasm_input.cjs) です。設定で標準入力と `--check` を渡し、ファイル接続は無効にします。

```powershell
cerune emit-wat src/main.ceru -o target/ribune.wat
wat2wasm.cmd target/ribune.wat -o target/ribune.wasm
$env:CERUNE_TEST_WAT_ARGUMENTS='{"values":["--check"]}'
$env:CERUNE_TEST_WAT_FILES_FILE=Join-Path $PWD 'target/files.json'
Set-Content $env:CERUNE_TEST_WAT_FILES_FILE '{"configured":false}' -Encoding ascii
Get-Content examples/beacons.ceru | node "$ceruneSrc/tests/support/run_wasm_input.cjs" target/ribune.wasm
```

## 保存した IR と VM で検査する

この節では [Cerune #649](https://github.com/Cerune-Lang/Cerune/pull/649) を含む開発版を使います。`project build` が作る JSON には実行用の命令と Ribuné のソースが入ります。保存時に読み込んだのはコンパイラで、検査する入力は再生時に `--allow-stdin` で渡せます。

```sh
cerune project build ir ribune --manifest Cerune.toml --allow-read . --include-sources -o target/ribune.ir.json
cerune project build vm ribune --manifest Cerune.toml --allow-read . --include-sources -o target/ribune.vm.json

cerune run-image ir target/ribune.ir.json --allow-stdin -- --check < examples/beacons.ceru
cerune run-image vm target/ribune.vm.json --allow-stdin -- --check < examples/beacons.ceru
```

両方で `ribune-v1 checked instructions=58` を確認しました。
