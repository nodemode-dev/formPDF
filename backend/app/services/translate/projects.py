import json
import re
import threading
import time
import uuid
from collections import defaultdict
from pathlib import Path

from app.services.pdf import docs

from . import lib, segments

STATES = ("new", "draft", "translated", "reviewed", "approved")
DONE = STATES[2:]
FUZZY = 0.75
BATCH = 16
SAVE_EVERY = 5.0
_lock = threading.RLock()
_held: dict[str, dict] = {}


class NotFound(KeyError):
    pass


class Locked(ValueError):
    pass


def _dir() -> Path:
    p = lib.home() / "projects"
    p.mkdir(parents=True, exist_ok=True)
    return p


def _file(pid: str) -> Path:
    if not re.fullmatch(r"tr_[0-9a-f]{12}", pid or ""):
        raise NotFound(pid)
    return _dir() / f"{pid}.json"


def save(p: dict) -> None:
    with _lock:
        p["updated"] = time.time()
        path = _file(p["id"])
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(p, ensure_ascii=False), encoding="utf-8")
        tmp.replace(path)
        _held[str(path)] = p


def get(pid: str) -> dict:
    path = _file(pid)
    with _lock:
        held = _held.get(str(path))
        if held is not None and path.is_file():
            return held
        try:
            p = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raise NotFound(pid) from None
        _held[str(path)] = p
        while len(_held) > 8:
            _held.pop(next(iter(_held)))
        return p


def remove(pid: str) -> None:
    path = _file(pid)
    with _lock:
        _held.pop(str(path), None)
        if not path.is_file():
            raise NotFound(pid)
        path.unlink()


def everything(doc: str | None = None) -> list[dict]:
    root = sha = None
    if doc:
        root = docs.meta(doc).get("root") or doc
        try:
            sha = docs._digest(docs.path_of(doc))
        except KeyError:
            pass
    out = []
    for path in _dir().glob("tr_*.json"):
        try:
            p = get(path.stem)
        except NotFound:
            continue
        if not doc or p.get("root") == root or p.get("sha256") == sha:
            out.append(p)
    return sorted(out, key=lambda p: -p.get("updated", 0))


def counts(p: dict) -> dict:
    by = {s: 0 for s in STATES}
    words = left = 0
    for s in p["segments"]:
        by[s["state"]] += 1
        n = len(lib.part("memory").tokens(segments.CODE.sub("", s["source"]), p["src"])) if s.get("words") is None else s["words"]
        s["words"] = n
        words += n
        left += n if s["state"] == "new" else 0
    total = len(p["segments"])
    return {**by, "total": total, "words": words, "wordsLeft": left, "percent": round(100 * sum(by[s] for s in DONE) / total) if total else 0}


def public(p: dict) -> dict:
    return {k: p.get(k) for k in ("id", "name", "doc", "root", "src", "tgt", "model", "pages", "created", "updated", "notes", "built")} | {
        "counts": counts(p), "total": len(p["segments"]), "rtl": lib.is_rtl(p["tgt"]), "stale": _stale(p)}


def _stale(p: dict) -> bool:
    try:
        return bool(p.get("doc")) and not (docs.root() / f"{p['doc']}.pdf").is_file()
    except OSError:
        return False


def shown(s: dict) -> dict:
    return {k: s.get(k) for k in ("id", "source", "target", "state", "origin", "score", "note", "locked", "page", "para")} | {
        "codes": {n: {k: v for k, v in c.items() if k in ("kind", "pair", "equiv", "subtype")} for n, c in (s.get("codes") or {}).items()}}


def window(p: dict, start: int = 0, count: int = 200, state: str | None = None, page: int | None = None, text: str | None = None) -> dict:
    rows = p["segments"]
    if state:
        rows = [s for s in rows if s["state"] in state.split(",")]
    if page:
        rows = [s for s in rows if s["page"] == page]
    if text:
        want = text.casefold()
        rows = [s for s in rows if want in s["source"].casefold() or want in s["target"].casefold()]
    start, count = max(0, start), max(1, min(2000, count))
    return {"from": start, "total": len(rows), "segments": [shown(s) for s in rows[start:start + count]]}


def _source_language(path, value, passwords) -> str:
    if str(value or "auto").strip().lower() not in ("", "auto"):
        return lib.tag(value, "src")
    detect = getattr(lib.part("engine"), "detect", None)
    text = segments.sample(path, passwords)
    if detect is None or not text:
        raise ValueError("formpdf could not tell which language this PDF is written in. Say it with src.")
    found = detect(text)
    code = found.get("language") if isinstance(found, dict) else found
    if not code:
        raise ValueError("formpdf could not tell which language this PDF is written in. Say it with src.")
    return lib.tag(code, "src")


def make(path: Path, src, tgt, *, name: str, doc: str | None = None, passwords: list[str] | None = None, model: str = "", progress=None, cancelled=lambda: False) -> dict:
    """The project for this PDF and language pair: the one already there, brought up to date with the PDF, or a new one."""
    tgt = lib.tag(tgt, "tgt")
    src = _source_language(path, src, passwords)
    if src.lower() == tgt.lower():
        raise ValueError("The two languages are the same.")
    sha = docs._digest(path)
    root = (docs.meta(doc).get("root") or doc) if doc else None
    old = next((p for p in everything() if p["src"] == src and p["tgt"] == tgt and (p.get("sha256") == sha or (root and p.get("root") == root))), None)
    if old is not None and old.get("sha256") == sha:
        if (doc and old.get("doc") != doc) or (model and old.get("model") != model):
            old.update(**({"doc": doc, "root": root, "name": name} if doc else {}), model=model or old.get("model") or "")
            save(old)
        return old
    got = segments.extract(path, src, passwords, progress, cancelled)
    now = time.time()
    p = {"v": 1, "id": old["id"] if old else f"tr_{uuid.uuid4().hex[:12]}", "name": name, "doc": doc, "root": root, "sha256": sha, "src": src, "tgt": tgt,
         "model": model or (old or {}).get("model") or "",
         "created": old["created"] if old else now, "built": None, **got}
    if old:
        _carry(old, p)
    save(p)
    return p


def _carry(old: dict, new: dict) -> None:
    kept: dict[str, list[dict]] = defaultdict(list)
    for s in old["segments"]:
        kept[s["source"]].append(s)
    for s in new["segments"]:
        found = kept.get(s["source"])
        if not found:
            continue
        was = next((f for f in found if f["id"] == s["id"]), found[0])
        if len(found) > 1:
            found.remove(was)
        s.update({k: was[k] for k in ("target", "state", "origin", "score", "note", "locked")})


def neighbours(p: dict, at: int) -> dict:
    segs = p["segments"]
    return {"before": segs[at - 1]["source"] if at else "", "after": segs[at + 1]["source"] if at + 1 < len(segs) else ""}


def index(p: dict) -> dict[str, int]:
    return {s["id"]: i for i, s in enumerate(p["segments"])}


def _learn(p: dict, at: int, who: str = "") -> None:
    s = p["segments"][at]
    if s["target"].strip() and s["state"] in DONE and s["origin"] != "memory":
        lib.memory().add(s["source"], s["target"], p["src"], p["tgt"], {**neighbours(p, at), "document": p["name"], **({"who": who} if who else {})})


def patch(p: dict, sid: str, body: dict, *, origin: str = "person", who: str = "", spread: bool = True, keep: bool = True) -> dict:
    with _lock:
        at = index(p).get(sid)
        if at is None:
            raise NotFound(sid)
        s = p["segments"][at]
        if "locked" in body:
            s["locked"] = bool(body["locked"])
        if s["locked"] and ("target" in body or "state" in body):
            raise Locked("This segment is locked. Unlock it to change it.")
        if body.get("state") is not None and body["state"] not in STATES:
            raise ValueError(f"state is one of {', '.join(STATES)}")
        if "note" in body:
            s["note"] = str(body["note"] or "")[:4000]
        changed = False
        if "target" in body:
            text = str(body["target"] or "").replace("\r", " ").replace("\n", " ")[:20000]
            changed = text != s["target"]
            if changed:
                s.update(target=text, origin=origin if text.strip() else None, score=None)
                s["state"] = ("translated" if text.strip() else "new") if body.get("state") is None else s["state"]
        if body.get("state") is not None:
            if body["state"] != "new" and not s["target"].strip():
                raise ValueError("A segment with no translation stays new.")
            s["state"] = body["state"]
            if body["state"] == "new" and "target" not in body:
                s.update(target="", origin=None, score=None)
        also = []
        if ("target" in body or "state" in body) and s["state"] in DONE:
            if s["origin"] == "machine":
                s["origin"] = "person"
            _learn(p, at, who)
            if spread:
                for other in p["segments"]:
                    if other is not s and other["source"] == s["source"] and not other["locked"] and other["target"] != s["target"] and (
                            other["state"] == "new" or (other["state"] == "draft" and other["origin"] in ("machine", "memory"))):
                        other.update(target=s["target"], state="translated", origin="memory", score=1.0)
                        also.append(shown(other))
        if keep:
            save(p)
        return {**shown(s), "also": also}


def pretranslate(p: dict, job, *, memory: bool = True, machine: bool = True, floor: float = FUZZY, overwrite: bool = False, only: list[str] | None = None) -> dict:
    src, tgt = p["src"], p["tgt"]
    want = set(only) if only else None
    todo = [i for i, s in enumerate(p["segments"]) if not s["locked"] and (want is None or s["id"] in want)
            and (s["state"] == "new" or (overwrite and s["state"] == "draft" and s["origin"] in ("machine", "memory")))]
    job.progress(0, len(todo), "Looking in the memory")
    done = {"memory": 0, "fuzzy": 0, "machine": 0, "apart": 0, "left": 0, "why": ""}
    rest: list[int] = []
    last = time.monotonic()
    mem = lib.memory() if memory else None
    for n, i in enumerate(todo):
        if job.cancelled():
            break
        s = p["segments"][i]
        hits = mem.lookup(s["source"], src, tgt, limit=1, floor=floor, **neighbours(p, i)) if mem is not None else []
        if hits:
            score = hits[0]["score"]
            with _lock:
                if s["state"] == "new" or overwrite:
                    s.update(target=segments.own_codes(hits[0]["target"], s["source"]), origin="memory", score=score, state="translated" if score >= 1 else "draft")
            done["memory" if score >= 1 else "fuzzy"] += 1
        else:
            rest.append(i)
        job.progress(n + 1 - len(rest), len(todo))
    if rest and machine and p.get("model") != "none" and not job.cancelled():
        ready = lib.machine()
        if not ready["ready"]:
            done["why"] = ready["why"]
        else:
            engine, terms = lib.part("engine"), lib.terms()
            same: dict[str, list[int]] = defaultdict(list)
            for i in rest:
                same[p["segments"][i]["source"]].append(i)
            texts = list(same)
            for start in range(0, len(texts), BATCH):
                if job.cancelled():
                    break
                part = texts[start:start + BATCH]
                try:
                    got = engine.translate(part, src, tgt, lib.home(), terms=terms, cancelled=job.cancelled, prefer=p.get("model") or "")
                except engine.TranslateError as err:
                    done["why"] = "" if job.cancelled() else str(err)
                    break
                with _lock:
                    for text, answer in zip(part, got):
                        for i in same[text]:
                            s = p["segments"][i]
                            if not (answer.get("target") or "").strip() or s["locked"] or not (s["state"] == "new" or overwrite):
                                continue
                            s.update(target=answer["target"], origin="machine", score=None, state="draft")
                            done["machine"] += 1
                            done["apart"] += answer.get("placeholders") == "apart"
                job.progress(done["memory"] + done["fuzzy"] + done["machine"], len(todo), "Translating")
                if time.monotonic() - last > SAVE_EVERY:
                    save(p)
                    last = time.monotonic()
    done["left"] = sum(1 for s in p["segments"] if s["state"] == "new")
    save(p)
    return {**done, "project": public(p)}


def suggest(p: dict, sid: str, limit: int = 5) -> dict:
    """What the memory and the machine would say for one segment, without changing it."""
    at = index(p).get(sid)
    if at is None:
        raise NotFound(sid)
    source = p["segments"][at]["source"]
    out = [{"target": segments.own_codes(h["target"], source), "source": h["source"], "origin": "memory", "score": h["score"]}
           for h in lib.memory().lookup(source, p["src"], p["tgt"], limit=limit, **neighbours(p, at))]
    ready = lib.machine()
    why = ready["why"]
    if ready["ready"] and p.get("model") != "none":
        engine = lib.part("engine")
        try:
            got = engine.translate([source], p["src"], p["tgt"], lib.home(), alternatives=3, terms=lib.terms(), prefer=p.get("model") or "")[0]
            seen = {o["target"] for o in out}
            out += [{"target": t, "source": "", "origin": "machine", "score": None} for t in (got["target"], *got["alternatives"]) if t.strip() and t not in seen]
        except engine.TranslateError as err:
            why = str(err)
    return {"suggestions": out, "why": why}


def check(p: dict) -> dict:
    rows = [s for s in p["segments"] if not s["locked"]]
    pages = {s["id"]: s["page"] for s in p["segments"]}
    found = lib.part("checks").run(rows, lib.terms(), p["src"], p["tgt"])
    return {"count": len(found), "issues": [{**f, "page": pages.get(f["id"])} for f in found]}


def to_xliff(p: dict) -> bytes:
    keep = ("id", "source", "target", "state", "origin", "score", "note", "locked")
    segs = [{**{k: s[k] for k in keep}, "codes": {n: {k: v for k, v in c.items() if k != "style"} for n, c in (s.get("codes") or {}).items()}} for s in p["segments"]]
    return lib.part("exchange").write_xliff({"src": p["src"], "tgt": p["tgt"], "document": p["name"], "segments": segs})


def _renumbered(theirs: str, ours: str, target: str) -> str | None:
    if theirs == ours:
        return target
    plain = lib.part("memory").normalise
    if plain(segments.CODE.sub(" ", theirs)) != plain(segments.CODE.sub(" ", ours)):
        return None
    a, b = segments.CODE.findall(theirs), segments.CODE.findall(ours)
    if len(a) != len(b):
        return target if not a else None
    to = dict(zip(a, b))
    return segments.CODE.sub(lambda m: f"{{{to.get(m.group(1), m.group(1))}}}", target)


def from_xliff(p: dict, data: bytes) -> dict:
    doc = lib.part("exchange").read_xliff(data)
    for side in ("src", "tgt"):
        if doc.get(side) and not lib.part("memory").fits(doc[side], p[side]):
            raise ValueError(f"That file translates {doc.get('src')} to {doc.get('tgt') or '(no language)'}, and this project {p['src']} to {p['tgt']}.")
    where = index(p)
    applied, skipped = 0, []
    with _lock:
        for s in doc["segments"]:
            sid = str(s["id"]).rsplit(":", 1)[-1] if s["id"] not in where else s["id"]
            at = where.get(sid)
            if at is None:
                skipped.append({"id": s["id"], "why": "There is no such segment in this project."})
                continue
            mine = p["segments"][at]
            target = _renumbered(s["source"], mine["source"], s.get("target") or "")
            if target is None:
                skipped.append({"id": sid, "why": "Its source text is not the one in this project any more."})
                continue
            note = s.get("note") or mine["note"]
            if mine["locked"] and target != mine["target"]:
                skipped.append({"id": sid, "why": "The segment is locked here."})
                continue
            state = s.get("state") if target.strip() else "new"
            if target == mine["target"] and state == mine["state"] and note == mine["note"]:
                continue
            origin = mine["origin"] if target == mine["target"] else "import"
            mine.update(target=target, state=state if state in STATES else "draft", note=note, origin=origin if target.strip() else None,
                        score=mine["score"] if target == mine["target"] else None)
            applied += 1
            _learn(p, at)
        save(p)
    return {"applied": applied, "skipped": skipped, "project": public(p)}
