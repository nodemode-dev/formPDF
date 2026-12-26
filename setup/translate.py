#!/usr/bin/env python3
"""Translation from the command line: ./formpdf translate <command>.

  status                                       what is installed and what is missing
  languages                                    the languages and their codes
  models                                       the translation models, their size and licence
  install MODEL | remove MODEL                 download or delete a model
  copy FILE --to LANG [--from LANG] [--out F]  write a translated copy of a PDF beside it (or to --out)
       [--xliff F] [--shrink 0.8] [--no-machine]
  sentences FILE --to LANG [--from LANG]       list a PDF's sentences and their translations
  xliff FILE --to LANG [--from LANG] --out F   write the sentences as XLIFF
  memory import F | export F [--from --to]     the translation memory as TMX
  terms import F | export F [--from --to]      the terms from TBX or CSV, or to TBX
"""
import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
os.environ.setdefault("FORMPDF_DATA_DIR", str(Path.home() / "Formpdf"))
CALLER = Path(os.environ.get("FORMPDF_CALLER_DIR") or os.getcwd())


def here(p: str) -> Path:
    path = Path(p).expanduser()
    return path if path.is_absolute() else (CALLER / path).resolve()


def fail(text: str) -> int:
    print(f"[formpdf] {text}", file=sys.stderr)
    return 1


def free(path: Path) -> Path:
    n, base = 2, path
    while path.exists():
        path = base.with_name(f"{base.stem} ({n}){base.suffix}")
        n += 1
    return path


def tell(job) -> None:
    if sys.stderr.isatty() and job.total:
        print(f"\r{job.text or 'Working'} {job.done * 100 // job.total}%  ", end="", file=sys.stderr, flush=True)


def parse() -> argparse.Namespace:
    ap = argparse.ArgumentParser(prog="./formpdf translate", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("status", "languages", "models", "install", "remove", "copy", "sentences", "xliff", "memory", "terms"))
    ap.add_argument("names", nargs="*")
    ap.add_argument("--to", default="")
    ap.add_argument("--from", dest="source", default="")
    ap.add_argument("--out")
    ap.add_argument("--xliff", dest="filled")
    ap.add_argument("--shrink", type=float)
    ap.add_argument("--no-machine", action="store_true")
    return ap.parse_args()


def run(a: argparse.Namespace) -> int:
    from app.routers.mcp import access
    from app.services.translate import agent, lib, termbase
    from app.services.translate.jobs import Quiet

    engine = lib.part("engine")
    if a.command == "status":
        got = lib.status()
        print(f"formtranslate {got['library']}\nMachine translation: {'ready' if got['machine']['ready'] else got['machine']['why']}")
        print(f"Models: {', '.join(got['models']) or 'none'}\nMemory: {got['memory']} sentences\nTerms: {got['terms']}")
        return 0
    if a.command == "languages":
        print("\n".join(f"{r['id']:6} {r['name']}" for r in lib.languages()))
        return 0
    if a.command == "models":
        for m in lib.models():
            print(f"{'*' if m['installed'] else ' '} {m['id']:14} {m['size'] // 1_000_000:5} MB  {m['licence']:11} {m['title']}")
        return 0
    if not a.names:
        return fail(f"{a.command} needs {'a model' if a.command in ('install', 'remove') else 'import or export and a file' if a.command in ('memory', 'terms') else 'a PDF'}")
    mode = access()
    if mode == "blocked" or (mode != "allowed" and a.command != "sentences"):
        return fail("the command line counts as an outside agent. To let it write, set Agent access to Allowed in formpdf's window: Preferences, Plugins, Outside Agents.")
    if a.command in ("install", "remove"):
        if a.command == "remove":
            engine.remove(a.names[0], lib.home())
        else:
            job = Quiet(tell)
            job.text = "Downloading"
            engine.install(a.names[0], lib.home(), job.progress)
        print(f"{a.names[0]} {'removed' if a.command == 'remove' else 'installed'}")
        return 0
    if a.command in ("memory", "terms"):
        if len(a.names) != 2 or a.names[0] not in ("import", "export"):
            return fail(f"{a.command} import FILE, or {a.command} export FILE")
        path, src, tgt = here(a.names[1]), a.source or None, a.to or None
        if a.names[0] == "export":
            store = lib.memory() if a.command == "memory" else lib.terms()
            path = free(path)
            n = store.export_tmx(str(path), src, tgt) if a.command == "memory" else store.export_tbx(str(path), [t for t in (src, tgt) if t] or None)
            print(f"Wrote {path} ({n})")
            return 0
        with open(path, "rb") as fh:
            got = lib.memory().import_tmx(fh, src, tgt) if a.command == "memory" else termbase.load(fh, path.name, a.source, a.to)
        print(", ".join(f"{k} {v}" for k, v in got.items() if isinstance(v, int)))
        return 0
    file = here(a.names[0])
    if not file.is_file():
        return fail(f"{file} does not exist")
    if not a.to:
        return fail("say which language to translate to, for example --to de")
    args = {"target": a.to, "source": a.source or "auto", "machine": not a.no_machine, "shrink": a.shrink, "xliff": str(here(a.filled)) if a.filled else None, "__say": tell}
    if a.command == "sentences":
        print(agent.read(file, args={**args, "length": 100000})[0])
        return 0
    if a.command == "xliff":
        out = free(here(a.out) if a.out else file.with_name(f"{file.stem}.{a.to}.xlf"))
        print(f"Wrote {out} ({agent.xliff(file, out, args=args)['sentences']} sentences)")
        return 0
    out = free(here(a.out) if a.out else file.with_name(f"{file.stem}.{a.to}.pdf"))
    got = agent.copy(file, out, args=args)
    print(f"Wrote {out}. {got['say']}")
    return 0


def main() -> int:
    a = parse()
    try:
        return run(a)
    except (ValueError, RuntimeError, OSError) as err:
        return fail(str(err))


if __name__ == "__main__":
    sys.exit(main())
