"""Licence texts kept in the repository for packages whose published copy ships none.

Each folder setup/licence_texts/<kind>/<name>-<version>/ holds the upstream licence
files (or a text reconstructed from the SPDX standard text when no file exists
upstream) and a SOURCE.txt that names where each file came from.
"""
import os
from typing import Dict, List, Optional, Tuple

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "licence_texts")
SOURCE = "SOURCE.txt"
KINDS = ("crate", "python", "npm")
Key = Tuple[str, str, str]


def folder(kind: str, name: str, version: str) -> str:
    return os.path.join(ROOT, kind, f"{name}-{version}")


def available() -> List[Key]:
    found = []
    for kind in KINDS:
        base = os.path.join(ROOT, kind)
        if not os.path.isdir(base):
            continue
        for entry in sorted(os.listdir(base)):
            name, sep, version = entry.rpartition("-")
            if sep and os.path.isfile(os.path.join(base, entry, SOURCE)):
                found.append((kind, name, version))
    return found


def _read(path: str) -> str:
    with open(path, encoding="utf-8", errors="replace") as handle:
        return handle.read()


def _fields(source: str) -> Dict[str, str]:
    fields: Dict[str, str] = {}
    for line in source.splitlines():
        key, sep, value = line.partition(": ")
        if sep and key in ("Repository", "Ref", "Declared licence", "Standard text") and key not in fields:
            fields[key] = value.strip()
    return fields


def note(kind: str, source: str) -> str:
    what = "published crate" if kind == "crate" else "distribution"
    first = source.splitlines()[0].strip() if source.strip() else ""
    fields = _fields(source)
    if first.startswith("reconstructed"):
        return (f"The {what} carries no licence file and none exists upstream; the text below is reconstructed from "
                f"the SPDX {fields.get('Declared licence', 'standard')} text ({fields.get('Standard text', 'spdx/license-list-data')}) "
                "with the holders its metadata names. SOURCE.txt gives the details.")
    return (f"The {what} carries no licence file; the texts below are the upstream files from "
            f"{fields.get('Repository', 'its repository')} at {fields.get('Ref', 'the published ref')}, "
            "and SOURCE.txt names each file and ref.")


def texts(kind: str, name: str, version: str) -> Optional[Tuple[List[Tuple[str, str]], str]]:
    base = folder(kind, name, version)
    source_path = os.path.join(base, SOURCE)
    if not os.path.isfile(source_path):
        return None
    names = sorted(entry for entry in os.listdir(base) if entry != SOURCE and os.path.isfile(os.path.join(base, entry)))
    source = _read(source_path)
    files = [(entry, _read(os.path.join(base, entry))) for entry in names] + [(SOURCE, source)]
    return files, note(kind, source)
