# Ribuné の検証

[Ribuné](../README.md) · [English](verification.en.md)

同じソースを異なる方法でコンパイルし、生成した命令と、その命令を実行したときの出力を比べます。検査の途中で止まったときは、[元の式の位置](#ソース位置をたどる)や[命令ごとの機械語](#機械語から元の式をたどる)から違いを調べます。

## 検証の流れ

[Windows と Linux の CI](../.github/workflows/native.yml) は次の順で Cerune プログラムと Clang を起動します。

| 担当 | 検査すること |
| --- | --- |
| [パーサーのテスト](../tests/parser.ceru) | `cerune project test --manifest Cerune.toml --tests Cerune.test.toml --allow-read .` で命令数・位置・エラーを4経路で照合。[出力行から入力を探す](#出力行から入力を探す) |
| [実行先の登録](../tests/configure.ceru) | 生成と実行に必要なコマンド、作業場所、時間と出力量の上限を指定 |
| [命令の比較](../tests/compile.ceru) | Cerune v0.11.0 と v0.12.0 から作った2つの Native 版 Ribuné と、v0.11.0 の HIR・MIR・SSA・VM に同じ入力を渡します。83本のアセンブリ全文、179例の拒否理由と位置、既存ファイルへの上書き拒否を確認します。 |
| Clang | Native 版 Ribuné が出力した命令を組み立ててリンク。今後の Cerune 製ツールと比較する基準 |
| [実行の比較](../tests/execute.ceru) | 82本の実行ファイルを起動。Rust 版 Cerune の通常実行と期待値の両方に対し、出力・終了状態・停止理由・位置を照合 |

CI は毎回新しいフォルダを使います。1回の起動で登録できる実行先は参照用の Cerune を含めて64件です。正常終了を確認した結果を `completed.txt` に保存し、停止を確認した結果と合わせて `verified.txt` を作ります。各段階で次のファイルができたことを確認してから先へ進みます。

| 記録 | 読み方 |
| --- | --- |
| `stage1/compiled.txt` | 命令と診断の比較がすべて通ると作成します。途中で止まったら、直前のログで入力名と実行経路を確認できます。 |
| `stage1/verified.txt` | [試験一覧](../tests/cases.ceru)の各プログラムについて、終了コードと実際の出力を1行に記録します。異常終了の例には Cerune と Ribuné の診断も載ります。 |

例えば `bytechain` の式は `255 + 1 - 1u8` です。末尾の `u8` で最初の加算の型も決まります。記録を見ると、先に出力した `10\n` が残り、両方とも `255 + 1`（`bytes=16..21`）で止まったことが分かります。

2つの Native 版に `--check` で直接渡す入力には、型の値や `match` 式を入れ子にした例があります。24段ではそれぞれ50命令、196命令を生成します。25段では `expression-depth` で停止し、型の値は171バイト目、`match` 式は415バイト目を指します（先頭は0）。Cerune v0.11.0 自身がソースを読むときの区切り記号の上限は16段です。

条件付きの枝 `E::A{} if … => true` の条件にも `match` を書けます。試験では15段で244命令になります。24段では命令数が256を超えるため796バイト目、25段では内側の式を読む時点で深さが上限を超えるため463バイト目を報告します。

ここでは終了理由まで確認します。[入力を作る試験](../tests/compile.ceru)で、24段の入力は967バイトです。Windows の第1世代で終了コード `0xc00000fd` が返った場合は、Ribuné が診断を出す前に物理スタックを使い切っています。[式の読取り](../src/expr.ceru)では、関数呼出しや値の組み立てを扱った後、名前を参照する場合だけ `reference` を呼びます。これにより、内側の式を読み進める間、外側の各段に名前検索用の一時変数を置く必要がなくなります。

### 出力行から入力を探す

[テスト設定](../Cerune.test.toml)の `[tests.parser.expect]` に、`parser` の期待出力96行を `stdout` として記載しています。Cerune v0.11.0 と v0.12.0 の両方で読めるよう、最終行を含む各行を LF で終えた複数行文字列を使います。

開発版 Cerune の `project test` は、最初に違いが出た出力行を1から数えて示します。下の表で [`tests/parser.ceru`](../tests/parser.ceru) の入力を探します。例えば `line 65` は `vars` のループの2周目で、`_a2` に再代入できるかを示す `binding.mutable` の期待値は `false` です。

| 出力行 | 確認する入力 |
| --- | --- |
| 1–11 | [`byte_comparisons`](../tests/parser.ceru#L4-L19)、[`array_repeat`、関数名と呼出し](../tests/parser.ceru#L55-L68) |
| 12–37 | [`choice` と `pair` を使った `match` 式と `u8` の計算・比較](../tests/parser.ceru#L69-L96) |
| 38–46 | [`i64` の最小値と括弧の深さ](../tests/parser.ceru#L97-L109) |
| 47–55 | [`main` の宣言と `return`](../tests/parser.ceru#L110-L122) |
| 56–66 | [`print(15+5-3)` の命令数と位置、`vars` の命令数と変数 `let`・`_a2`](../tests/parser.ceru#L123-L134) |
| 67–72 | [式やセミコロンの欠落、数値の範囲、未定義の名前](../tests/parser.ceru#L135-L141) |
| 73–83 | [関数呼出しと括弧の入れ子、再帰、3つの `n` の格納先](../tests/parser.ceru#L142-L156) |
| 84–90 | [`if` の深さ、ループ外の `break`、型の誤り、`return` の欠落](../tests/parser.ceru#L157-L166) |
| 91–95 | [コメントの入れ子や閉じ忘れ](../tests/parser.ceru#L168-L176) |
| 96 | [`scalar_constants` の定数宣言と参照](../tests/parser.ceru#L26-L52) |

### 関数をまとめて読むときの順番と時間

[パーサー](../src/parser.ceru)は、ファイルごとに関数の件数が分かると、名前や引数を登録する配列に必要な分を最大128件まで予約します。次に、登録した件数だけ関数本体の置き場所を用意します。どちらにも `array_try_push` で末尾に追加するため、1件増えるたびに以前の要素を新しい配列に写す手間が省けます。

試験の `headers` は入口の126関数と `tail.ceru` の2関数で256命令になります。最後の2関数の名前が元のファイルのどこにあるかを生成したアセンブリで確認します。入口にもう1関数足すと、`tail.ceru` の `/*港*/` 直後の `pub` が129件目の宣言になります。全経路が `instruction-limit byte=29 source=tail.ceru` を返すことを調べます。この2件はコンパイルまで比較し、実行試験には従来の82本を使います。

[解析時間の測定](../tests/parse_time.ceru)には、`std:time` が使える Cerune v0.12.0 を用意します。関数の数を変えて `parser::parse` を各1回予行し、5回ずつ計測します。最初のコマンドは実際の経過時間を測ります。次のコマンドは40個の固定時刻を再生して、時計を読む順番を確認します。

```sh
cerune run-vm tests/parse_time.ceru --file-root src
cerune run-vm tests/parse_time.ceru --file-root src --clock-samples-ns "0,1,1,3,3,6,6,10,10,15,15,21,21,28,28,36,36,45,45,55,55,66,66,78,78,91,91,105,105,120,120,136,136,153,153,171,171,190,190,210"
```

各組の1行目は関数の数、入力バイト数、命令数です。2行目は5回分の経過時間（ナノ秒）で、固定時刻なら1から20まで順に並びます。8関数の入力にはこのプロジェクトの数値や文字を扱うコードを使い、32・64関数では短い関数を追加します。128関数の入力には引数を返す短い関数だけを使います。入力の用意と結果の検査は計時の外で行います。

### 第1世代を作ったソースと実行ファイルを確かめる

[検証計画](../Cerune.release.toml)はパーサーの試験、反復、ループ外の `break`、標準入力からの `import` を4経路ずつ実行します。最後にビルドした実行ファイルにも反復の例を渡し、13命令と報告することを確かめます。[Linux でのビルド](examples.ja.md#linux-でのビルドと実行)で作った `target/stage1` を使い、記録の保存先に新しいファイル名を指定します。

```sh
target=x86_64-unknown-linux-gnu
cerune project release verify --manifest Cerune.toml --tests Cerune.test.toml --release Cerune.release.toml --target "$target" --allow-read . --build target/stage1 --receipt target/stage1-verification.json
```

CI では [v0.11.0](https://github.com/Cerune-Lang/Cerune/releases/tag/v0.11.0)と[v0.12.0](https://github.com/Cerune-Lang/Cerune/releases/tag/v0.12.0)から、同じ Ribuné のソースをそれぞれビルドします。どちらも第1世代です。

| CI の成果物 | 読み方 |
| --- | --- |
| `stage1-…-cerune-…` | 配布キットの版と SHA-256、Ribuné のコミットを名前に含みます。 |
| `distribution-…` | v0.12.0 での梱包・展開後の検証記録です。生成した `tar.gz` は CI の作業中だけ使います。 |
| `compiler-inputs-…` | 両方の `project check --sources --json` を収録します。`sources.ribune.files` の名前と SHA-256 を比べると、どの入力が変わったか分かります。 |

各検証記録の `candidate` には、入力一式の `source_sha256`、実行ファイルの `sha256`、実行結果の `observed` が入ります。入力にはコンパイラ同梱の標準モジュールも含まれます。例えばv0.12.0では `std:string` が更新され、`std:option` も読み込むため、Ribuné の各ファイルが一致しても入力全体のハッシュ値が変わります。

Windows で同じコンパイラを使って2回ビルドしたところ、PE ヘッダーの `TimeDateStamp` だけが変わりました。実行ファイルを照合するときは、そのビルドの検証記録にある `sha256` を使います。コンパイラの動作は、同じ入力から生成したアセンブリと診断で比べます。

### 展開したコンパイラを動かす

Windows と Linux の CI では、Cerune v0.12.0 で作った第1世代を梱包・展開し、`--check` をもう一度実行します。配布版 v0.11.0 は大きな生成記録の梱包に対応する前の版です。[Cerune #600](https://github.com/Cerune-Lang/Cerune/issues/600) の確認には v0.12.0 を使います。

```sh
cerune project release package --receipt target/stage1-verification.json --build target/stage1 --archive target/ribune.tar.gz --json
```

上の例で v0.12.0 を使ってビルドと検証を済ませ、新しいアーカイブ名を指定します。`candidate.sha256` と `extracted.executable_sha256` が一致し、`extracted.observed.stdout` に `ribune-v1 checked instructions=13` が記録されます。CI は圧縮・展開に使う作業領域を解放してから、v0.11.0 でのビルドに進みます。

## ソース位置をたどる

| 場所 | 確認すること |
| --- | --- |
| [読取り](../src/parser.ceru) | [型とフィールド](../src/products.ceru)、[関数名と引数](../src/functions.ceru)を先に読み、[宣言・再代入・表示・戻り](../src/statement.ceru)や[列挙型のパターン](../src/patterns.ceru)、分岐、反復を解析。[式](../src/expr.ceru)では算術、大小比較、等値比較、論理積、論理和の順に優先。空白、`//` と `/* ... */` のコメントを読み飛ばし、元の UTF-8 バイト位置を記録 |
| [命令選択](../src/x64.ceru) | `program.s` の `# rb 1 bytes=40..46` は港の例の `15 + 5`。直後の `addq` で加算し、`jo` で桁あふれを検出 |
| [入口と終了](../src/entry.ceru) | 実行時にスタックを確保し、終了コードを返す。Windows では出力の LF を保つ |
| [文字列の連結](../src/heap.ceru) | 入力をバイト数どおりにコピーし、変数や式から参照できる文字列を残す |
| [表示](../src/runtime.ceru) | 整数は10進表記、真偽値は `true` または `false`、文字列は UTF-8 で表示。Windows の `_write` と Linux の `write` で短い書込みの残りを送る |

[桁あふれの例](../examples/overflow.ceru)は `7` を表示し、標準エラーに `ribune-v1 integer-overflow bytes=16..39` を書いて終了コード1で止まります。位置は先頭を0として、末尾のバイトを含まない範囲です。

## 機械語から元の式をたどる

[機械語の試験](../Cerune.bytes.toml)は [Sashimi](https://github.com/Cerune-Lang/Sashimi/tree/3da39eb3fc94be818f973e0bfa50d7482f1a1fa7) と [Symnexa](https://github.com/Cerune-Lang/Symnexa/tree/8815585fb10ef1ca5f86157c80e7dbe21a3ba0ec) の Cerune 製ライブラリを使います。位置を示すラベルは命令数から除きます。

| 試験 | 港 | 変数13個 | 関数呼出し | 灯り | 水門 | 信号灯 | 合計 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 照合する命令数 | 7 | 52 | 32 | 48 | 63 | 64 | 266 |
| 1バイトずつ変えた回数 | 87 | 429 | 305 | 403 | 392 | 468 | 2,084 |

CI の `instruction-offsets-…` に保存した表で、同じ式を2つのOS向けにコンパイルした結果を比べてみましょう。

```text
対象       ソースの範囲   式        main からの位置   桁あふれ時の移動先
Linux       40..46       15 + 5         14                105
Windows     40..46       15 + 5         54                145
```

ソース位置は UTF-8 のバイト数で数えます。Windows では式の前に出力の改行変換を切る命令が入り、この例では機械語の位置が40バイト後ろにずれます。移動先の欄は、関数呼出しなら呼出し先、表示なら出力関数、値の読書きなら0です。

この式を指すアセンブリの注記は `# rb 1 bytes=40..46` で、次の行は `.Lrb1:` です。[注記の検査](../tests/annotations.ceru)では、組み立てる前にソースを読み直し、命令番号、式の範囲、ラベルを順に照合します。上の6例に `byteat` と `byteops` を加えた8例で、同じ番地を指すラベルも含めて入口の362命令を調べます。これで、機械語が同じでも注記だけがずれた箇所を特定できます。

1. [検査用のコピー](../tests/compile.ceru) の末尾に、Clang が計算する命令と移動先の位置を付けます。両OSで同じ手順で取り出せるよう、このコピーは ELF の `.text` として読みます。実行ファイルには元のアセンブリを使います。
2. [照合プログラム](../tests/bytes.ceru) が元の式を読み、Symnexa でジャンプや呼出しの直後から飛び先までの距離を求めます。短い分岐では符号付き8ビットに収まることを確認します。Sashimi は成否の判定や失敗時の分岐も含め、命令全体の機械語を作ります。
3. 266命令に対応する機械語を、先頭から末尾まで1バイトずつ変えます。各命令の終わりを次のラベルと照合し、2,084回の変更をすべて検出すると `bytes-ok.txt` に位置と件数を保存します。変数の保存先が `rsp+120` から `rsp+128` に移ると、変位が1バイトから4バイトに変わるところも調べます。

たとえば[信号灯の例](../examples/signals.ceru)の `306..315` にある表示文は、Windows 版では位置267から位置602の出力関数を呼び出します。戻ったら `eax` を調べ、失敗したら位置527へ飛びます。表の `failure` 欄がこの飛び先です。利用者が書いた関数から戻ったときには `edx` を調べます。

[算術の例](../tests/compile.ceru) `byteops` では、剰余を含む7か所の機械語を Linux は ELF、Windows は COFF から読みます。計161バイトを1か所ずつ変え、検出した数を `arithmetic-ok.txt` に記録します。たとえば `n/2` はソースの `47..50`、`n%10` は `58..62` にあります。次の表は `main` からのバイト数です。範囲の末尾は次の命令の先頭です。

| 対象 | 式と機械語の範囲 | 桁あふれ時の移動先 | 除数が 0 のときの移動先 |
| --- | ---: | ---: | ---: |
| Linux | `n/2` · `184..233` | 1013 | 944 |
| Linux | `n%10` · `263..298` | — | 1152 |
| Windows | `n/2` · `232..281` | 1061 | 992 |
| Windows | `n%10` · `311..346` | — | 1200 |

最小の `i64` を −1 で割ると、商は `i64` の範囲を超え、余りは 0 になります。Ribuné は `/` と `%` のどちらでも `cmpq $-1, %r10` で除数を調べます。照合プログラムは Sashimi の `CmpImm8To64` で −1 を1バイトの即値として表し、Clang が出力した4バイトの命令と比べます。

`%` は先に `xorl %edx, %edx` で `rdx` を 0 にします。除数が −1 なら `movq %rdx, %rax` に直接飛び、0 を結果として返します。照合プログラムは `Xor32` と `Mov64` でこの2命令を再現し、分岐先が `movq` の先頭を指すことも確かめます。`divmin`、`divzero`、`remzero` では桁あふれ、除数 0 の除算と剰余について、停止理由、式の位置、停止までの出力を照合します。

[手紙の例](../examples/letters.ceru)では、実行ファイルを作る Object から文字列データも読みます。7個の文字列について、長さ、本文、表示用の改行の計92バイトを一つずつ変えて検出します。`text-ok.txt` には各文字列の開始位置と長さ、変更の検出数が残ります。

`i64(text[index])` では、まず rax の添字を r10 が指すバイト数と比較します。範囲内なら先頭8バイトの長さを飛ばして本文を1バイト読み、範囲外なら −1 を入れます。次の符号なし比較で 255 を超えたら変換失敗の処理に移ります。

[照合プログラム](../tests/bytes.ceru)は Sashimi の `CmpLoad64`、`MovzxIndexed8To64`、`MovImm32To64`、`CmpRaxImm32` でこの4命令を組み立てます。読取り、バイトへの変換、整数への拡張が始まる位置と、失敗時の飛び先も調べます。`text-ok.txt` の `access` は機械語41バイト、`access-table` は位置表40バイトを1バイトずつ変えたときの検出数です。位置表では1命令につき1行、計3行に続けて、拡張後の次の命令の位置まで確認します。

この検査は v0.12.0 で実行します。`std:bytes::read_le` で命令の位置、移動先、失敗時の移動先を各4バイトずつ読みます。3番目は関数呼出しや表示の失敗、または除算や剰余で除数が 0のときの移動先です。使わない行には 0 が入ります。[CI](../.github/workflows/native.yml) は上記コミットから `target/Sashimi` と `target/Symnexa` に設定と Cerune ソースを取得します。[Cerune.lock](../Cerune.lock) はソースの改行も含めて SHA-256 を照合します。手元で展開するときも、`git -c core.autocrlf=false archive` などで Git に記録された LF を保ってください。OS ごとの入出力は実行結果で確かめます。

## セルフホストに向けた検証

[コンパイル試験](../tests/compile.ceru)では、Ribuné 自身の次の8モジュールを読み込みます。

| ソース | 再コンパイルする関数 |
| --- | ---: |
| [`ascii.ceru`](../src/ascii.ceru) | 2 |
| [`entry.ceru`](../src/entry.ceru) | 2 |
| [`ir.ceru`](../src/ir.ceru) | 2 |
| [`layout.ceru`](../src/layout.ceru) | 3 |
| [`lex.ceru`](../src/lex.ceru) | 3 |
| [`operator.ceru`](../src/operator.ceru) | 2 |
| [`runtime.ceru`](../src/runtime.ceru) | 4 |
| [`width.ceru`](../src/width.ceru) | 3 |

- 自身の8モジュールにある21関数、`Frame` 型、`Instruction` 型、`Effect` 型と命令を表す6つの `enum` を再コンパイルできます。機械語と Object の生成は [Sashimi](https://github.com/Cerune-Lang/Sashimi)、リンクは [Symnexa](https://github.com/Cerune-Lang/Symnexa) の Cerune 実装で担う計画です。現在、上の照合には両ライブラリの Cerune 版を使い、実行ファイルの組立てとリンクには Clang を使います。
- [Ouroboros](https://github.com/Cerune-Lang/Cerune/issues/249) では世代管理、生成履歴、起動回数や時間の上限、比較経路の選択を扱います。
