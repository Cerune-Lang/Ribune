# Ribuné

[日本語](README.md)

Ribuné (registered application name `ribune`) is a small compiler written in Cerune. It translates a subset of Cerune into x86-64 assembly for Windows and Linux. Each instruction carries source byte offsets so you can trace it back to the expression that produced it.

## Try it

Install [Cerune v0.12.0](https://github.com/Cerune-Lang/Cerune/releases/tag/v0.12.0). From the repository root, run this command in a Linux shell or Windows Command Prompt.

```sh
cerune run src/main.ceru -- --check < examples/beacons.ceru
```

```text
ribune-v1 checked instructions=58
```

Cerune runs [Ribuné](src/main.ceru), which reads a [program that counts lights](examples/beacons.ceru) from standard input. The `--check` option checks names, types and branch targets. The 58 internal operations include ten labels.

| Next step | Guide |
| --- | --- |
| Build an executable | [The harbour example](docs/examples.en.md) shows how to build Ribuné, then assemble and link its `program.s` with Clang. The program prints `17` and `-3`. |
| Inspect Ribuné itself | [Execution, code generation and observation](docs/routes.en.md) shows how to run the compiler through different Cerune routes and inspect the outputs. |
| Check the results | [Verification](docs/verification.en.md) covers generated instructions, program output and source locations of failing expressions. |

## Progress toward self-hosting

Cerune currently builds the first generation of Ribuné (stage 1). Ribuné can already recompile seventeen functions and type definitions from seven of its own modules, including the [stack frame calculations](src/layout.ceru) used on function calls. Building the entire compiler with stage 1 is the next milestone.

| Project | How it contributes |
| --- | --- |
| [Cerune](https://github.com/Cerune-Lang/Cerune) | [CI](.github/workflows/native.yml) builds stage 1 with v0.11.0 and v0.12.0 and compares the instructions both compilers select for identical input. |
| [Sashimi](https://github.com/Cerune-Lang/Sashimi) | Encodes instructions for comparison with the machine code Clang assembles. |
| [Symnexa](https://github.com/Cerune-Lang/Symnexa) | Calculates the distance from a branch or call to its destination. |
| [Ouroboros](https://github.com/Cerune-Lang/Cerune/issues/249) | Plans to track which compiler built each generation and compare results across routes. |

## License

[MIT](LICENSE-MIT) or [Apache-2.0](LICENSE-APACHE).
