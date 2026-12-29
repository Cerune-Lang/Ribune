# Ribuné のビルドと入力例

[Ribuné](../README.md) · [English](examples.en.md)

最初に港の例で、ソースから実行ファイルを作ります。その後は、[別のファイルの関数](#同じ名前の関数を使い分ける)、[定数](#潮位の測定値を定数にする)、[バイト配列](#バイト配列をコピーして書き換える)、[関数呼出し](#自分の計算式をコンパイルする)、[反復](#どの行から繰り返すか)など、読みたい例を選べます。以下のコマンドはリポジトリのルートで実行します。

## いま動く例

[港の例](../examples/harbour.ceru)では、船が15隻いる港に5隻が入り、3隻が出ます。2行目では、入港数と出港数の差を負の数で表示します。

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

CI では Cerune の2つの版でそれぞれ第1世代の Ribuné を作り、両方が式を読んで選んだ命令を比べます。手元ではどちらか一方で試せます。

## Linux でのビルドと実行

x86-64 の Linux（GNU）で [Cerune v0.12.0](https://github.com/Cerune-Lang/Cerune/releases/tag/v0.12.0) または [v0.11.0](https://github.com/Cerune-Lang/Cerune/releases/tag/v0.11.0) と Clang を用意します。以下の例では、ビルド先に `target/stage1`、検査するファイルの置き場所に `target/input` を使います。いずれも新しい名前を選びます。

```sh
target=x86_64-unknown-linux-gnu
mkdir -p target/input
cp examples/harbour.ceru target/input/input.ceru
cerune project build native ribune --manifest Cerune.toml --allow-read . --target "$target" --linker "$(command -v clang)" -o target/stage1
target/stage1/program --cerune-runtime-v1 --file-root target/input -- "$target"
```

入力エラーを報告した場合も、Ribuné が処理を終えると終了コードは 0 です。`ribune-v1 ok target=x86_64-unknown-linux-gnu instructions=7` と、新しく作られた `target/input/program.s` の両方を確認してから次へ進みます。

```sh
clang --target="$target" target/input/program.s -o target/harbour
target/harbour
```

Windows x64 では Clang と MSVC のリンク環境を用意し、`x86_64-pc-windows-msvc` を指定します。生成したコンパイラは `target/stage1/program.exe` です。ターゲットの後に入力名と出力名を指定できます。既定は `input.ceru` と `program.s` です。

## アセンブリを作る前に調べる

`--check` は標準入力から UTF-8 のソースを読み、名前、型、分岐先を調べます。上の手順で作った実行ファイルに、ファイルへのアクセス権を渡さずに試せます。

```sh
target/stage1/program --check < examples/beacons.ceru
# ribune-v1 checked instructions=58
```

58は分岐先のラベル10個を含む内部命令数です。表示する値やアセンブリのサイズは通常の生成・実行で確認します。入力の上限は CR と LF を含む16 KiB です。改行を含めて上限ちょうどのときは次の読取りで EOF を確かめます。入力の読取りに失敗すると Cerune の入力診断で停止します。構文や型の誤りはファイル入力と同じ `ribune-v1 error` と位置で返します。

[コメントの読み方](../src/lex.ceru)は [Cerune v0.12.0 の規則](https://github.com/Cerune-Lang/Cerune/pull/589) に合わせています。`//` は行末まで、`/* ... */` は対応する `*/` まで読み飛ばします。[ループの試験](../Cerune.test.toml)では、コメントに書いた `}` や入れ子の `/* // */` を読み飛ばし、元の13命令を保ちます。

```cerune
print(1); /* outer /* inner */
```

この例では外側が閉じていません。`--check` は `ribune-v1 error unterminated-block-comment byte=10` を返します。位置は入力の先頭を0とする UTF-8 のバイト数です。

[実行・変換・観測ガイド](routes.ja.md)には、保存した Ribuné を読み戻して同じファイルを調べる手順があります。

## 同じ名前の関数を使い分ける

[station.ceru](../examples/station.ceru) から [tide.ceru](../examples/tide.ceru) と [tower.ceru](../examples/tower.ceru) を読み込みます。3つのファイルがそれぞれ `level` を定義しています。

```text
1 station.ceru ── tide ──▶ 2 tide.ceru
     │                         ▲
     └─ tower ─▶ 3 tower.ceru ─┘ pub import … as sea
```

| 呼出し | 計算 | 出力 |
| --- | --- | ---: |
| `tide::level(tide::READING)` | 測定値4を2倍にする | 8 |
| `tower::level(tower::sea::READING)` | 同じ測定値から求めた潮位8に塔の高さ3を足す | 11 |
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

`station.s` の `# rb import` に読込み元の番号、UTF-8 のバイト位置、別名と参照先が残ります。`tide` と `sea` はどちらもファイル2です。命令の `bytes` は定義元のファイルの先頭を0として数えます。例えば [停止する例](../tests/compile.ceru) の `bytes=51..54 file=2 source=hazard.ceru` は、2番目に読んだファイルの `8/n` を指します。

- ファイルの冒頭に `import "tide.ceru" as tide;` と書きます。ほかのファイルへ公開する関数は `pub fn`、定数は `pub const`、型は `pub type` または `pub enum` と書きます。別名を次のファイルからも使うときは `pub import` と書きます。
- 読み込む側と同じ `--file-root` 直下にファイルを置きます。読み込める名前は半角英数字・`_`・`-` に `.ceru` を付けたものです。ファイル名は同じ綴りを使ってください。入口から順にたどり、同じ名前は一度だけ読みます。
- 入口を含めて128ファイル、合計16 KiBまでです。循環する import や、読み込んだファイルにあるトップレベルの文は、その位置で診断します。標準入力の `--check` は単一ファイル用で、`import` の位置に `import-needs-file` を返します。

## 潮位の測定値を定数にする

[tide.ceru](../examples/tide.ceru) では、`READING` がセンサーの測定値、`SCALE` が潮位に換算するための倍率です。

```cerune
pub const READING: i64 = 4;
const SCALE: i64 = 2;

fn adjust(n: i64) -> i64 { return n * SCALE; }
```

`pub const` で公開した `READING` は、[station.ceru](../examples/station.ceru) から `tide::READING` と書いて読めます。`tower::sea::READING` も同じ値を指します。`SCALE` は `tide.ceru` の中で使う定数です。

上でコピーした `target/station-src/tide.ceru` の `READING` を `5` に変え、新しいファイル名で組み立てます。先頭の2行が `10` と `13` になります。

```sh
target/stage1/program --cerune-runtime-v1 --file-root target/station-src -- "$target" station.ceru station5.s
clang --target="$target" target/station-src/station5.s -o target/station5
target/station5
```

Ribuné は関数の外に書いた定数を先に読み、使う場所に値を埋め込みます。関数より後に宣言した定数も使えます。型と値は次のように書きます。

| 型 | 宣言例 | 値 |
| --- | --- | --- |
| `i64` | `const OFFSET: i64 = -2;` | 符号付きの整数 |
| `u8` | `const MAX: u8 = 255;` | 0〜255の整数 |
| `bool` | `const ENABLED: bool = true;` | `true` または `false` |

`=` の右には表のように値を1つ書きます。掛け算などの計算は `adjust` のように関数の中で行えます。

## コピーした値はいつ変わるか

[船の出入りを記録する例](../examples/ships.ceru)では、入港した時点の船の数を `snapshot` に残します。港の例の入力を `examples/ships.ceru` に替えると、現在の数、入港直後の数、初期値、入港直後からの増減の順に `17`、`20`、`15`、`-3` が出ます。

```cerune
let initial: i64 = 15;
let mut ships: = initial;
arrivals: infer = 5;
ships = ships + arrivals;
snapshot: = ships;
ships = ships - 3;
```

最小の `i64` は `-9223372036854775808` とも `-(9223372036854775808)` とも書けます。括弧の中を `9223372036854775808 + 0` にすると、足し算の左側にある正の数が `i64` の上限を超えます。[リテラルの試験](../tests/parser.ceru)で両方を確認できます。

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

[手紙の例](../examples/letters.ceru)では、件名を保存してから別の文字列を代入します。保存した値を関数から取り出すと、元の7バイトが残っています。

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

[文字列の読取り](../src/literal.ceru)では、引用符内の `/*` や `}` も本文として扱います。`Text` 命令は、開始引用符の位置と終了引用符の直後の位置をバイト単位で記録します。アセンブリの生成時は、引用符の内側のバイト数だけ復元用の配列を用意します。たとえば `("港" /* メモ */)` では式全体の位置をたどりながら、配列は「港」の3バイトで済みます。出力するデータはバイトの数値で書き、Windows では `.rdata`、Linux では `.rodata` に置きます。`==` と `!=` は長さと本文の全バイトを比べます。`print` は最後に改行を一つ加えます。

[演算子を読む2関数](../src/operator.ceru)も、この文字列を使います。試験では実際のソースから `spelling(60, 61)` で `"<="` を作り、`precedence` が優先順位 `4` を返すところまでコンパイルして実行します。

## 2つの文字列をつなぐ

[荷物の連絡票](../examples/dispatch.ceru)は、港名と荷物の記号を NUL で区切ります。左の引数を一度評価し、その値を取っておいてから右を評価します。

```cerune
mut text: = concat("港", concat("\0", "A"));
saved: = text;
text = concat("", "B");
print(byte_len(saved));  // 5
print(saved[3]);         // 0
print(text);             // B
```

[emitmain](../src/emitmain.ceru) は [入口と終了の処理](../src/entry.ceru) と [出力処理](../src/runtime.ceru) を使い、Linux と Windows 向けの命令を順に表示します。リポジトリのルートで次のコマンドを実行すると、書込み先が `write` と `_write` に変わる箇所を確認できます。

```sh
cerune project run emitmain --manifest Cerune.toml --allow-read .
```

[コンパイル試験](../tests/compile.ceru)では同じ3ファイルを Ribuné に渡します。生成した実行ファイルの出力を行末の改行まで照合します。

### どの文字列と配列がメモリに残るか

`Concat` 命令があるプログラムに[文字列用の処理](../src/heap.ceru)を加えます。上の例では、`text` の代入後も `saved` が最初の5バイトを参照します。生成コードの `rbx` から始まる表が各変数や一時値の参照先を、`r8` が計算中の値の参照先を記録します。数値やリテラルの欄は 0 です。

文字列と配列にそれぞれ 64 MiB の上限があります。どちらかの上限を超えそうなとき、または空でない値の確保が合計16,384回に達したときに、参照が残る文字列と配列に印を付け、残りを回収します。終了時には全件を解放します。回収後も上限を超えると `allocation-limit-exceeded`、OS 側のメモリ確保に失敗すると `allocation-failed` と、呼び出した式のバイト位置を報告します。

[実行試験](../tests/cases.ceru)の `growth` では、1バイトを毎回2倍にします。32 MiB の元の値を残したまま次の64 MiB を作ろうとした時点で、Cerune と同じ式で止まります。`stress` は古い値を回収しながら合計75 MiB 以上を処理し、最初に保存した2項目も読み出します。

`reuse` では `if` の中で作った 32 MiB のコピーが、ブロックを抜けると回収の対象になります。同じ場所に次のレコードを作ると、元の文字列と新しい項目の合計がちょうど 64 MiB に収まります。`own` は前のコピーを後で使うため、3つ目の文字列を作る式で止まります。

## バイト配列をコピーして書き換える

[配列の例](../examples/buffers.ceru)では「港」の先頭バイトと、後から書いた値を保存します。

```cerune
mut data: [u8] = array_repeat::<u8>(0, 3);
data[0] = "港"[0];
saved: = data;
data[1] = 9;
print(array_len(data)); // 3
print(data[0]);         // 230
print(saved[1]);        // 0
```

たとえば `array_repeat: = 2;` と書いたあと、`array_repeat::<u8>(7, array_repeat)` は値が 7 の要素を2個作ります。先頭の `array_repeat::<u8>` は配列を作る関数を、最後の `array_repeat` は変数を指します。

| 操作 | 生成したプログラムの動き |
| --- | --- |
| `array_repeat::<u8>(初期値, 個数)` | 初期値、個数の順に一度ずつ評価します。個数が 0 でも両方を評価します。 |
| `array_len(data)`、`data[i]` | 配列をそのまま読みます。添字は `i64` です。 |
| `data[i] = 式;` | 添字を検査してから右辺を計算します。範囲外なら `[i]` の位置で停止します。 |
| `saved: = data;`、`edit(data)`、`return data;` | 変数の配列をコピーします。どちらを書き換えても、もう一方の値は保たれます。 |

[桁変換](../src/width.ceru)では、`decimal_digits(12345)` が5要素を確保し、末尾から数字を書き込みます。Ribuné 自身でこの関数を再コンパイルし、先頭から読むと `49 50 51 52 53`（ASCII の `12345`）になることを確かめます。

Cerune の[配列用メモリ上限](https://github.com/Cerune-Lang/Cerune/blob/master/docs/design/owned-arrays.ja.md)に合わせ、1要素を8バイトとして数えます。64 MiB で合計 8,388,608 要素までです。実際のデータは1要素1バイトで並びます。配列を持つレコードや列挙型、配列全体の表示と比較、ほかの要素型は今後の課題です。

## バイト配列から必要な範囲を取り出す

[目盛りの例](../examples/byte_range.ceru)では、`(i + 8) % 10` で 8、9、0、1、2、3 を作ります。`array_copy_range(readings, 1, 4)` で取り出す値は 9、0、1 です。元の配列とコピーをそれぞれ書き換えても、もう片方の値は保たれます。開始位置と終了位置が同じなら結果は空です。位置は左から順に評価し、`0 ≤ 開始 ≤ 終了 ≤ 長さ` を満たすか調べます。

Ribuné 自身も [`directive_bytes`](../src/width.ceru) でこの2つの操作を使います。文字列をアセンブリの `.byte` 行に書くために、各バイトを十進表記に直し、書き終えた範囲を返します。たとえば `"港\0A"` は `230,184,175,0,65,10` です。最後の 10 は表示用の改行です。

## 文字列を1バイトずつ読む

[添字の例](../examples/byte_index.ceru)では、`"港\0A"` を先頭から読みます。「港」が3バイト、NUL と A がそれぞれ1バイトで、順に `230 184 175 0 65` が得られます。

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

[字句解析の3関数](../src/lex.ceru)も再コンパイルできます。`peek` は末尾で `-1` を返し、`comment_end` は入れ子のコメントの終わりを探し、`skip` は空白とコメントを飛ばします。

## 水門を更新して前の値と比べる

[水門の例](../examples/gates.ceru)では、東と西の水位とランプの点灯状態を記録します。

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

[閘門の例](../examples/locks.ceru)は [水位計](../examples/gauge.ceru)の公開型を使います。`note` が出力する `7 2 9 3` から、番号、下流の水位、上流の水位、増加量の順に評価したことが分かります。上の Linux 手順で作った第1世代に渡して実行できます。

```sh
mkdir target/locks
cp examples/locks.ceru examples/gauge.ceru target/locks/
target/stage1/program --cerune-runtime-v1 --file-root target/locks -- "$target" locks.ceru locks.s
clang --target="$target" target/locks/locks.s -o target/locks/run
target/locks/run
```

## 灯りを消した後の値を確かめる

[信号灯の例](../examples/signals.ceru)では、赤い灯りが明るいときに消灯し、消す直前の明るさを表示します。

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

`small: u8 = match lamp { Signal::Dark {} => 0, Signal::Light { level: _, red: _ } => 255 };` のように、受け取る側で `u8` を指定すると、各枝の整数を `u8` として検査します。枝を選ぶ条件では `i64` の値を使えます。[作例](../examples/byte_match.ceru)では `300 + 1 == 301` を確かめ、選んだ枝の `2 + 3` を `u8` で計算します。

比較するときは、左右の式がそれぞれ成り立つことを先に確かめます。片方が `u8` なら、もう片方の `match` が返す整数にも `u8` を使えるか調べます。比較を括弧で囲んだ場合も、関数の引数にした場合も同じです。

```cerune
enum E { A }
fn accepts(value: bool) -> bool { return value; }
x: = E::A {};
print((1u8 == match x { E::A {} => 1 }));
print((match x { E::A {} => 1 } == 1u8));
print(accepts(1u8 < match x { E::A {} => 2 }));
print(2u8 == (match x { E::A {} => 1 }) + 1u8);
```

4行とも `true` を表示します。最後の行では、足し算の末尾に書いた `1u8` が `match` の枝の `1` にも型を与えます。`match` が `u8` を返すとき、隣の整数を `u8` にするには、その整数に `u8` を付けるか、受取先で型を指定します。

[`byte_match.ceru`](../examples/byte_match.ceru) では、最後の `match` が調べる値を `sample()` から受け取ります。`sample()` が表示する `7` は1回だけです。

最初の比較で枝を `1i64` に変えると、`==` の位置で `operand-type` になります。`256u8` に変えると、数値の先頭で `literal-out-of-range` になります。

各種類には条件なしの枝が1つ必要です。使わない項目は `red: _` のように書きます。`match` 式で各枝が返す値はすべて同じ型にします。

[Ribuné の命令](../src/ir.ceru)では、加減乗除と剰余を `Calculate` で表します。たとえば「今の値に 4 を掛ける」命令には、演算の種類 `Arithmetic::Multiply` と右辺 `Operand::Literal` の値 `4` を記録します。比較に使う `Relation::Equal` を演算の欄に渡すと、その位置で型の誤りを検出できます。

比較命令 `Compare` は、右辺を `input` に、比較方法を `relation` に記録します。例えば `n == 4` では `Relation::Equal`、`name == "港"` では `Relation::TextEqual`、`name != "港"` では `Relation::TextNotEqual` を使います。整数と文字列で右辺の欄を共用すると、Cerune v0.11.0 で Ribuné を組み立てるときに命令をコピーする処理が短くなり、出自の名前を含むシンボル数が100万件の上限に収まります。

[再コンパイルの試験](../tests/compile.ceru)では、Ribuné 自身がこのファイルを読み、23種類の命令から関数呼出しを見つける `callee` をコンパイルします。実行すると `Call` では呼出し先の番号が、`Load`、`Calculate`、`Print`、`Concat` では `-1` が返ります。

## 自分の計算式をコンパイルする

Ribuné は関数を呼ぶたびに、引数、変数、計算途中の値を置く場所をスタックに確保します。[配置を計算する3関数と戻り値の型](../src/layout.ceru)を、そのまま Ribuné の入力にして動かせるようになりました。

```cerune
pub fn slot_offset(slot: i64) -> i64 {
    return 32 + slot * 8;
}

pub fn frame_size(slots: i64) -> i64 {
    return 40 + slots / 2 * 16;
}
```

[試験](../tests/compile.ceru)では `import "layout.ceru" as stack;` で実際のファイルを読み込み、`stack::slot_offset(12)` などを呼びます。13個の値を置くと、最後の値は `slot_offset(12)` で求めた `rsp+128` に入ります。`frame_size(13)` は呼出し用の32バイトを含めて136バイトを確保する計算です。

[引数の評価順を確かめる例](../examples/calls.ceru)では、下の式を実行します。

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

[灯りを数える例](../examples/beacons.ceru)を入力にすると、`0 2 4 2 10` と表示します。`for` の中で宣言した `row` はその周回だけの値です。次の行へ進むときは `for` のカウンターを更新し、ループを抜けると最初の `row`（10）が見えます。

```text
for   の continue ──▶ 更新式 ──▶ 条件
while の continue ─────────────▶ 条件
         break    ──▶ 最も内側のループを抜ける
```

最初の `continue;` は LF 改行で `138..147` バイト目です。[検証ガイド](verification.ja.md)の `bytes-ok.txt` でこの範囲を探すと、Linux では `main` の先頭から98バイト目の命令が359バイト目の更新処理へ、Windows では146から407へ飛ぶことが分かります。

`&&` と `||` は左辺で結果が決まると右辺の評価を省きます。両辺の型はコンパイル時に調べます。[文字の判定](../src/ascii.ceru)ではこの規則を使い、全256通りの入力について数字かどうか、名前の先頭に使えるかを試験します。[桁数の計算](../src/width.ceru)では `while` を使い、0、9、10、12345、最大の `i64` でそれぞれ1、1、2、5、19桁になることを確かめます。

## 現在の入力と出力の上限

- 読込みは `input.ceru`（UTF-8、16 KiB まで）、出力は新規の `program.s`（128 KiB まで）。整数リテラルは十進表記の `i64` と `u8` に対応します。トップレベルと全関数を合わせて、分岐先のラベルを含めて計256命令までです。名前は ASCII の英字または `_` で始まり、2文字目からは数字も使えます。
- `type` と `enum` の項目には `i64`、`u8`、`bool`、`string`、ほかの名前付きの型を使えます。同じ定義を再公開した型は同じ型です。定義元が異なると、名前と項目が同じでも型検査で止まります。公開する関数や型で使う名前付きの型も公開します。1つの型と、関数ごとの引数・変数・一時値の合計はそれぞれ256語までです。1語は8バイトです。
- `string` はリテラルや `concat` で作り、引数、戻り値、項目に使えます。文字列用の上限は現在 64 MiB 固定です。
- 項目の既定値や、名前付きの型の値全体を比較・表示する機能は今後の課題です。現在は `now.west.level` のように項目を取り出して比較・表示します。
- 入口にはトップレベルの文か、引数を取らない `fn main() -> void` のどちらかを使います。両方を書くと、最初のトップレベル文の位置に `mixed-main` が出ます。`main` は末尾に達するか `return;` を実行すると終了コード0で終わります。
- 値を返す `fn` と `pub fn` の引数は0〜4個で、引数と戻り値に名前付きの型も使えます。関数の末尾か、`if` と `else` の両方、または `match` の全ての枝に `return` を書きます。`if`・`else if`・`while`・`for`・`match` 文は24段まで入れ子にできます。再帰呼出しを見つけると、その位置を報告します。式を読むときの再帰は、括弧の中、引数、フィールドの値、更新元、`match` 式、添字、単項 `-` や `!` の後、二項演算の右辺に入るたびに1段と数え、24段までです。
  例えば `1+2*P{a:…}.a` では、`+` の右辺、`*` の右辺、フィールド `a` の初期値へ順に進むので、1回で3段を使います。`1` をこの形で8回囲むと24段です。中央を `(1)` にするともう1段必要になり、内側の数字の位置で `expression-depth` が出ます。
- 入力の誤りは `ribune-v1 error` と理由、該当するバイト位置で返します。コンパイラが結果を返したときの終了コードは成功・入力エラーともに0です。呼出し元は新しい作業フォルダで `ribune-v1 ok` と出力ファイルの両方を確認します。
