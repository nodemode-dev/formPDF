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
import asyncio
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
os.environ.setdefault("FORMPDF_DATA_DIR", str(Path.home() / "Formpdf"))
CALLER = Path(os.environ.get("FORMPDF_CALLER_DIR") or os.getcwd())
OUTSIDE = "{} is outside the folders agents may use. Use formpdf's Agent folder ({}), its Exports folder or a folder in agentFolders."


def here(p: str) -> Path:
    path = Path(p).expanduser()
    return path if path.is_absolute() else (CALLER / path).resolve()


def fail(text: str) -> int:
    print(f"[formpdf] {text}", file=sys.stderr)
    return 1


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
    from app.routers import mcp
    from app.services import agent_paths
    from app.services.translate import lib, termbase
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
    if a.command in ("copy", "sentences", "xliff"):
        return on_pdf(mcp, a)
    if mcp.access() != "allowed":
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
            to = agent_paths.target(path, False)
            if not agent_paths.inside(to.final):
                return fail(OUTSIDE.format(to.final, agent_paths.agent_dir()))
            work = agent_paths.new_work_dir()
            try:
                made = work / to.final.name
                n = store.export_tmx(str(made), src, tgt) if a.command == "memory" else store.export_tbx(str(made), [t for t in (src, tgt) if t] or None)
                print(f"Wrote {agent_paths.place(made, to)} ({n})")
            finally:
                agent_paths.drop_work_dir(work)
            return 0
        if not agent_paths.inside(path):
            return fail(OUTSIDE.format(path, agent_paths.agent_dir()))
        with os.fdopen(agent_paths.open_checked(path, agent_paths.granted()), "rb") as fh:
            got = lib.memory().import_tmx(fh, src, tgt) if a.command == "memory" else termbase.load(fh, path.name, a.source, a.to)
        print(", ".join(f"{k} {v}" for k, v in got.items() if isinstance(v, int)))
        return 0
    return 2


def on_pdf(mcp, a: argparse.Namespace) -> int:
    """These go through the pdf tool agents use, so access and the folders agents may use are the same rule, not a copy of it."""
    file = here(a.names[0])
    if not a.to:
        return fail("say which language to translate to, for example --to de")
    args = {"path": str(file), "target": a.to, "source": a.source or "auto"}
    if a.command == "sentences":
        args.update(action="translation", length=100000)
    else:
        args.update(action="translate" if a.command == "copy" else "to_xliff",
                    out=str(here(a.out) if a.out else file.with_name(f"{file.stem}.{a.to}.{'pdf' if a.command == 'copy' else 'xlf'}")))
    if a.command == "copy":
        args.update({"machine": not a.no_machine}, **({"shrink": a.shrink} if a.shrink else {}), **({"xliff": str(here(a.filled))} if a.filled else {}))
    res = asyncio.run(mcp.call_tool(mcp.Agent("cli", "formpdf translate"), "pdf", args))
    text = "\n".join(part["text"] for part in res.get("content", []) if part.get("type") == "text")
    if res.get("isError"):
        return fail(text)
    print(text)
    return 0


def main() -> int:
    a = parse()
    try:
        return run(a)
    except (ValueError, RuntimeError, OSError) as err:
        return fail(str(err))


if __name__ == "__main__":
    sys.exit(main())
