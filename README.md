# Ribuné

[English](README.en.md)

Ribuné（アプリの登録名 `ribune`）は、Cerune で書いた小さなコンパイラです。Cerune の一部の構文を読み取り、Windows と Linux 向けに x86-64 のアセンブリを生成します。命令には元のソースのバイト位置が残るので、式がどんな命令に変わったかをたどれます。

## 最初の一歩

[Cerune v0.12.0](https://github.com/Cerune-Lang/Cerune/releases/tag/v0.12.0) を用意し、このリポジトリのルートで次のコマンドを実行します。Linux のシェルと Windows のコマンドプロンプトで使えます。

```sh
cerune run src/main.ceru -- --check < examples/beacons.ceru
```

```text
ribune-v1 checked instructions=58
```

Cerune が [Ribuné](src/main.ceru) を動かし、Ribuné が標準入力から[灯りを数えるプログラム](examples/beacons.ceru)を読みます。`--check` では名前、型、分岐先を調べます。58は分岐先のラベル10個を含む内部命令数です。

| 次に試すこと | 手順 |
| --- | --- |
| 実行ファイルを作る | [港の例](docs/examples.ja.md)で Ribuné をビルドし、生成した `program.s` を Clang で組み立ててリンクします。実行すると `17` と `-3` が出ます。 |
| Ribuné 自身を調べる | [実行・変換・観測](docs/routes.ja.md)で、同じコンパイラを複数の経路で動かし、生成物を確かめます。 |
| 結果を確かめる | [検証ガイド](docs/verification.ja.md)で、生成した命令、実行結果、失敗した式の位置を照合します。 |

## セルフホストへの進み具合

現在は Cerune で第1世代の Ribuné をビルドします。この第1世代は、[関数呼出しで使うスタックの大きさを求める処理](src/layout.ceru)など、Ribuné 自身の7モジュールにある17関数と型定義を再コンパイルできます。目標は、自分のソースをすべて読んで次の Ribuné をビルドできるようになることです。

| プロジェクト | Ribuné での役割 |
| --- | --- |
| [Cerune](https://github.com/Cerune-Lang/Cerune) | [CI](.github/workflows/native.yml) で v0.11.0 と v0.12.0 から第1世代を作り、両方が同じ入力に対して選ぶ命令を比べます。 |
| [Sashimi](https://github.com/Cerune-Lang/Sashimi) | 命令から機械語のバイト列を作り、Clang が組み立てた結果と照合します。 |
| [Symnexa](https://github.com/Cerune-Lang/Symnexa) | 分岐や関数呼出しの命令から移動先までの距離を計算します。 |
| [Ouroboros](https://github.com/Cerune-Lang/Cerune/issues/249) | どのコンパイラがどの世代を作ったかを記録し、複数の経路で結果を照合する計画です。 |

## ライセンス

[MIT](LICENSE-MIT) または [Apache-2.0](LICENSE-APACHE) を選べます。
