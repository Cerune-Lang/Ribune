"""Build Ribuné with Cerune, compare its emitted assembly, then run native programs."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
PIN = "e77c5e871e09905fcfc66beaec137b064bdf6d3d48ea42f162cb374af9224f37"
TARGETS = ("x86_64-pc-windows-msvc", "x86_64-unknown-linux-gnu")
ROUTES = ("native", "hir", "mir", "ssa", "vm")


def check(ok, message):
    if not ok:
        raise RuntimeError(message)


def run(*cmd, expect=0):
    result = subprocess.run(cmd, cwd=ROOT, stdin=subprocess.DEVNULL,
                            capture_output=True, timeout=90)
    if result.returncode != expect:
        raise RuntimeError(f"{cmd}: exit {result.returncode}, expected {expect}\n"
                           f"{result.stdout[-500:]!r}\n{result.stderr[-1200:]!r}")
    return result


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compile_at(compiler, native, route, case, source, target):
    directory = case / route
    directory.mkdir()
    (directory / "input.ceru").write_bytes(source)
    if route == "native":
        command = [native, "--cerune-runtime-v1", "--file-root", directory]
    else:
        command = [compiler, "project", "run", "ribune", "--manifest", "Cerune.toml",
                   "--allow-read", ROOT, "--route", route, "--permissions-sha256",
                   PIN, "--file-root", directory]
    result = run(*command, "--", target)
    check(not result.stderr, (case, route, result.stderr))
    path = directory / "program.s"
    return result.stdout, path.read_bytes() if path.exists() else None


def verify_case(compiler, clang, native, target, out, name, source, expected, stop=False):
    case = out / name
    case.mkdir()
    results = [compile_at(compiler, native, r, case, source, target) for r in ROUTES]
    for route, pair in zip(ROUTES, results):
        check(pair == results[0], f"{name} differs on {route}")
    status, assembly = results[0]
    check(assembly and status.startswith(f"ribune-v1 ok target={target} ".encode()), status)
    origins = re.findall(rb"^# rb (\d+) bytes=(\d+)\.\.(\d+)$", assembly, re.M)
    check(status.endswith(f"instructions={len(origins)}\n".encode()), status)
    for index, (number, start, end) in enumerate(origins):
        check(index == int(number) and 0 <= int(start) < int(end) <= len(source),
              f"{name} invalid origin {index}")
    if name == "harbour":
        check([source[int(a):int(b)] for _, a, b in origins] ==
              [b"15", b"15 + 5", b"15 + 5 - 3", b"print(15 + 5 - 3);",
               b"9", b"9 - 12", b"print(9 - 12);"], "origin mapping")
    path = case / "native" / "program.s"
    obj = case / "program.o"
    binary = case / ("check.exe" if sys.platform == "win32" else "check")
    run(clang, "--target=" + target, "-c", path, "-o", obj)
    run(clang, "--target=" + target, obj, "-o", binary)
    reference = run(compiler, "run", case / "native" / "input.ceru",
                    "--diagnostic-format", "runtime-v1", expect=int(stop))
    actual = run(binary, expect=int(stop))
    check(actual.stdout == reference.stdout == expected, (name, actual.stdout, reference.stdout))
    record = dict(case=name, source_sha256=hashlib.sha256(source).hexdigest(),
                  asm_sha256=digest(path), object_sha256=digest(obj),
                  instructions=len(origins), exit=actual.returncode,
                  stdout=actual.stdout.decode())
    if stop:
        original = re.search(rb"code=integer-overflow node=\d+ bytes=(\d+\.\.\d+)", reference.stderr)
        check(original is not None, reference.stderr)
        check(actual.stderr == b"ribune-v1 integer-overflow bytes=" + original[1] + b"\n",
              (actual.stderr, reference.stderr))
        record["overflow_bytes"] = original[1].decode()
    else:
        check(not actual.stderr and not reference.stderr, (actual.stderr, reference.stderr))
    print(name, len(origins), "instructions", "5 matching encodings", "exit", actual.returncode)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cerune", default="cerune")
    parser.add_argument("--clang", default="clang")
    parser.add_argument("--target", choices=TARGETS, required=True)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    compiler = shutil.which(args.cerune)
    clang = shutil.which(args.clang)
    check(compiler and clang, "cerune and clang are required")
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    version = run(compiler, "--version").stdout.decode().strip()
    check(digest(ROOT / "Cerune.permissions.toml") == PIN, "review file permissions")
    run(compiler, "project", "check", "--manifest", "Cerune.toml", "--allow-read", ROOT)
    run(compiler, "project", "test", "--manifest", "Cerune.toml",
        "--tests", "Cerune.test.toml", "--allow-read", ROOT)
    stage = out / "stage1"
    run(compiler, "project", "build", "native", "ribune", "--manifest", "Cerune.toml",
        "--allow-read", ROOT, "--target", args.target, "--linker", clang, "-o", stage)
    native = stage / ("program.exe" if sys.platform == "win32" else "program")
    report = dict(compiler=version, compiler_sha256=digest(Path(compiler)), target=args.target,
                  clang=run(clang, "--version").stdout.decode().splitlines()[0],
                  stage1_sha256=digest(native), routes=ROUTES, programs=[], rejected=[])
    cases = [
        ("harbour", (ROOT / "examples/harbour.ceru").read_bytes(), b"17\n-3\n", False),
        ("limits", b"print(0);print(9223372036854775807);print(0-9223372036854775807-1);",
         b"0\n9223372036854775807\n-9223372036854775808\n", False),
        ("full", b"print(1);" * 128, b"1\n" * 128, False),
        ("overflow", (ROOT / "examples/overflow.ceru").read_bytes(), b"7\n", True),
        ("underflow", "// 波\r\nprint(12);\r\nprint(0-9223372036854775807-2);print(99);".encode(),
         b"12\n", True),
    ]
    for name, source, output, stop in cases:
        report["programs"].append(verify_case(compiler, clang, native, args.target,
                                             out, name, source, output, stop))
    invalid = [
        ("empty", b"", "expected-print byte=0"),
        ("incomplete", b"print(8);print(1+);", "expected-integer byte=17"),
        ("range", b"print(9223372036854775808);", "literal-out-of-range byte=6"),
        ("trailing", b"print(1);.text", "expected-print byte=9"),
        ("unsupported", b"print(1*2);", "expected-operator-or-close-paren byte=7"),
        ("capacity", b"print(1);" * 129, "instruction-limit byte=1158"),
    ]
    for name, source, reason in invalid:
        case = out / name
        case.mkdir()
        for route in ROUTES:
            result = compile_at(compiler, native, route, case, source, args.target)
            check(result == (f"ribune-v1 error {reason}\n".encode(), None), (name, route, result[0]))
        report["rejected"].append(dict(case=name, reason=reason))
    # The input text is never an assembler template.
    comment = out / "comment"
    comment.mkdir()
    note = b"// .globl injected_label\nprint(5);"
    _, text = compile_at(compiler, native, "native", comment, note, args.target)
    check(text and b"injected_label" not in text, "copied a source comment to assembly")
    no_root = run(native, "host")
    check(no_root.stdout == b"ribune-v1 error invalid-target\n", no_root)
    missing = run(native)
    check(missing.stdout == b"ribune-v1 error expected-target\n", missing)
    occupied = out / "harbour" / "native"
    old = digest(occupied / "program.s")
    retry = run(native, "--cerune-runtime-v1", "--file-root", occupied, "--", args.target, expect=1)
    check(digest(occupied / "program.s") == old and not retry.stdout, "overwrote prior output")
    (out / "results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(version, args.target, "passed", len(cases), "programs,", len(invalid), "rejections")


if __name__ == "__main__":
    main()
