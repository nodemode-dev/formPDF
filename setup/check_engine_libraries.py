"""Stops a release build whose translation and speech engine holds Intel's libraries.

    python setup/check_engine_libraries.py

ctranslate2's own wheels for x86_64 hold Intel's Math Kernel Library, and on Windows and Intel Macs Intel's OpenMP
library, under licences of Intel's own. install-desktop puts in formai-binaries' build, which has neither.
"""

import importlib.util
import sys
from pathlib import Path

NAMES = ("iomp5", "mkl")
WORDS = b"Math Kernel Library"
BINARY = (".so", ".dylib", ".dll", ".pyd")


def folders() -> list[Path]:
    spec = importlib.util.find_spec("ctranslate2")
    if spec is None or not spec.origin:
        return []
    package = Path(spec.origin).parent
    return [package, *package.parent.glob("ctranslate2.libs")]


def found() -> list[str]:
    said = []
    for folder in folders():
        for path in sorted(p for p in folder.rglob("*") if p.is_file() and any(part in BINARY for part in p.suffixes)):
            if any(name in path.name.lower() for name in NAMES) or WORDS in path.read_bytes():
                said.append(str(path))
    return said


if __name__ == "__main__":
    held = found()
    if held:
        print("The translation and speech engine installed here holds Intel's libraries, which this app does not carry:", *held, sep="\n  ", file=sys.stderr)
        print("The build without them needs Python 3.12. Install it, delete backend/venv, then run install and install-desktop again.", file=sys.stderr)
        sys.exit(1)
    if folders():
        print("the translation and speech engine holds nothing of Intel's")
