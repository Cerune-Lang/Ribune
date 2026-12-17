# Ribuné

[English](README.en.md)

Cerune で書いたコンパイラで、Cerune のソースを x86-64 の実行ファイルにする実験です。目標は、Ribuné が自分自身のソースを読み、次の Ribuné をビルドできることです。リポジトリとコマンドには `ribune` を使います。

[Ouroboros](https://github.com/Cerune-Lang/Cerune/issues/249) では、どのコンパイラがどの世代を作ったかを記録し、複数の経路で結果を照合します。Ribuné が作る Native 版は、その検証に使えるコンパイラの一つを目指します。

## いま動く例

[港の例](examples/harbour.ceru)では、船が15隻いる港に5隻が入り、3隻が出ます。2行目では、入港数と出港数の差を負の数で表示します。

```cerune
print(15 + 5 - 3);
print(9 - 12);
```

```text
Rust 版 Cerune v0.11.0 ── project build native ──▶ Ribuné（第1世代）
                                                     │
input.ceru ──▶ 式と文を読む ──▶ x86-64 命令を選ぶ ──▶ program.s
                                                     │ Clang で組立て・リンク
                                                     ▼
                                                実行結果 17, -3
```

最初のビルドには Rust 版 Cerune の配布版または開発版を使います。生成した Ribuné が式の読取りから命令の選択までを行います。自分自身のソースをコンパイルする第2世代の検証は今後の課題です。

## 動かす

x86-64 の Windows（MSVC のリンク環境）または Linux（GNU）で、[Cerune v0.11.0](https://github.com/Cerune-Lang/Cerune/releases/tag/v0.11.0) と Clang を用意します。以下は Linux の例です。毎回新しい作業フォルダを指定します。

```sh
target=x86_64-unknown-linux-gnu
mkdir -p target/input
cp examples/harbour.ceru target/input/input.ceru
cerune project build native ribune --manifest Cerune.toml --allow-read . --target "$target" --linker "$(command -v clang)" -o target/stage1
target/stage1/program --cerune-runtime-v1 --file-root target/input -- "$target"
# ribune-v1 ok を確認してから次へ
clang --target="$target" target/input/program.s -o target/harbour
target/harbour
```

Windows は `x86_64-pc-windows-msvc` を指定します。生成したコンパイラは `target/stage1/program.exe` です。ターゲットの後に入力名と出力名を指定できます。既定は `input.ceru` と `program.s` です。

## コピーした値はいつ変わるか

[船の出入りを記録する例](examples/ships.ceru)では、入港した時点の船の数を `snapshot` に残します。上の手順の入力を `examples/ships.ceru` に替えると、現在の数、入港直後の数、初期値、入港直後からの増減の順に `17`、`20`、`15`、`-3` が出ます。

```cerune
let initial: i64 = 15;
let mut ships: = initial;
arrivals: infer = 5;
ships = ships + arrivals;
snapshot: = ships;
ships = ships - 3;
```

`:` で名前を宣言します。先頭の `let` は任意です。型は `i64`、`infer`、型名の省略に対応します。再代入できるのは `mut` を付けた名前です。右辺を最後まで計算してから値を書き込みます。

```text
                         初期化    入港    記録    出港
rsp+32   initial             15      15      15      15
rsp+40   ships               15      20      20      17
rsp+48   arrivals             5       5       5       5
rsp+56   snapshot             –       –      20      20
```

`program.s` の `# rb local=1 name-bytes=95..100 rsp+40` は、LF 改行の例で `ships` と書いた位置と、その値の保存先です。呼出し用にスタックの先頭32バイトを確保し、宣言順に8バイトずつ使います。各 `movq` の直前にある `# rb` から、値を読み書きした式や文をたどれます。

## 検証の流れ

[Windows と Linux の CI](.github/workflows/native.yml) は次の順で Cerune プログラムと Clang を起動します。

| 担当 | 検査すること |
| --- | --- |
| [パーサーのテスト](tests/parser.ceru) | `cerune project test --manifest Cerune.toml --tests Cerune.test.toml --allow-read .` で命令数・位置・エラーを4経路で照合 |
| [実行先の登録](tests/configure.ceru) | 生成と実行に必要なコマンド、作業場所、時間と出力量の上限を指定 |
| [命令の比較](tests/compile.ceru) | Native・HIR・MIR・SSA・VM で **Ribuné 自身**を動かす。同一ターゲットで出力したアセンブリの全文、誤った入力13例、上書き拒否を確認 |
| Clang | Native 版 Ribuné が出力した命令を組み立ててリンク。今後の Cerune 製ツールと比較する基準 |
| [実行の比較](tests/execute.ceru) | 7本の実行ファイルを起動。Rust 版 Cerune の通常実行と期待値の両方に対し、出力・終了状態・停止理由・位置を照合 |

全項目に合格すると `stage1/verified.txt` を作ります。CI は毎回新しいフォルダを使い、このファイルが欠けたら失敗します。

## ソース位置をたどる

| 場所 | 確認すること |
| --- | --- |
| [読取り](src/parser.ceru) | 変数の宣言・再代入、`print`、10進整数、左から順に計算する `+` と `-`。空白と `//` コメントを読み飛ばし、元の UTF-8 バイト位置を記録 |
| [命令選択](src/x64.ceru) | `program.s` の `# rb 1 bytes=40..46` は港の例の `15 + 5`。直後の `addq` で加算し、`jo` で桁あふれを検出 |
| [表示](src/runtime.ceru) | 符号付き64ビット整数を10進表記に変換。Windows の `_write` と Linux の `write` で短い書込みの残りを送る |

[桁あふれの例](examples/overflow.ceru)は `7` を表示し、標準エラーに `ribune-v1 integer-overflow bytes=16..39` を書いて終了コード1で止まります。位置は先頭を0として、末尾のバイトを含まない範囲です。

## 機械語から元の式をたどる

[検証用プロジェクト](Cerune.bytes.toml) では、港の例の7命令と、変数13個を使う試験の52命令を [Sashimi](https://github.com/Cerune-Lang/Sashimi/tree/c057d38b941e9774f097c12b8ac544ef24777194) と [Symnexa](https://github.com/Cerune-Lang/Symnexa/tree/05762cedfa37a1c550d732c2ab67402fcac12676) の Cerune 製ライブラリで照合します。CI の `instruction-offsets-…` にある表から、同じ式を2つのOS向けにコンパイルした結果を見てみましょう。

```text
対象       ソースの範囲   式        main からの位置   桁あふれ時の移動先
Linux       40..46       15 + 5         14                105
Windows     40..46       15 + 5         54                145
```

ソース位置は UTF-8 のバイト数で数えます。Windows では式の前に出力の改行変換を切る命令が入り、この例では機械語の位置が40バイト後ろにずれます。移動先の欄は、表示なら出力関数、値の読書きなら0です。

1. [検査用のコピー](tests/compile.ceru) の末尾に、Clang が計算する命令と移動先の位置を付けます。両OSで同じ手順で取り出せるよう、このコピーは ELF の `.text` として読みます。実行ファイルには元のアセンブリを使います。
2. [照合プログラム](tests/bytes.ceru) が元の式を読み、Sashimi で即値、変数の読書き、加減算の機械語を作り、Symnexa で分岐と呼出しの変位を計算します。短い分岐は符号付き8ビットに収まることも調べます。
3. 59命令を一つずつ選び、コピーの1バイトを変更します。変数の保存先は `rsp+120` と `rsp+128` で変位が1バイトから4バイトに切り替わるところも調べます。すべての変更を検出したときだけ `bytes-ok.txt` に表を保存します。

この検査だけが両ライブラリを使います。[CI](.github/workflows/native.yml) は上記コミットから `target/Sashimi` と `target/Symnexa` に設定と Cerune ソースを取得します。[Cerune.lock](Cerune.lock) はソースの改行も含めて SHA-256 を照合します。手元で展開するときも、`git -c core.autocrlf=false archive` などで Git に記録された LF を保ってください。OS ごとの入出力は実行結果で確かめます。

## 初版の範囲と次の段階

- 読込みは `input.ceru`（UTF-8、16 KiB まで）、出力は新規の `program.s`（128 KiB まで）。整数リテラルは 0〜9223372036854775807。各オペランドの読込みと各文の最後の保存または表示をそれぞれ1命令と数え、最大256命令です。名前はASCII の英字または `_` で始まり、2文字目からは数字も使えます。
- 入力の誤りは `ribune-v1 error` と理由、該当するバイト位置で返します。コンパイラが結果を返したときの終了コードは成功・入力エラーともに0です。呼出し元は新しい作業フォルダで `ribune-v1 ok` と出力ファイルの両方を確認します。
- 次は関数、分岐、反復を順に追加し、Ribuné 内の小さな関数から再コンパイルを試します。機械語と Object の生成は [Sashimi](https://github.com/Cerune-Lang/Sashimi)、リンクは [Symnexa](https://github.com/Cerune-Lang/Symnexa) の Cerune 実装で担う計画です。現在、上の照合には両ライブラリの Cerune 版を使い、実行ファイルの組立てとリンクには Clang を使います。
- Ouroboros では世代管理、生成履歴、起動回数や時間の上限、比較経路の選択を扱います。

## ライセンス

[MIT](LICENSE-MIT) または [Apache-2.0](LICENSE-APACHE) を選べます。
