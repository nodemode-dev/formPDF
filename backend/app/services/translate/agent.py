from pathlib import Path

from app.services.pdf import actions, docs

from . import build, lib, projects
from .jobs import Quiet

SHOWN = 400


def _wants(args: dict) -> tuple[str, str]:
    if not args.get("target"):
        raise ValueError("Say which language to translate to, for example de.")
    return str(args.get("source") or "auto"), str(args["target"])


def open_project(path, args: dict, passwords) -> dict:
    source, target = _wants(args)
    path = Path(str(path))
    doc = path.stem if docs.valid(path.stem) and path.parent == docs.root() else None
    name = docs.meta(doc).get("name") if doc else path.name
    return projects.make(path, source, target, name=name or path.name, doc=doc, passwords=passwords)


def _line(s: dict) -> str:
    head = f"{s['id']} [{s['state']}{' ' + s['origin'] if s['origin'] else ''}{' locked' if s['locked'] else ''}] {s['source']}"
    return head + (f"\n    => {s['target']}" if s["target"] else "")


def read(path, *, args: dict | None = None, pages=None, passwords=None):
    args = args or {}
    if not args.get("target"):
        got = lib.status()
        langs = ", ".join(f"{r['id']} {r['name']}" for r in lib.languages()) if got["available"] else ""
        why = got["machine"]["why"]
        return "\n".join(x for x in (f"Languages: {langs}" if langs else got["why"], f"Models installed: {', '.join(got['models']) or 'none'}", why,
                                     "Give target (a language) to list the sentences of this PDF.") if x), got
    p = open_project(path, args, passwords)
    rows = projects.window(p, int(args.get("start") or 0), int(args.get("length") or SHOWN), args.get("status") or None)
    count = projects.counts(p)
    notes = [f"p{n['page']}: {n['text']}" for n in p["notes"]]
    head = (f"{p['name']}, {p['src']} to {p['tgt']}: {count['total']} sentences, {count['new']} with no translation, {count['draft']} drafts. "
            f"Showing {len(rows['segments'])} from {rows['from']} of {rows['total']}. {{1}} and the like are formatting: keep each one where its words go.")
    return "\n".join([head, *notes, *(_line(s) for s in rows["segments"])]), {"project": p["id"], "source": p["src"], "target": p["tgt"], **count, **rows}


def copy(src, out, *, args: dict | None = None, pages=None, passwords=None) -> dict:
    args = args or {}
    p = open_project(src, args, passwords)
    if args.get("xliff"):
        projects.from_xliff(p, Path(str(args["xliff"])).expanduser().read_bytes())
    texts = args.get("texts")
    unknown = []
    if isinstance(texts, dict):
        texts = [{"id": k, "text": v} for k, v in texts.items()]
    for t in texts if isinstance(texts, list) else []:
        body = {"target": str(t.get("text") if t.get("text") is not None else t.get("target") or "")}
        try:
            projects.patch(p, str(t.get("id")), {**body, **({"state": "draft"} if body["target"].strip() else {})}, origin="import", keep=False)
        except projects.NotFound:
            unknown.append(str(t.get("id")))
        except projects.Locked:
            continue
    projects.save(p)
    done = projects.pretranslate(p, Quiet(args.get("__say")), memory=args.get("memory") is not False, machine=args.get("machine") is not False)
    if done["why"] and not any(s["target"].strip() for s in p["segments"]):
        raise ValueError(f"Nothing is translated, so there is no copy to make. {done['why']}")
    got = build.build(p, Path(str(src)), Path(str(out)), passwords=passwords, shrink=float(args.get("shrink") or build.SHRINK))
    issues = [i for i in projects.check(p)["issues"] if i["rule"] != "empty"]
    left = got["untranslated"]
    say = [f"{got['pages']} page{'s' if got['pages'] != 1 else ''}, {len(p['segments'])} sentences: {done['memory'] + done['fuzzy']} from the memory and {done['machine']} from the machine this time."]
    if left:
        say.append(f"{len(left)} sentences have no translation and keep their own words ({', '.join(left[:12])}{' and more' if len(left) > 12 else ''})." + (f" {done['why']}" if done["why"] else ""))
    if got["kept"]:
        say.append("The translation left out what these codes stand for, so the copy has it at the end of the sentence: " + "; ".join(f"p{k['page']} {k['segments'][0]} {k['text']}" for k in got["kept"]) + ".")
    if unknown:
        say.append(f"No such sentence: {', '.join(unknown[:12])}.")
    for page in got["misfitPages"]:
        say.append(f"Page {page}: text does not fit at {round(100 * got['shrink'])}% of its size in " + "; ".join(f"{m['segments'][0]} \"{m['text'][:40]}\" ({m['over']:g} pt over)" for m in got["misfits"] if m["page"] == page) + ".")
    if got["missing"]:
        say.append(f"No installed font draws: {got['missing']}")
    if got["signaturesLeftOut"]:
        say.append("The copy leaves the signatures out, because they sign the original.")
    say += [f"p{n['page']}: {n['text']}" for n in got["notes"][:12]]
    if issues:
        say.append(f"{len(issues)} things to check: " + "; ".join(f"{i['id']} {i['message']}" for i in issues[:12]))
    return {"pages": got["pages"], "say": " ".join(say), "misfits": got["misfits"], "untranslated": left, "kept": got["kept"], "issues": issues, "project": p["id"]}


def xliff(src, out, *, args: dict | None = None, pages=None, passwords=None) -> dict:
    p = open_project(src, args or {}, passwords)
    Path(str(out)).write_bytes(projects.to_xliff(p))
    return {"sentences": len(p["segments"]), "project": p["id"]}


_FROM = actions.Field("source", "Translate from", default="auto", hint="A language such as en; auto guesses it")
_TO = actions.Field("target", "Translate to", hint="A language such as de, fr or ja")
actions.register(actions.Action("translation", "read", "List sentences to translate", words=("translate", "segments", "localise", "languages"), fields=(_FROM, _TO), run=read))
actions.register(actions.Action("translate", "export", "Make a translated copy", "translated", ("translate", "translation", "localise", "language"),
                                fields=(_FROM, _TO, actions.Field("machine", "Translate by machine what the memory lacks", "bool", True),
                                        actions.Field("shrink", "Smallest text size, as a share", "number", build.SHRINK, hint="Text that still does not fit is listed page by page")),
                                run=copy))
actions.register(actions.Action("to_xliff", "export", "Export sentences as XLIFF", "sentences", ("xliff", "translation exchange", "cat tool"), ".xlf", fields=(_FROM, _TO), run=xliff))
