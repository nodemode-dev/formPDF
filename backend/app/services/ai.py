import base64
import json
import re
import threading
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

from app.core import config
from app.services import agent_paths, providers
from app.services.pdf import actions, core

IMAGE_DEFAULTS = {"imageModel": "gpt-image-1", "imageBase": "http://127.0.0.1:7860"}
OWN_LABEL = {"off": "Off", "agent": "Your agent (Claude Code, Codex, OpenCode, Cursor, Antigravity or Grok Build)"}
BUDGET = 150_000
TIMEOUT = 180
MAX_SLIDES = 30
NOT_SET = ("The AI tools are off. Choose a provider in Preferences > AI: your agent, OpenCode, Anthropic, OpenAI, xAI, Google or OpenRouter "
           "with your own key, a model on this computer, or your own OpenAI-compatible provider.")
SYSTEM = ("You answer questions about one or more documents. The documents are given page by page between <page n=\"N\"> tags. "
          "Use only what the pages say. After every statement that comes from the documents, cite the page as [p. N]; when you quote, quote "
          "exactly, in double quotes, followed by its page, like \"quoted words\" [p. N]. If the pages do not answer the question, say so plainly. "
          "Write plain text without markdown headings.")
_lock = threading.Lock()
PENDING: dict[str, dict] = {}


def _images() -> dict:
    s = config.read_settings().get("ai")
    s = s if isinstance(s, dict) else {}
    return {k: str(s.get(k) or "") for k in IMAGE_DEFAULTS}


def settings() -> dict:
    data = providers.load()
    active = data["active"]
    entry = providers.find(data)
    keys = {e["id"]: providers.has_key(e) for e in data["list"]}
    img = _images()
    return {"provider": active, "model": entry["model"] if entry else "", "base": entry["base_url"] if entry else "",
            "name": entry["name"] if entry else "", "kind": entry["kind"] if entry else "", "local": bool(entry and providers.is_local(entry)),
            "imageModel": img["imageModel"], "imageBase": img["imageBase"], "imageDefaults": IMAGE_DEFAULTS, "keys": keys, "keyEnds": providers.key_ends(),
            "label": entry["name"] if entry else OWN_LABEL[active], "providers": data,
            "presets": [{"id": p.id, "name": p.name, "base_url": p.base_url, "local": p.local} for p in providers.PRESETS]}


def save_settings(patch: dict) -> dict:
    data = providers.load()
    if patch.get("remove"):
        gone = str(patch["remove"])
        entry = providers.find(data, gone)
        if entry is None or entry["kind"] != "custom":
            raise ValueError("Only a provider you added can be removed")
        data["list"] = [e for e in data["list"] if e["id"] != gone]
        if data["active"] == gone:
            data["active"] = providers.OFF
        providers.save(data)
        providers.set_key(gone, None)
        return settings()
    if "provider" in patch:
        want = str(patch["provider"] or "")
        if want == "custom:new":
            want = providers.new_custom_id(data)
            data["list"].append({"id": want, "kind": "custom", "name": str(patch.get("name") or "My provider").strip()[:80] or "My provider",
                                 "base_url": "", "model": "", "key_ref": providers.key_ref(want)})
        elif want not in providers.OWN and providers.find(data, want) is None:
            raise ValueError("Choose Off, your agent, one of the listed providers or a provider you added")
        data["active"] = want
    entry = providers.find(data)
    if entry is not None:
        if "model" in patch:
            entry["model"] = str(patch["model"] or "").strip()[:200]
        if "base" in patch:
            v = str(patch["base"] or "").strip().rstrip("/")[:300]
            if v and not re.match(r"https?://", v):
                raise ValueError("A server address starts with https:// or http://")
            known = providers.preset(entry["id"])
            if known and not known.local:
                v = known.base_url
            entry["base_url"] = v or (known.base_url if known else "")
        if "name" in patch and entry["kind"] == "custom":
            entry["name"] = str(patch["name"] or "").strip()[:80] or entry["name"]
    providers.save(data)
    images = {k: str(patch[k] or "").strip()[:300] for k in IMAGE_DEFAULTS if k in patch}
    if images.get("imageBase") and not re.match(r"https?://", images["imageBase"]):
        raise ValueError("A server address starts with https:// or http://")
    if images:
        config.write_settings({"ai": {**_images(), **images}})
    if "key" in patch and entry is not None:
        providers.set_key(entry["id"], patch.get("key") or None)
    return settings()


def models(pid: str | None = None) -> list[dict]:
    data = providers.load()
    entry = providers.find(data, pid)
    if entry is None:
        raise ValueError("Choose a provider first")
    return providers.models(entry)


def _active() -> dict:
    data = providers.load()
    if data["active"] == providers.OFF:
        raise ValueError(NOT_SET)
    if data["active"] == providers.AGENT:
        raise ValueError("The AI provider is your agent; ask from the Assistant tab and your agent answers there")
    entry = providers.find(data)
    if entry is None:
        raise ValueError(NOT_SET)
    if not providers.is_local(entry) and not providers.key(entry):
        raise ValueError(f"Add your {entry['name']} API key in Preferences > AI")
    return entry


def network_entry() -> dict:
    data = providers.load()
    p = data["active"]
    if p == providers.OFF:
        return {"id": "ai", "name": "AI tools", "state": "off", "note": "Off. When you choose a provider in Preferences > AI, the pages you ask about are sent to it."}
    if p == providers.AGENT:
        return {"id": "ai", "name": "AI tools (your agent)", "state": "local", "note": "Questions wait in formpdf until your agent answers them through MCP; formpdf itself sends nothing."}
    entry = providers.find(data) or {}
    host = providers.host(entry)
    local = providers.loopback(entry)
    return {"id": "ai", "name": f"AI tools ({entry.get('name', '')})", "state": "local" if local else "on",
            "note": f"Only when you use an AI tool: the text of the pages you ask about goes to {host}{' on this computer' if local else ''}."}


def _post(url: str, body: dict, headers: dict) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), method="POST",
                                 headers={"Content-Type": "application/json", "User-Agent": f"formpdf/{config.VERSION}", **headers})
    host = url.split("/")[2] if "//" in url else ""
    direct = bool(re.match(r"(127\.0\.0\.1|localhost|\[::1\])(:\d+)?$", host))
    opener = urllib.request.build_opener(providers.NoRedirect, urllib.request.ProxyHandler({})) if direct else urllib.request.build_opener(providers.NoRedirect)
    try:
        with opener.open(req, timeout=TIMEOUT) as res:
            raw = res.read().decode("utf-8", "replace")
        try:
            return json.loads(raw)
        except ValueError:
            raise ValueError(f"The AI provider at {host} answered with something other than JSON") from None
    except urllib.error.HTTPError as e:
        if providers.moved(e):
            raise ValueError(f"The AI provider: {providers.moved(e)}") from None
        detail = e.read().decode("utf-8", "replace")[:400]
        try:
            j = json.loads(detail)
            detail = str((j.get("error") or {}).get("message") or j.get("message") or detail) if isinstance(j, dict) else detail
        except ValueError:
            pass
        raise ValueError(f"The AI provider refused the request ({e.code}): {detail[:300]}") from None
    except urllib.error.URLError as e:
        raise ValueError(f"Could not reach the AI provider at {url.split('/')[2]}: {e.reason}") from None
    except TimeoutError:
        raise ValueError(f"The AI provider did not answer within {TIMEOUT} seconds") from None


def chat(prompt: str, *, system: str = SYSTEM, max_tokens: int = 2000) -> str:
    return providers.complete(_active(), system, prompt, max_tokens=max_tokens)


def image(prompt: str, width: int = 1024, height: int = 1024) -> bytes:
    entry = _active()
    img = _images()
    if entry["id"] == "openai":
        size = "1024x1024" if abs(width - height) < 100 else ("1536x1024" if width > height else "1024x1536")
        j = providers.post(entry, "/images/generations", {"model": img["imageModel"] or IMAGE_DEFAULTS["imageModel"], "prompt": prompt, "n": 1, "size": size})
        item = (j.get("data") or [{}])[0]
        if item.get("b64_json"):
            return base64.b64decode(item["b64_json"])
        raise ValueError("The AI provider returned no picture")
    if providers.is_local(entry):
        base = img["imageBase"] or IMAGE_DEFAULTS["imageBase"]
        j = _post(base.rstrip("/") + "/sdapi/v1/txt2img", {"prompt": prompt, "width": int(width) // 64 * 64, "height": int(height) // 64 * 64, "steps": 25}, {})
        imgs = j.get("images") or []
        if not imgs:
            raise ValueError("The picture server returned no picture")
        return base64.b64decode(str(imgs[0]).split(",")[-1])
    raise ValueError(f"{entry['name']} does not make pictures here. Choose OpenAI, or a model on this computer with a picture server (AUTOMATIC1111 or a compatible one), in Preferences > AI")


def pages_text(path, pages=None, passwords: list[str] | None = None, budget: int = BUDGET, label: str = "") -> tuple[str, list[dict]]:
    got = core.extract_text(path, pages, passwords)
    parts, used = [], 0
    for p in got:
        t = re.sub(r"\n{3,}", "\n\n", p["text"])
        if used + len(t) > budget:
            t = t[:max(0, budget - used)]
        used += len(t)
        parts.append(f"<page n=\"{p['page']}\"{f' doc=' + json.dumps(label) if label else ''}>\n{t}\n</page>")
        if used >= budget:
            break
    if not any(p["text"].strip() for p in got):
        raise ValueError("This PDF has no text to read. Make it searchable first (Convert > Make searchable)")
    return "\n".join(parts), got


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[‘’]", "'", re.sub(r"[“”]", '"', s))).strip().lower()


def citations(answer: str, texts: list[dict]) -> list[dict]:
    by_page = {p["page"]: _norm(p["text"]) for p in texts}
    out = []
    for m in re.finditer(r"(?:[\"“]([^\"”]{3,400})[\"”]\s*)?\[p(?:p)?\.?\s*(\d+)(?:\s*[-–]\s*(\d+))?\]", answer):
        page = int(m.group(2))
        quote = (m.group(1) or "").strip()
        ok = page in by_page and (not quote or _norm(quote) in by_page[page])
        if quote and not ok:
            hit = next((n for n, t in by_page.items() if _norm(quote) in t), None)
            if hit is not None:
                page, ok = hit, True
        out.append({"page": page, "quote": quote, "verified": ok, "at": m.start(), "end": m.end()})
    return out


def ask(src, out=None, *, args: dict | None = None, pages=None, passwords: list[str] | None = None):
    args = args or {}
    q = re.sub(r"\s+", " ", str(args.get("question") or "")).strip()[:4000]
    if not q:
        raise ValueError("Ask a question")
    body, texts = pages_text(src, pages, passwords)
    answer = chat(f"{body}\n\nQuestion: {q}")
    cites = citations(answer, texts)
    return answer, {"answer": answer, "citations": cites, "provider": settings()["provider"]}


LENGTHS = {"short": "in three to five sentences", "medium": "in about two paragraphs followed by up to eight key points", "long": "section by section, with key points under each"}


def summary(src, out=None, *, args: dict | None = None, pages=None, passwords: list[str] | None = None):
    args = args or {}
    how = LENGTHS.get(str(args.get("length") or "medium"), LENGTHS["medium"])
    body, texts = pages_text(src, pages, passwords)
    answer = chat(f"{body}\n\nSummarise these pages {how}. Cite pages for each point.", max_tokens=3000)
    return answer, {"answer": answer, "citations": citations(answer, texts), "provider": settings()["provider"]}


def _sources(src, args: dict, passwords) -> tuple[str, list[str]]:
    from app.services import office

    parts, names = [], []
    paths = [src] if src else []
    paths += [agent_paths.check(Path(str(p)).expanduser()) for p in (args.get("paths") or [])][:10]
    budget = BUDGET // max(1, len(paths))
    for i, p in enumerate(paths):
        name = Path(str(p)).name
        data_path = p
        tmp = None
        if office.is_office(name):
            tmp = config.data_dir() / f".ai-{uuid.uuid4().hex[:8]}.pdf"
            tmp.write_bytes(office.convert(Path(p).read_bytes(), name))
            data_path = tmp
        elif str(p).lower().endswith((".txt", ".md")):
            text = Path(p).read_text(encoding="utf-8", errors="replace")[:budget]
            parts.append(f"<page n=\"1\" doc={json.dumps(name)}>\n{text}\n</page>")
            names.append(name)
            continue
        try:
            body, _ = pages_text(data_path, None, passwords if i == 0 else None, budget, name)
        finally:
            if tmp is not None:
                tmp.unlink(missing_ok=True)
        parts.append(body)
        names.append(name)
    return "\n".join(parts), names


def outline(src, out=None, *, args: dict | None = None, pages=None, passwords: list[str] | None = None):
    args = args or {}
    n = max(3, min(MAX_SLIDES, int(args.get("slides") or 8)))
    brief = re.sub(r"\s+", " ", str(args.get("brief") or "")).strip()[:2000]
    body, names = _sources(src, args, passwords)
    prompt = (f"{body}\n\nDraft a presentation of about {n} slides from these documents{f' for this brief: {brief}' if brief else ''}. "
              "Answer with JSON only, no other text: {\"title\": string, \"subtitle\": string, \"slides\": [{\"title\": string, \"bullets\": [string, at most 6, "
              "each under 18 words], \"notes\": string, \"sources\": [{\"doc\": string, \"page\": number}]}]}.")
    raw = chat(prompt, system="You draft clear, factual presentation outlines from documents. You answer with valid JSON only.", max_tokens=6000)
    m = re.search(r"\{.*\}", raw, re.S)
    try:
        data = json.loads(m.group(0) if m else raw)
    except ValueError:
        raise ValueError("The AI provider did not return an outline formpdf can read; try again") from None
    clean = clean_outline(data)
    lines = [clean["title"]] + [f"{i + 1}. {s['title']}" for i, s in enumerate(clean["slides"])]
    return "\n".join(lines), {"outline": clean, "sources": names}


def clean_outline(data) -> dict:
    data = data if isinstance(data, dict) else {}
    slides = []
    for s in (data.get("slides") or [])[:MAX_SLIDES]:
        if not isinstance(s, dict):
            continue
        title = re.sub(r"\s+", " ", str(s.get("title") or "")).strip()[:200]
        bullets = [re.sub(r"\s+", " ", str(b)).strip()[:300] for b in (s.get("bullets") or []) if str(b).strip()][:8]
        if not title and not bullets:
            continue
        srcs = []
        for r in (s.get("sources") or [])[:6]:
            if isinstance(r, dict):
                try:
                    srcs.append({"doc": str(r.get("doc") or "")[:200], "page": int(r.get("page"))})
                except (TypeError, ValueError):
                    continue
        slides.append({"title": title, "bullets": bullets, "notes": str(s.get("notes") or "")[:3000], "sources": srcs})
    if not slides:
        raise ValueError("The outline has no slides")
    return {"title": str(data.get("title") or "Presentation")[:200], "subtitle": str(data.get("subtitle") or "")[:300], "slides": slides}


def deck(src, out, *, args: dict | None = None, pages=None, passwords: list[str] | None = None) -> dict:
    from pptx import Presentation
    from pptx.util import Emu, Pt

    args = args or {}
    data = clean_outline(args["outline"]) if isinstance(args.get("outline"), dict) else outline(src, args=args, passwords=passwords)[1]["outline"]
    prs = Presentation()
    prs.slide_width, prs.slide_height = Emu(12192000), Emu(6858000)
    first = prs.slides.add_slide(prs.slide_layouts[0])
    first.shapes.title.text = data["title"]
    if len(first.placeholders) > 1:
        first.placeholders[1].text = data["subtitle"]
    for s in data["slides"]:
        slide = prs.slides.add_slide(prs.slide_layouts[1])
        slide.shapes.title.text = s["title"]
        body = slide.placeholders[1].text_frame
        body.clear()
        for k, b in enumerate(s["bullets"]):
            para = body.paragraphs[0] if k == 0 else body.add_paragraph()
            para.text = b
            para.font.size = Pt(22 if len(s["bullets"]) <= 4 else 18)
        notes = s["notes"]
        if s["sources"]:
            notes = (notes + "\n\n" if notes else "") + "Sources: " + "; ".join(f"{r['doc'] or 'document'} p. {r['page']}" for r in s["sources"])
        if notes:
            slide.notes_slide.notes_text_frame.text = notes
    prs.core_properties.title = data["title"]
    prs.save(str(out))
    return {"slides": len(data["slides"]) + 1}


def picture(src, out, *, args: dict | None = None, pages=None, passwords: list[str] | None = None) -> dict:
    args = args or {}
    prompt = re.sub(r"\s+", " ", str(args.get("prompt") or "")).strip()[:3000]
    if not prompt:
        raise ValueError("Describe the picture to make")
    r = core.reader(src, passwords)
    page = max(1, min(len(r.pages), int(args.get("page") or 1)))
    x0, y0, x1, y1 = core.view_box(r.pages[page - 1])
    W, H = x1 - x0, y1 - y0
    w = float(args.get("w") or W * 0.5)
    h = float(args.get("h") or w)
    data = image(prompt, 1024 if w >= h else 768, 1024 if h >= w else 768)
    x = float(args.get("x") if args.get("x") is not None else (W - w) / 2)
    y = float(args.get("y") if args.get("y") is not None else (H - h) / 2)
    item = {"kind": "picture", "page": page, "x": x, "y": y, "w": w, "h": h, "data": "data:image/png;base64," + base64.b64encode(data).decode("ascii")}
    res = actions.get("edit_items").run(src, out, args={"add": [item]}, passwords=passwords)
    return {**(res if isinstance(res, dict) else {}), "pages": core.page_count(out), "prompt": prompt}


def describe(png: bytes, prompt: str, *, system: str, max_tokens: int = 300) -> str:
    return providers.complete(_active(), system, prompt, png_b64=base64.b64encode(png).decode("ascii"), max_tokens=max_tokens)


def post_question(doc_id: str, name: str, question: str, kind: str = "ask") -> dict:
    qid = uuid.uuid4().hex[:10]
    item = {"id": qid, "doc": doc_id, "name": name, "question": question[:4000], "kind": kind, "at": time.time(), "answer": None}
    with _lock:
        for k in [k for k, v in PENDING.items() if time.time() - v["at"] > 3600]:
            PENDING.pop(k, None)
        PENDING[qid] = item
    return item


def waiting() -> list[dict]:
    with _lock:
        return [dict(v) for v in PENDING.values() if v["answer"] is None]


def give_answer(qid: str, text: str, texts: list[dict] | None = None) -> dict:
    with _lock:
        item = PENDING.get(qid)
        if item is None:
            raise ValueError("There is no waiting question with that id")
        item["answer"] = text
    return {**item, "citations": citations(text, texts or [])}


actions.register(actions.Action("ai_ask", "read", "Ask about this PDF (AI)", words=("ai assistant", "ask", "question", "chat with pdf"),
                                fields=(actions.Field("question", "Question"),), run=ask))
actions.register(actions.Action("ai_summary", "read", "Summarise (AI)", words=("ai summary", "summarise", "summarize", "tl;dr"),
                                fields=(actions.Field("length", "Length", "select", "medium", ("short", "medium", "long")),), run=summary))
actions.register(actions.Action("ai_outline", "read", "Draft a presentation outline (AI)", words=("ai presentation", "outline", "deck"),
                                fields=(actions.Field("slides", "Slides", "number", 8), actions.Field("brief", "Brief")), run=outline))
actions.register(actions.Action("ai_deck", "export", "Generate a presentation (AI)", ext=".pptx", words=("ai presentation", "generate deck", "pdf spaces"),
                                fields=(actions.Field("slides", "Slides", "number", 8), actions.Field("brief", "Brief")), run=deck))
actions.register(actions.Action("ai_picture", "change", "Generate a picture (AI)", "picture", ("ai image", "generate image", "generate picture"),
                                fields=(actions.Field("prompt", "Describe the picture"), actions.Field("page", "Page", "number", 1)), run=picture))
