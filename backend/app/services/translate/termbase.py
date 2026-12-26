from . import lib

STATUSES = ("preferred", "allowed", "forbidden")
FIELDS = ("note", "definition", "subject", "case", "forms", "source_forms")


def rows(src: str = "", tgt: str = "", search: str = "", start: int = 0, count: int = 500) -> dict:
    """The term base as pairs, one row for each translation of a term, for one language pair or all of them."""
    fits = lib.part("memory").fits
    out, total, at = [], 0, 0
    while True:
        page = lib.terms().concepts(at, 500, search)
        for c in page:
            for s in c["names"]:
                if src and not fits(s["lang"], src):
                    continue
                for t in c["names"]:
                    if t is s or t["lang"] == s["lang"] or (tgt and not fits(t["lang"], tgt)) or (not src and t["id"] < s["id"]):
                        continue
                    if start <= total < start + count:
                        out.append({"id": f"{s['id']}-{t['id']}", "concept": c["concept"], "source": s["term"], "target": t["term"], "src": s["lang"], "tgt": t["lang"],
                                    "status": t["status"], "case": t["case"], "forms": t["forms"], "source_forms": s["forms"], "note": t["note"],
                                    "definition": c["definition"], "subject": c["subject"]})
                    total += 1
        if len(page) < 500:
            return {"terms": out, "total": total, "from": start}
        at += 500


def _find(ident: str) -> tuple[dict, dict]:
    a, _, b = str(ident).partition("-")
    at = 0
    while True:
        page = lib.terms().concepts(at, 500)
        for c in page:
            names = {str(n["id"]): n for n in c["names"]}
            if a in names and b in names:
                return names[a], names[b]
        if len(page) < 500:
            raise KeyError(ident)
        at += 500


def save(body: dict) -> dict:
    source, target = str(body.get("source") or "").strip(), str(body.get("target") or "").strip()
    if not source or not target:
        raise ValueError("A term needs its source and its target.")
    src, tgt = lib.tag(body.get("src"), "src"), lib.tag(body.get("tgt"), "tgt")
    status = str(body.get("status") or "preferred")
    if status not in STATUSES:
        raise ValueError(f"status is one of {', '.join(STATUSES)}")
    if body.get("id"):
        remove(str(body["id"]))
    more = {k: body[k] for k in FIELDS if body.get(k)}
    concept = lib.terms().add(source, target, src, tgt, status=status, **more)
    norm = lib.part("memory").normalise
    found = [t for t in rows(src, tgt, source, 0, 5000)["terms"] if t["concept"] == concept and norm(t["target"]) == norm(target)]
    return found[0] if found else {"concept": concept, "source": source, "target": target, "src": src, "tgt": tgt, "status": status}


def remove(ident: str) -> None:
    s, t = _find(ident)
    store = lib.terms()
    store.remove(t["concept"], t["term"], t["lang"])
    left = next((c for c in _concept(t["concept"])), None)
    if left is not None and {n["lang"] for n in left["names"]} == {s["lang"]}:
        store.remove(t["concept"])


def _concept(number: int):
    at = 0
    while True:
        page = lib.terms().concepts(at, 500)
        yield from (c for c in page if c["concept"] == number)
        if len(page) < 500:
            return
        at += 500


def load(data, name: str, src: str, tgt: str) -> dict:
    head = data.read(4096)
    data.seek(0)
    if name.lower().endswith((".tbx", ".xml", ".tbxm")) or head.lstrip(b"\xef\xbb\xbf \r\n\t").startswith(b"<"):
        return lib.terms().import_tbx(data)
    return lib.terms().import_csv(data, lib.tag(src, "src"), lib.tag(tgt, "tgt"))
