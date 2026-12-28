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
Cerune v0.11.0 ──▶ Ribuné A ──┐
                               ├─ 同じ input.ceru から作った program.s を照合
Cerune v0.12.0 ──▶ Ribuné B ──┘
                               ↓
                         Clang で組立て・リンク
                               ↓
                          実行結果 17, -3
```

手元ではどちらか一方の Cerune で `project build native` を実行すると、第1世代の Ribuné を作れます。CI は両方を作り、Ribuné が式を読んで選んだ命令を照合します。第1世代が自身のソースから第2世代を作るのは今後の課題です。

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

## 同じ名前の関数を使い分ける

[station.ceru](examples/station.ceru) から [tide.ceru](examples/tide.ceru) と [tower.ceru](examples/tower.ceru) を読み込みます。3つのファイルがそれぞれ `level` を定義しています。

```text
1 station.ceru ── tide ──▶ 2 tide.ceru
     │                         ▲
     └─ tower ─▶ 3 tower.ceru ─┘ pub import … as sea
```

| 呼出し | 計算 | 出力 |
| --- | --- | ---: |
| `tide::level(4)` | 潮位を2倍にする | 8 |
| `tower::level(4)` | 潮位に塔の高さ3を加える | 11 |
| `tower::sea::level(2)` | 公開した別名 `sea` から同じ潮位の関数を呼ぶ | 4 |
| `level(4)` | 入口の関数が引数をそのまま返す | 4 |

上の Linux の手順で作った Ribuné を使います。`ribune-v1 ok` が出たら Clang に進みます。

```sh
mkdir target/station-src
cp examples/station.ceru examples/tide.ceru examples/tower.ceru target/station-src/
target/stage1/program --cerune-runtime-v1 --file-root target/station-src -- "$target" station.ceru station.s
clang --target="$target" target/station-src/station.s -o target/station
target/station
```

`station.s` の `# rb import` に読込み元の番号、UTF-8 のバイト位置、別名と参照先が残ります。`tide` と `sea` はどちらもファイル2です。命令の `bytes` は定義元のファイルの先頭を0として数えます。例えば [停止する例](tests/compile.ceru) の `bytes=51..54 file=2 source=hazard.ceru` は、2番目に読んだファイルの `8/n` を指します。

- ファイルの冒頭に `import "tide.ceru" as tide;` と書きます。ほかのファイルへ公開する関数は `pub fn`、型は `pub type` または `pub enum` と書きます。別名を次のファイルからも使うときは `pub import` と書きます。
- 読み込む側と同じ `--file-root` 直下にファイルを置きます。読み込める名前は半角英数字・`_`・`-` に `.ceru` を付けたものです。ファイル名は同じ綴りを使ってください。入口から順にたどり、同じ名前は一度だけ読みます。
- 入口を含めて128ファイル、合計16 KiBまでです。循環する import や、読み込んだファイルにあるトップレベルの文は、その位置で診断します。標準入力の `--check` は単一ファイル用で、`import` の位置に `import-needs-file` を返します。

## アセンブリを作る前に調べる

`--check` は標準入力から UTF-8 のソースを読み、名前、型、分岐先を調べます。上の手順で作った実行ファイルに、ファイルへのアクセス権を渡さずに試せます。

```sh
target/stage1/program --check < examples/beacons.ceru
# ribune-v1 checked instructions=58
```

58は分岐先のラベル10個を含む内部命令数です。表示する値やアセンブリのサイズは通常の生成・実行で確認します。入力の上限は CR と LF を含む16 KiB です。改行を含めて上限ちょうどのときは次の読取りで EOF を確かめます。入力の読取りに失敗すると Cerune の入力診断で停止します。構文や型の誤りはファイル入力と同じ `ribune-v1 error` と位置で返します。

[コメントの読み方](src/lex.ceru)は [Cerune v0.12.0 の規則](https://github.com/Cerune-Lang/Cerune/pull/589) に合わせています。`//` は行末まで、`/* ... */` は対応する `*/` まで読み飛ばします。[ループの試験](Cerune.test.toml)では、コメントに書いた `}` や入れ子の `/* // */` を読み飛ばし、元の13命令を保ちます。

```cerune
print(1); /* outer /* inner */
```

この例では外側が閉じていません。`--check` は `ribune-v1 error unterminated-block-comment byte=10` を返します。位置は入力の先頭を0とする UTF-8 のバイト数です。

### 保存した Ribuné で同じファイルを調べる

[Cerune #649](https://github.com/Cerune-Lang/Cerune/pull/649) を含む開発版では、Ribuné を IR と VM のバイトコードで保存できます。リポジトリの先頭で、出力先に新しいファイル名を指定します。各 JSON には Ribuné 自身のソースも入ります。

```sh
mkdir -p target
cerune project build ir ribune --manifest Cerune.toml --allow-read . --include-sources -o target/ribune.ir.json
cerune project build vm ribune --manifest Cerune.toml --allow-read . --include-sources -o target/ribune.vm.json

cerune run-image ir target/ribune.ir.json --allow-stdin -- --check < examples/beacons.ceru
cerune run-image vm target/ribune.vm.json --allow-stdin -- --check < examples/beacons.ceru
```

どちらも上の実行ファイルと同じ `ribune-v1 checked instructions=58` を返します。`--allow-stdin` で検査対象を標準入力から読み取れるようにし、`--` の後の `--check` を Ribuné に渡します。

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

`:` で名前を宣言します。先頭の `let` は任意です。型は `i64`、`u8`、`bool`、`string`、`[u8]` や名前付きの型で指定できます。型を推論する場合は `infer` と書くか、型名を省略します。再代入できるのは `mut` を付けた名前です。右辺を最後まで計算してから値を書き込みます。

```text
                         初期化    入港    記録    出港
rsp+32   initial             15      15      15      15
rsp+40   ships               15      20      20      17
rsp+48   arrivals             5       5       5       5
rsp+56   snapshot             –       –      20      20
```

`program.s` の `# rb local=1 name-bytes=95..100 rsp+40` は、LF 改行の例で `ships` と書いた位置と、その値の保存先です。呼出し用にスタックの先頭32バイトを確保し、`i64`、`u8`、`bool`、文字列やバイト配列の先頭アドレスはそれぞれ8バイトを使います。各 `movq` の直前にある `# rb` から、値を読み書きした式や文をたどれます。

## 手紙の件名は何バイト？

[手紙の例](examples/letters.ceru)では、件名を保存してから別の文字列を代入します。保存した値を関数から取り出すと、元の7バイトが残っています。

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
先頭アドレス → [長さ 7 を8バイトで記録] [E6 B8 AF  00  41  0D  0A] [0A]
                                         港      NUL  A   CR  LF   表示用の改行
```

[文字列の読取り](src/literal.ceru)では、引用符内の `/*` や `}` も本文として扱います。`Text` 命令は、開始引用符の位置と終了引用符の直後の位置をバイト単位で記録します。アセンブリの生成時は、引用符の内側のバイト数だけ復元用の配列を用意します。たとえば `("港" /* メモ */)` では式全体の位置をたどりながら、配列は「港」の3バイトで済みます。出力するデータはバイトの数値で書き、Windows では `.rdata`、Linux では `.rodata` に置きます。`==` と `!=` は長さと本文の全バイトを比べます。`print` は最後に改行を一つ加えます。

[演算子を読む2関数](src/operator.ceru)も、この文字列を使います。試験では実際のソースから `spelling(60, 61)` で `"<="` を作り、`precedence` が優先順位 `4` を返すところまでコンパイルして実行します。

## 2つの文字列をつなぐ

[荷物の連絡票](examples/dispatch.ceru)は、港名と荷物の記号を NUL で区切ります。左の引数を一度評価し、その値を取っておいてから右を評価します。

```cerune
mut text: = concat("港", concat("\0", "A"));
saved: = text;
text = concat("", "B");
print(byte_len(saved));  // 5
print(saved[3]);         // 0
print(text);             // B
```

Ribuné は [入口を作る2関数](src/entry.ceru) でも `concat` を使います。`emitmain` の試験ではこのファイルを Ribuné でコンパイルし、Linux と Windows の入口、終了時のスタックを戻す命令を出力します。行末の改行まで期待値と照合します。

### どの文字列と配列がメモリに残るか

`Concat` 命令があるプログラムに[文字列用の処理](src/heap.ceru)を加えます。上の例では、`text` の代入後も `saved` が最初の5バイトを参照します。生成コードの `rbx` から始まる表が各変数や一時値の参照先を、`r8` が計算中の値の参照先を記録します。数値やリテラルの欄は 0 です。

文字列と配列にそれぞれ 64 MiB の上限があります。どちらかの上限を超えそうなとき、または空でない値の確保が合計16,384回に達したときに、参照が残る文字列と配列に印を付け、残りを回収します。終了時には全件を解放します。回収後も上限を超えると `allocation-limit-exceeded`、OS 側のメモリ確保に失敗すると `allocation-failed` と、呼び出した式のバイト位置を報告します。

[実行試験](tests/cases.ceru)の `growth` では、1バイトを毎回2倍にします。32 MiB の元の値を残したまま次の64 MiB を作ろうとした時点で、Cerune と同じ式で止まります。`stress` は古い値を回収しながら合計75 MiB 以上を処理し、最初に保存した2項目も読み出します。

`reuse` では `if` の中で作った 32 MiB のコピーが、ブロックを抜けると回収の対象になります。同じ場所に次のレコードを作ると、元の文字列と新しい項目の合計がちょうど 64 MiB に収まります。`own` は前のコピーを後で使うため、3つ目の文字列を作る式で止まります。

## バイト配列をコピーして書き換える

[配列の例](examples/buffers.ceru)では「港」の先頭バイトと、後から書いた値を保存します。

```cerune
mut data: [u8] = array_repeat::<u8>(0, 3);
data[0] = "港"[0];
saved: = data;
data[1] = 9;
print(array_len(data)); // 3
print(data[0]);         // 230
print(saved[1]);        // 0
```

| 操作 | 生成したプログラムの動き |
| --- | --- |
| `array_repeat::<u8>(初期値, 個数)` | 初期値、個数の順に一度ずつ評価します。個数が 0 でも両方を評価します。 |
| `array_len(data)`、`data[i]` | 配列をそのまま読みます。添字は `i64` です。 |
| `data[i] = 式;` | 添字を検査してから右辺を計算します。範囲外なら `[i]` の位置で停止します。 |
| `saved: = data;`、`edit(data)`、`return data;` | 変数の配列をコピーします。どちらを書き換えても、もう一方の値は保たれます。 |

[桁変換](src/width.ceru)では、`decimal_digits(12345)` が5要素を確保し、末尾から数字を書き込みます。Ribuné 自身でこの関数を再コンパイルし、先頭から読むと `49 50 51 52 53`（ASCII の `12345`）になることを確かめます。

Cerune の[配列用メモリ上限](https://github.com/Cerune-Lang/Cerune/blob/master/docs/design/owned-arrays.ja.md)に合わせ、1要素を8バイトとして数えます。64 MiB で合計 8,388,608 要素までです。実際のデータは1要素1バイトで並びます。配列を持つレコードや列挙型、配列全体の表示と比較、ほかの要素型は今後の課題です。

## バイト配列から必要な範囲を取り出す

[目盛りの例](examples/byte_range.ceru)では、`(i + 8) % 10` で 8、9、0、1、2、3 を作ります。`array_copy_range(readings, 1, 4)` で取り出す値は 9、0、1 です。元の配列とコピーをそれぞれ書き換えても、もう片方の値は保たれます。開始位置と終了位置が同じなら結果は空です。位置は左から順に評価し、`0 ≤ 開始 ≤ 終了 ≤ 長さ` を満たすか調べます。

Ribuné 自身も [`directive_bytes`](src/width.ceru) でこの2つの操作を使います。文字列をアセンブリの `.byte` 行に書くために、各バイトを十進表記に直し、書き終えた範囲を返します。たとえば `"港\0A"` は `230,184,175,0,65,10` です。最後の 10 は表示用の改行です。

## 文字列を1バイトずつ読む

[添字の例](examples/byte_index.ceru)では、`"港\0A"` を先頭から読みます。「港」が3バイト、NUL と A がそれぞれ1バイトで、順に `230 184 175 0 65` が得られます。

```cerune
text: = "港\0A";
print(text[1]);            // 184
print(i64(text[1]) + 100); // 284
print(text[3] == 0);       // true
```

添字には `i64` を使い、結果を `u8` で受け取ります。たとえば `text[5]` を実行すると、次の2命令を同じソース位置で追えます。

| 命令 | この例で起きること |
| --- | --- |
| `ByteAt` | 添字5が長さ5に達したので、本文を読まずに内部値 `-1` を返す |
| `ToByte` | `-1` が0〜255の範囲を外れるため、`integer-conversion-out-of-range` で停止する |

`u8(256)` は変換で止まります。`255u8 + 1` は加算で `integer-overflow` になります。大きな値を扱うには上の例のように演算前に `i64` へ変換します。

[字句解析の3関数](src/lex.ceru)も再コンパイルできます。`peek` は末尾で `-1` を返し、`comment_end` は入れ子のコメントの終わりを探し、`skip` は空白とコメントを飛ばします。

## 水門を更新して前の値と比べる

[水門の例](examples/gates.ceru)では、東と西の水位とランプの点灯状態を記録します。

```cerune
type Gate { level: i64, lit: bool }
type Pair { west: Gate, east: Gate }
```

初めに `previous: = now;` で値を保存します。西の水位を 3 上げて消灯するとき、`..now` で東の状態を引き継ぎます。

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

| 読む値 | 保存した `previous` | 更新後の `now` |
| --- | ---: | ---: |
| `west.level` | 2 | 5 |
| `west.lit` | true | false |
| `east.level` | 8 | 8 |

式は書いた順に一度ずつ計算します。保存先は型宣言の順で決まり、`program.s` の `# rb field` に各フィールドの先頭までのバイト数が残ります。

```text
             west             east
             level   lit      level   lit
now          rsp+32  rsp+40   rsp+48  rsp+56
previous     rsp+64  rsp+72   rsp+80  rsp+88
```

[閘門の例](examples/locks.ceru)は [水位計](examples/gauge.ceru)の公開型を使います。`note` が出力する `7 2 9 3` から、番号、下流の水位、上流の水位、増加量の順に評価したことが分かります。上の Linux 手順で作った第1世代に渡して実行できます。

```sh
mkdir target/locks
cp examples/locks.ceru examples/gauge.ceru target/locks/
target/stage1/program --cerune-runtime-v1 --file-root target/locks -- "$target" locks.ceru locks.s
clang --target="$target" target/locks/locks.s -o target/locks/run
target/locks/run
```

## 灯りを消した後の値を確かめる

[信号灯の例](examples/signals.ceru)では、赤い灯りが明るいときに消灯し、消す直前の明るさを表示します。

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

`match` は最初に `lamp` を一度だけ読み、値をスタックに保存します。先頭の番号で種類を判定し、一致した枝の `if` を上から順に調べます。

| 読み取る場所 | 先頭の8バイト | 次の8バイト | 最後の8バイト |
| --- | --- | --- | --- |
| 消灯後の `lamp` | 0（Dark） | 0 | 0 |
| 判定時に保存した値 | 1（Light） | 7（n） | 1（alarm） |

ここで `print(n)` は保存した値から `7` を読みます。例の最後の `match` 式は消灯後の `lamp` を読み、`false` を返します。アセンブリには宣言位置と番号を `# rb variant=`、各項目の位置を `# rb field=` で記録します。

各種類には条件なしの枝が1つ必要です。使わない項目は `red: _` のように書きます。`match` 式で各枝が返す値はすべて同じ型にします。

[Ribuné の命令](src/ir.ceru)では、加減乗除と剰余を `Calculate` で表します。たとえば「今の値に 4 を掛ける」命令には、演算の種類 `Arithmetic::Multiply` と右辺 `Operand::Literal` の値 `4` を記録します。比較に使う `Relation::Equal` を演算の欄に渡すと、その位置で型の誤りを検出できます。

[再コンパイルの試験](tests/compile.ceru)では、Ribuné 自身がこのファイルを読み、24種類の命令から関数呼出しを見つける `callee` をコンパイルします。実行すると `Call` では呼出し先の番号が、`Load`、`Calculate`、`Print`、`Concat` では `-1` が返ります。

## 自分の計算式をコンパイルする

Ribuné は関数を呼ぶたびに、引数、変数、計算途中の値を置く場所をスタックに確保します。[配置を計算する3関数と戻り値の型](src/layout.ceru)を、そのまま Ribuné の入力にして動かせるようになりました。

```cerune
pub fn slot_offset(slot: i64) -> i64 {
    return 32 + slot * 8;
}

pub fn frame_size(slots: i64) -> i64 {
    return 40 + slots / 2 * 16;
}
```

[試験](tests/compile.ceru)では `import "layout.ceru" as stack;` で実際のファイルを読み込み、`stack::slot_offset(12)` などを呼びます。13個の値を置くと、最後の値は `slot_offset(12)` で求めた `rsp+128` に入ります。`frame_size(13)` は呼出し用の32バイトを含めて136バイトを確保する計算です。

[引数の評価順を確かめる例](examples/calls.ceru)では、下の式を実行します。

```cerune
saved: = 100;
print(saved + join(mark(1), mark(seed()), mark(3), mark(4)));
```

`mark` は受け取った値を表示して返します。表示は左から順に `1 2 3 4`、次に `100 + 1234` の結果が `1334` です。先に求めた値はスタックに残し、全引数が揃った時点でレジスタに読み込みます。

| 引数 | 1 | 2 | 3 | 4 |
| --- | --- | --- | --- | --- |
| Windows x64 | rcx | rdx | r8 | r9 |
| Linux x86-64 | rdi | rsi | rdx | rcx |

Ribuné が生成した関数どうしでは、引数を宣言順に展開して上の表のレジスタに1語ずつ渡します。合計5語以上なら、呼出し元が `r11` で先頭アドレスを渡し、呼出し先が引数を自分の領域へコピーします。

`i64`、`u8`、`bool`、文字列やバイト配列の先頭アドレスは `rax` に返ります。名前付きの型を返すときは、呼出し元が引数と戻り値の大きいほうに合わせて領域を取り、`r11` でその先頭を渡します。呼出し先はこのアドレスを保存し、引数を読み終えてから結果を書きます。`stack::frame(13, true)` の場合、アドレスの保存先が `rsp+136`、スタックの確保量が152バイトです。

演算に失敗したときは発生した式で理由と位置を一度だけ出力し、`edx` に 1 を入れて呼出し元へ戻ります。例えば第1引数でゼロ除算が起きると、第2引数にある表示処理の前で止まります。

## どの行から繰り返すか

[灯りを数える例](examples/beacons.ceru)を入力にすると、`0 2 4 2 10` と表示します。`for` の中で宣言した `row` はその周回だけの値です。次の行へ進むときは `for` のカウンターを更新し、ループを抜けると最初の `row`（10）が見えます。

```text
for   の continue ──▶ 更新式 ──▶ 条件
while の continue ─────────────▶ 条件
         break    ──▶ 最も内側のループを抜ける
```

最初の `continue;` は LF 改行で `138..147` バイト目です。後述の `bytes-ok.txt` でこの範囲を探すと、Linux では `main` の先頭から98バイト目の命令が359バイト目の更新処理へ、Windows では146から407へ飛ぶことが分かります。

`&&` と `||` は左辺で結果が決まると右辺の評価を省きます。両辺の型はコンパイル時に調べます。[文字の判定](src/ascii.ceru)ではこの規則を使い、全256通りの入力について数字かどうか、名前の先頭に使えるかを試験します。[桁数の計算](src/width.ceru)では `while` を使い、0、9、10、12345、最大の `i64` でそれぞれ1、1、2、5、19桁になることを確かめます。

## 検証の流れ

[Windows と Linux の CI](.github/workflows/native.yml) は次の順で Cerune プログラムと Clang を起動します。

| 担当 | 検査すること |
| --- | --- |
| [パーサーのテスト](tests/parser.ceru) | `cerune project test --manifest Cerune.toml --tests Cerune.test.toml --allow-read .` で命令数・位置・エラーを4経路で照合 |
| [実行先の登録](tests/configure.ceru) | 生成と実行に必要なコマンド、作業場所、時間と出力量の上限を指定 |
| [命令の比較](tests/compile.ceru) | Cerune v0.11.0 と v0.12.0 から作った2つの Native 版 Ribuné と、v0.11.0 の HIR・MIR・SSA・VM に同じ入力を渡します。81本のアセンブリ全文、178例の拒否理由と位置、既存ファイルへの上書き拒否を確認します。 |
| Clang | Native 版 Ribuné が出力した命令を組み立ててリンク。今後の Cerune 製ツールと比較する基準 |
| [実行の比較](tests/execute.ceru) | 81本の実行ファイルを起動。Rust 版 Cerune の通常実行と期待値の両方に対し、出力・終了状態・停止理由・位置を照合 |

CI は毎回新しいフォルダを使います。1回の起動で登録できる実行先は参照用の Cerune を含めて64件です。正常終了を確認した結果を `completed.txt` に保存し、停止を確認した結果と合わせて `verified.txt` を作ります。各段階で次のファイルができたことを確認してから先へ進みます。

| 記録 | 読み方 |
| --- | --- |
| `stage1/compiled.txt` | 命令と診断の比較がすべて通ると作成します。途中で止まったら、直前のログで入力名と実行経路を確認できます。 |
| `stage1/verified.txt` | [試験一覧](tests/cases.ceru)の各プログラムについて、終了コードと実際の出力を1行に記録します。異常終了の例には Cerune と Ribuné の診断も載ります。 |

例えば `bytechain` の式は `255 + 1 - 1u8` です。末尾の `u8` で最初の加算の型も決まります。記録を見ると、先に出力した `10\n` が残り、両方とも `255 + 1`（`bytes=16..21`）で止まったことが分かります。

2つの Native 版に `--check` で直接渡す入力には、型の値や `match` 式を入れ子にした例があります。24段ではそれぞれ50命令、196命令を生成します。25段では `expression-depth` で停止し、型の値は171バイト目、`match` 式は415バイト目を指します（先頭は0）。Cerune v0.11.0 自身がソースを読むときの区切り記号の上限は16段です。

条件付きの枝 `E::A{} if … => true` の条件にも `match` を書けます。試験では15段で244命令になります。24段では命令数が256を超えるため796バイト目、25段では内側の式を読む時点で深さが上限を超えるため463バイト目を報告します。

### 第1世代を作ったソースと実行ファイルを確かめる

[検証計画](Cerune.release.toml)はパーサーの試験、反復、ループ外の `break`、標準入力からの `import` を4経路ずつ実行します。最後にビルドした実行ファイルにも反復の例を渡し、13命令と報告することを確かめます。上の Linux の例から続ける場合、記録の保存先には新しいファイル名を使います。

```sh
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

上の例で v0.12.0 を使ってビルドと検証を済ませ、新しいアーカイブ名を指定します。`candidate.sha256` と `extracted.executable_sha256` が一致し、`extracted.observed.stdout` に `ribune-v1 checked instructions=13` が記録されます。CI は圧縮・展開に使う作業領域を解放してから、配布版でのビルドに進みます。

## ソース位置をたどる

| 場所 | 確認すること |
| --- | --- |
| [読取り](src/parser.ceru) | [型とフィールド](src/products.ceru)、[関数名と引数](src/functions.ceru)を先に読み、[宣言・再代入・表示・戻り](src/statement.ceru)や[列挙型のパターン](src/patterns.ceru)、分岐、反復を解析。[式](src/expr.ceru)では算術、大小比較、等値比較、論理積、論理和の順に優先。空白、`//` と `/* ... */` のコメントを読み飛ばし、元の UTF-8 バイト位置を記録 |
| [命令選択](src/x64.ceru) | `program.s` の `# rb 1 bytes=40..46` は港の例の `15 + 5`。直後の `addq` で加算し、`jo` で桁あふれを検出 |
| [入口と終了](src/entry.ceru) | 実行時にスタックを確保し、終了コードを返す。Windows では出力の LF を保つ |
| [文字列の連結](src/heap.ceru) | 入力をバイト数どおりにコピーし、変数や式から参照できる文字列を残す |
| [表示](src/runtime.ceru) | 整数は10進表記、真偽値は `true` または `false`、文字列は UTF-8 で表示。Windows の `_write` と Linux の `write` で短い書込みの残りを送る |

[桁あふれの例](examples/overflow.ceru)は `7` を表示し、標準エラーに `ribune-v1 integer-overflow bytes=16..39` を書いて終了コード1で止まります。位置は先頭を0として、末尾のバイトを含まない範囲です。

## 機械語から元の式をたどる

[機械語の試験](Cerune.bytes.toml)は [Sashimi](https://github.com/Cerune-Lang/Sashimi/tree/3da39eb3fc94be818f973e0bfa50d7482f1a1fa7) と [Symnexa](https://github.com/Cerune-Lang/Symnexa/tree/8815585fb10ef1ca5f86157c80e7dbe21a3ba0ec) の Cerune 製ライブラリを使います。位置を示すラベルは命令数から除きます。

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

この式を指すアセンブリの注記は `# rb 1 bytes=40..46` で、次の行は `.Lrb1:` です。[注記の検査](tests/annotations.ceru)では、組み立てる前にソースを読み直し、命令番号、式の範囲、ラベルを順に照合します。上の6例に `byteat` と `byteops` を加えた8例で、同じ番地を指すラベルも含めて入口の362命令を調べます。これで、機械語が同じでも注記だけがずれた箇所を特定できます。

1. [検査用のコピー](tests/compile.ceru) の末尾に、Clang が計算する命令と移動先の位置を付けます。両OSで同じ手順で取り出せるよう、このコピーは ELF の `.text` として読みます。実行ファイルには元のアセンブリを使います。
2. [照合プログラム](tests/bytes.ceru) が元の式を読み、Symnexa でジャンプや呼出しの直後から飛び先までの距離を求めます。短い分岐では符号付き8ビットに収まることを確認します。Sashimi は成否の判定や失敗時の分岐も含め、命令全体の機械語を作ります。
3. 266命令に対応する機械語を、先頭から末尾まで1バイトずつ変えます。各命令の終わりを次のラベルと照合し、2,084回の変更をすべて検出すると `bytes-ok.txt` に位置と件数を保存します。変数の保存先が `rsp+120` から `rsp+128` に移ると、変位が1バイトから4バイトに変わるところも調べます。

たとえば[信号灯の例](examples/signals.ceru)の `306..315` にある表示文は、Windows 版では位置267から位置602の出力関数を呼び出します。戻ったら `eax` を調べ、失敗したら位置527へ飛びます。表の `failure` 欄がこの飛び先です。利用者が書いた関数から戻ったときには `edx` を調べます。

[算術の例](tests/compile.ceru) `byteops` では、剰余を含む7か所の機械語を Linux は ELF、Windows は COFF から読みます。計161バイトを1か所ずつ変え、検出した数を `arithmetic-ok.txt` に記録します。たとえば `n/2` はソースの `47..50`、`n%10` は `58..62` にあります。次の表は `main` からのバイト数です。範囲の末尾は次の命令の先頭です。

| 対象 | 式と機械語の範囲 | 桁あふれ時の移動先 | 除数が 0 のときの移動先 |
| --- | ---: | ---: | ---: |
| Linux | `n/2` · `184..233` | 1013 | 944 |
| Linux | `n%10` · `263..298` | — | 1152 |
| Windows | `n/2` · `232..281` | 1061 | 992 |
| Windows | `n%10` · `311..346` | — | 1200 |

最小の `i64` を −1 で割ると、商は `i64` の範囲を超え、余りは 0 になります。Ribuné は `/` と `%` のどちらでも `cmpq $-1, %r10` で除数を調べます。照合プログラムは Sashimi の `CmpImm8To64` で −1 を1バイトの即値として表し、Clang が出力した4バイトの命令と比べます。

`%` は先に `xorl %edx, %edx` で `rdx` を 0 にします。除数が −1 なら `movq %rdx, %rax` に直接飛び、0 を結果として返します。照合プログラムは `Xor32` と `Mov64` でこの2命令を再現し、分岐先が `movq` の先頭を指すことも確かめます。`divmin`、`divzero`、`remzero` では桁あふれ、除数 0 の除算と剰余について、停止理由、式の位置、停止までの出力を照合します。

[手紙の例](examples/letters.ceru)では、実行ファイルを作る Object から文字列データも読みます。7個の文字列について、長さ、本文、表示用の改行の計92バイトを一つずつ変えて検出します。`text-ok.txt` には各文字列の開始位置と長さ、変更の検出数が残ります。

`i64(text[index])` では、まず rax の添字を r10 が指すバイト数と比較します。範囲内なら先頭8バイトの長さを飛ばして本文を1バイト読み、範囲外なら −1 を入れます。次の符号なし比較で 255 を超えたら変換失敗の処理に移ります。

[照合プログラム](tests/bytes.ceru)は Sashimi の `CmpLoad64`、`MovzxIndexed8To64`、`MovImm32To64`、`CmpRaxImm32` でこの4命令を組み立てます。読取り、バイトへの変換、整数への拡張が始まる位置と、失敗時の飛び先も調べます。`text-ok.txt` の `access` は機械語41バイト、`access-table` は位置表40バイトを1バイトずつ変えたときの検出数です。位置表では1命令につき1行、計3行に続けて、拡張後の次の命令の位置まで確認します。

この検査は v0.12.0 で実行します。`std:bytes::read_le` で命令の位置、移動先、失敗時の移動先を各4バイトずつ読みます。3番目は関数呼出しや表示の失敗、または除算や剰余で除数が 0のときの移動先です。使わない行には 0 が入ります。[CI](.github/workflows/native.yml) は上記コミットから `target/Sashimi` と `target/Symnexa` に設定と Cerune ソースを取得します。[Cerune.lock](Cerune.lock) はソースの改行も含めて SHA-256 を照合します。手元で展開するときも、`git -c core.autocrlf=false archive` などで Git に記録された LF を保ってください。OS ごとの入出力は実行結果で確かめます。

## 初版の範囲と次の段階

- 読込みは `input.ceru`（UTF-8、16 KiB まで）、出力は新規の `program.s`（128 KiB まで）。整数リテラルは十進表記の `i64` と `u8` に対応します。トップレベルと全関数を合わせて、分岐先のラベルを含めて計256命令までです。名前はASCII の英字または `_` で始まり、2文字目からは数字も使えます。
- `type` と `enum` の項目には `i64`、`u8`、`bool`、`string`、ほかの名前付きの型を使えます。同じ定義を再公開した型は同じ型です。定義元が異なると、名前と項目が同じでも型検査で止まります。公開する関数や型で使う名前付きの型も公開します。1つの型と、関数ごとの引数・変数・一時値の合計はそれぞれ256語までです。1語は8バイトです。
- `string` はリテラルや `concat` で作り、引数、戻り値、項目に使えます。文字列用の上限は現在 64 MiB 固定です。
- 項目の既定値や、名前付きの型の値全体を比較・表示する機能は今後の課題です。現在は `now.west.level` のように項目を取り出して比較・表示します。
- `fn` と `pub fn` の引数は0〜4個で、引数と戻り値に名前付きの型も使えます。関数の末尾か、`if` と `else` の両方、または `match` の全ての枝に `return` を書きます。`if`・`else if`・`while`・`for`・`match` 文 は24段まで入れ子にできます。入口にはトップレベルの文を使います。再帰と明示的な `main` は対象外です。式を読むときの再帰は、括弧の中、引数、フィールドの値、更新元、`match` 式、添字、単項 `-` や `!` の後、二項演算の右辺に入るたびに1段と数え、24段までです。
- 入力の誤りは `ribune-v1 error` と理由、該当するバイト位置で返します。コンパイラが結果を返したときの終了コードは成功・入力エラーともに0です。呼出し元は新しい作業フォルダで `ribune-v1 ok` と出力ファイルの両方を確認します。
- 自身の7モジュールにある17関数、`Frame` 型、`Instruction` 型、`Effect` 型と命令を表す6つの `enum` を再コンパイルできます。機械語と Object の生成は [Sashimi](https://github.com/Cerune-Lang/Sashimi)、リンクは [Symnexa](https://github.com/Cerune-Lang/Symnexa) の Cerune 実装で担う計画です。現在、上の照合には両ライブラリの Cerune 版を使い、実行ファイルの組立てとリンクには Clang を使います。
- Ouroboros では世代管理、生成履歴、起動回数や時間の上限、比較経路の選択を扱います。

## ライセンス

[MIT](LICENSE-MIT) または [Apache-2.0](LICENSE-APACHE) を選べます。
