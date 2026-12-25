import functools
import io
import re
import threading
import zipfile
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from pypdf.generic import NameObject, RectangleObject

MAX_IMAGES = 400
PDFIUM = threading.RLock()


class Locked(Exception):
    pass


def serial(fn):
    @functools.wraps(fn)
    def run(*args, **kwargs):
        with PDFIUM:
            return fn(*args, **kwargs)
    return run


def render_pil(page, scale: float):
    bitmap = page.render(scale=scale, may_draw_forms=True)
    try:
        return bitmap.to_pil().copy()
    finally:
        bitmap.close()


LAZY_BYTES = 32 * 1048576


def lean(doc) -> None:
    """Drops what a lazily read large file has loaded so far; objects still in use stay alive, the rest are read again if needed."""
    if getattr(doc, "_fp_lean", False):
        doc.resolved_objects.clear()


def drop_unreachable(w: PdfWriter) -> int:
    from pypdf.generic import ArrayObject, DictionaryObject, IndirectObject

    seen: set[int] = set()
    stack = [o for o in (w.root_object, getattr(w, "_info", None), getattr(w, "_ID", None), getattr(w, "_encrypt_entry", None)) if o is not None]
    for start in list(stack):
        ref = getattr(start, "indirect_reference", None)
        if isinstance(ref, IndirectObject) and ref.pdf is w:
            seen.add(ref.idnum)
    while stack:
        item = stack.pop()
        if isinstance(item, IndirectObject):
            if item.idnum in seen or item.pdf is not w:
                continue
            seen.add(item.idnum)
            item = item.get_object()
        if isinstance(item, DictionaryObject):
            stack.extend(item.values())
        elif isinstance(item, ArrayObject):
            stack.extend(item)
    dropped = 0
    for k, obj in enumerate(w._objects):
        if obj is not None and k + 1 not in seen:
            w._objects[k] = None
            dropped += 1
    return dropped


def own_resources(w: PdfWriter) -> None:
    """Gives every page its own /Resources and takes them off the page tree, where removed content would stay reachable."""
    from pypdf.generic import NameObject

    pages = list(w.pages)
    for page in pages:
        node = page.get("/Parent")
        while "/Resources" not in page and node is not None:
            node = node.get_object()
            if "/Resources" in node:
                page[NameObject("/Resources")] = node.raw_get("/Resources")
            node = node.get("/Parent")
    stack, seen = [w.root_object["/Pages"]], set()
    while stack:
        node = stack.pop().get_object()
        if id(node) in seen or node.get("/Type") != "/Pages":
            continue
        seen.add(id(node))
        if "/Resources" in node:
            del node["/Resources"]
        stack.extend(node.get("/Kids") or [])


def reader(path, passwords: list[str] | None = None) -> PdfReader:
    p = Path(str(path))
    lazy = p.is_file() and p.stat().st_size >= LAZY_BYTES
    r = PdfReader(p.open("rb")) if lazy else PdfReader(str(path))
    r._fp_lean = lazy
    if r.is_encrypted:
        for pw in [*(passwords or []), ""]:
            try:
                if r.decrypt(pw):
                    return r
            except Exception:
                continue
        raise Locked("This PDF is password protected. Unlock it with its password first.")
    return r


def signed(r) -> bool:
    form = r.trailer["/Root"].get("/AcroForm")
    if form is None:
        return False
    stack = list(form.get_object().get("/Fields") or [])
    seen = 0
    while stack and seen < 5000:
        seen += 1
        f = stack.pop().get_object()
        if f.get("/FT") == "/Sig" and f.get("/V") is not None:
            return True
        stack += list(f.get("/Kids") or [])
    return False


def writer(src, passwords: list[str] | None = None) -> PdfWriter:
    r = reader(src, passwords)
    if r.is_encrypted or not signed(r):
        return PdfWriter(clone_from=r)
    w = PdfWriter(str(src), incremental=True)
    raw = PdfReader(str(src))
    for p in w.pages:
        ref = p.indirect_reference
        orig = raw.get_object(ref.idnum) if ref is not None else None
        if orig is None:
            continue
        for key in [k for k in p.keys() if k not in orig]:
            del p[key]
    return w


def keep_pages(w: PdfWriter, touched: set[int]) -> None:
    if not getattr(w, "incremental", False):
        return
    for i, p in enumerate(w.pages):
        ref = p.indirect_reference
        if i in touched or ref is None:
            continue
        k = ref.idnum - 1
        if 0 <= k < len(w._original_hash) and w._objects[k] is not None:
            w._original_hash[k] = w._objects[k].hash_bin()


def pdfium_doc(path, passwords: list[str] | None = None):
    import pypdfium2 as pdfium

    last: Exception | None = None
    for pw in [None, *(passwords or [])]:
        try:
            return pdfium.PdfDocument(str(path), password=pw)
        except Exception as e:
            last = e
    raise Locked("This PDF is password protected. Unlock it with its password first.") from last


def view_box(page) -> tuple[float, float, float, float]:
    try:
        m = page.mediabox
        float(m.left), float(m.right), float(m.bottom), float(m.top)
    except (TypeError, ValueError, IndexError, KeyError):
        m = RectangleObject([0, 0, 612, 792])
        page[NameObject("/MediaBox")] = m
    c = RectangleObject(page["/CropBox"]) if "/CropBox" in page else m
    mx0, mx1 = sorted((float(m.left), float(m.right)))
    my0, my1 = sorted((float(m.bottom), float(m.top)))
    cx0, cx1 = sorted((float(c.left), float(c.right)))
    cy0, cy1 = sorted((float(c.bottom), float(c.top)))
    x0, y0, x1, y1 = max(mx0, cx0), max(my0, cy0), min(mx1, cx1), min(my1, cy1)
    if x1 - x0 < 1 or y1 - y0 < 1:
        return mx0, my0, mx1, my1
    return x0, y0, x1, y1


def to_display(box, rot: int, x: float, y: float) -> tuple[float, float]:
    x0, y0, x1, y1 = box
    if rot == 90:
        return y - y0, x - x0
    if rot == 180:
        return x1 - x, y - y0
    if rot == 270:
        return y1 - y, x1 - x
    return x - x0, y1 - y


def rotation(page) -> int:
    try:
        r = int(page.rotation)
    except (TypeError, ValueError):
        return 0
    return r % 360 if r % 90 == 0 else 0


def parse_pages(spec, n: int, unique: bool = True) -> list[int]:
    if spec is None or (isinstance(spec, str) and spec.strip().lower() in ("", "all")):
        return list(range(1, n + 1))
    if isinstance(spec, (list, tuple)):
        out = [int(p) for p in spec]
    else:
        out = []
        for part in re.split(r"[,\s;]+", re.sub(r"\s*-\s*", "-", str(spec).strip())):
            if not part:
                continue
            m = re.fullmatch(r"(\d*)\s*-\s*(\d*)", part)
            if m:
                a = int(m.group(1)) if m.group(1) else 1
                b = int(m.group(2)) if m.group(2) else n
                if a > b:
                    raise ValueError(f"The range {part} runs backwards")
                for p in (a, b):
                    if not 1 <= p <= n:
                        raise ValueError(f"Page {p} is out of range (1 to {n})")
                out.extend(range(a, b + 1))
            elif part.isdigit():
                out.append(int(part))
            else:
                raise ValueError(f"{part} is not a page number or range")
    for p in out:
        if not 1 <= p <= n:
            raise ValueError(f"Page {p} is out of range (1 to {n})")
    if unique:
        out = list(dict.fromkeys(out))
    if not out:
        raise ValueError("No pages selected")
    return out


def _date(value) -> str | None:
    if value is None:
        return None
    try:
        return value.isoformat()
    except AttributeError:
        return str(value)


def _outline(r: PdfReader, limit: int = 600) -> list[dict]:
    out: list[dict] = []

    def walk(items, level: int) -> None:
        for it in items:
            if len(out) >= limit:
                return
            if isinstance(it, list):
                walk(it, level + 1)
                continue
            try:
                page = r.get_destination_page_number(it) + 1
            except Exception:
                page = None
            title = str(getattr(it, "title", "") or "").strip()
            if title:
                out.append({"title": title, "page": page, "level": level})

    try:
        walk(r.outline, 0)
    except Exception:
        pass
    return out


def info(path, passwords: list[str] | None = None) -> dict:
    p = Path(path)
    out: dict = {"bytes": p.stat().st_size, "encrypted": False, "locked": False}
    r = PdfReader(p.open("rb")) if out["bytes"] >= LAZY_BYTES else PdfReader(str(p))
    if r.is_encrypted:
        out["encrypted"] = True
        try:
            reader(p, passwords)
        except Locked:
            out.update(locked=True, pages=0, sizes=[], outline=[], fields=0)
            return out
        r = reader(p, passwords)
    meta = r.metadata or {}

    def field(attr: str, key: str) -> str:
        try:
            v = getattr(meta, attr) if hasattr(meta, attr) else meta.get(key)
        except Exception:
            v = None
        return str(v).strip() if v else ""

    out.update(title=field("title", "/Title"), author=field("author", "/Author"), subject=field("subject", "/Subject"),
               keywords=field("keywords", "/Keywords"), creator=field("creator", "/Creator"), producer=field("producer", "/Producer"))
    for key, attr in (("created", "creation_date"), ("modified", "modification_date")):
        try:
            out[key] = _date(getattr(meta, attr, None))
        except Exception:
            out[key] = None
    sizes = []
    for page in r.pages:
        x0, y0, x1, y1 = view_box(page)
        sizes.append({"w": round(x1 - x0, 3), "h": round(y1 - y0, 3), "rotate": rotation(page)})
    out["pages"] = len(sizes)
    out["sizes"] = sizes
    out["outline"] = _outline(r)
    try:
        out["fields"] = len(r.get_fields() or {})
    except Exception:
        out["fields"] = 0
    try:
        out["signed"] = signed(r)
    except Exception:
        out["signed"] = False
    out["version"] = (r.pdf_header or "").replace("%PDF-", "")
    return out


def page_count(path, passwords: list[str] | None = None) -> int:
    try:
        return len(reader(path, passwords).pages)
    except Locked:
        return 0


def _rtl_lines(text: str) -> str:
    """pdfium gives each right-to-left run its letters in reading order but leaves the runs, and the words, as they sit
    on the page from left to right, so a Hebrew or Arabic line reads backwards; this turns those lines around."""
    from . import layout

    if not layout.RTL_RE.search(text):
        return text
    out = []
    for line in text.split("\n"):
        if layout.RTL_RE.search(line):
            line = layout.reading_line(["".join(reversed(layout._RTL_RUNS.findall(w))) for w in line.split()])
        out.append(line)
    return "\n".join(out)


@serial
def extract_text(path, pages=None, passwords: list[str] | None = None) -> list[dict]:
    doc = pdfium_doc(path, passwords)
    try:
        out = []
        for i in parse_pages(pages, len(doc)):
            page = doc[i - 1]
            tp = page.get_textpage()
            text = tp.get_text_range().replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "")
            tp.close()
            page.close()
            out.append({"page": i, "text": _rtl_lines(re.sub(r"[ \t]+\n", "\n", text).strip())})
        return out
    finally:
        doc.close()


def _image_bytes(obj) -> tuple[bytes, str] | None:
    try:
        filters = list(obj.get_filters())
    except Exception:
        filters = []
    if filters == ["DCTDecode"]:
        try:
            buf = io.BytesIO()
            obj.extract(buf)
            if buf.getvalue()[:2] == b"\xff\xd8":
                return buf.getvalue(), "jpg"
        except Exception:
            pass
    pil = None
    for render in (True, False):
        try:
            bitmap = obj.get_bitmap(render=render)
        except Exception:
            continue
        try:
            pil = bitmap.to_pil().copy()
            break
        except Exception:
            continue
        finally:
            bitmap.close()
    if pil is None:
        return None
    buf = io.BytesIO()
    if "A" in pil.getbands() and pil.getchannel("A").getextrema()[0] >= 250:
        pil = pil.convert("RGB")
    if "A" in pil.getbands() or pil.getcolors(256) is not None:
        pil.save(buf, "PNG")
        return buf.getvalue(), "png"
    pil.convert("RGB").save(buf, "JPEG", quality=92)
    return buf.getvalue(), "jpg"


@serial
def extract_images(path, pages=None, passwords: list[str] | None = None, min_px: int = 24, name: str | None = None) -> list[dict]:
    import pypdfium2.raw as pdfium_c

    from app.services import media

    store = media.store()
    stem = Path(name or path).stem
    doc = pdfium_doc(path, passwords)
    out: list[dict] = []
    seen: set[str] = set()
    try:
        for i in parse_pages(pages, len(doc)):
            if len(out) >= MAX_IMAGES:
                break
            page = doc[i - 1]
            try:
                objs = list(page.get_objects(filter=(pdfium_c.FPDF_PAGEOBJ_IMAGE,), max_depth=4))
            except Exception:
                objs = []
            for k, obj in enumerate(objs):
                try:
                    w, h = obj.get_px_size()
                except Exception:
                    continue
                if w < min_px or h < min_px:
                    continue
                got = _image_bytes(obj)
                if not got:
                    continue
                meta = store.put(got[0], f"{stem}-p{i}-{k + 1}.{got[1]}")
                if meta["id"] in seen:
                    continue
                seen.add(meta["id"])
                out.append({"page": i, "id": meta["id"], "w": meta.get("w", w), "h": meta.get("h", h), "mime": meta["mime"],
                            "bytes": meta["bytes"], "name": meta["name"]})
                if len(out) >= MAX_IMAGES:
                    break
            page.close()
        return out
    finally:
        doc.close()


def _cell(v) -> str:
    return re.sub(r"[\x00-\x08\x0b-\x1f]", "", re.sub(r"\s+", " ", str(v or ""))).strip()


def extract_tables(path, pages=None, passwords: list[str] | None = None) -> list[dict]:
    import pdfplumber

    out = []
    pw = next(iter(passwords or []), "")
    with pdfplumber.open(str(path), password=pw) as pdf:
        for i in parse_pages(pages, len(pdf.pages)):
            page = pdf.pages[i - 1]
            try:
                found = page.extract_tables()
            except Exception:
                found = []
            for t in found:
                rows = [[_cell(c) for c in row] for row in t if row]
                rows = [r for r in rows if any(r)]
                if len(rows) < 2 or max(len(r) for r in rows) < 2:
                    continue
                width = max(len(r) for r in rows)
                rows = [r + [""] * (width - len(r)) for r in rows]
                out.append({"page": i, "header": rows[0], "rows": rows[1:]})
            page.close()
    return out


def tables_xlsx(tables: list[dict]) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Font

    wb = Workbook()
    wb.remove(wb.active)
    for n, t in enumerate(tables, 1):
        ws = wb.create_sheet(f"Table {n} (p{t['page']})"[:31])
        ws.append(t["header"])
        for c in ws[1]:
            c.font = Font(bold=True)
        for row in t["rows"]:
            ws.append(row)
        for cells in ws.iter_rows():
            for c in cells:
                if c.data_type == "f":
                    c.data_type = "s"
    if not wb.worksheets:
        wb.create_sheet("No tables")
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def merge(paths, out, passwords: list[str] | None = None) -> dict:
    w = PdfWriter()
    for p in paths:
        w.append(reader(p, passwords))
    with open(out, "wb") as fh:
        w.write(fh)
    return {"path": str(out), "pages": len(w.pages)}


def split(path, ranges: list[str], out_dir, passwords: list[str] | None = None) -> list[str]:
    r = reader(path, passwords)
    n = len(r.pages)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    if not ranges:
        raise ValueError("Give at least one page range, for example 1-3")
    plans = [(spec, parse_pages(spec, n, unique=False)) for spec in ranges]
    paths = []
    for k, (spec, idx) in enumerate(plans, 1):
        w = PdfWriter()
        for i in idx:
            w.add_page(r.pages[i - 1])
        dest = out_dir / f"{Path(path).stem}-part{k}-{re.sub(r'[^0-9a-z-]+', '_', str(spec).lower())}.pdf"
        with open(dest, "wb") as fh:
            w.write(fh)
        paths.append(str(dest))
    return paths


OPEN_DOCS: "dict[tuple, object]" = {}
KEEP_OPEN = 3


def _render_doc(path, passwords):
    p = Path(str(path))
    st = p.stat()
    key = (str(p), st.st_mtime_ns, st.st_size, tuple(passwords or ()))
    doc = OPEN_DOCS.pop(key, None)
    if doc is None:
        doc = pdfium_doc(path, passwords)
        try:
            doc.init_forms()
        except Exception:
            pass
    OPEN_DOCS[key] = doc
    while len(OPEN_DOCS) > KEEP_OPEN:
        old = OPEN_DOCS.pop(next(iter(OPEN_DOCS)))
        try:
            old.close()
        except Exception:
            pass
    return doc


@serial
def render_png(path, page: int, scale: float = 2.0, passwords: list[str] | None = None, fmt: str = "png") -> bytes:
    doc = _render_doc(path, passwords)
    if not 1 <= page <= len(doc):
        raise ValueError(f"Page {page} is out of range (1 to {len(doc)})")
    pg = doc[page - 1]
    w, h = pg.get_size()
    s = max(0.05, min(float(scale), 8.0, 8000 / max(w, h, 1)))
    pil = render_pil(pg, s)
    pg.close()
    buf = io.BytesIO()
    if fmt == "jpg":
        pil.convert("RGB").save(buf, "JPEG", quality=72)
    else:
        pil.save(buf, "PNG", compress_level=6)
    return buf.getvalue()


@serial
def forget(path) -> None:
    for key in [k for k in OPEN_DOCS if k[0] == str(Path(str(path)))]:
        try:
            OPEN_DOCS.pop(key).close()
        except Exception:
            pass


@serial
def pages_zip(path, scale: float = 2.0, pages=None, passwords: list[str] | None = None) -> bytes:
    doc = pdfium_doc(path, passwords)
    stem = Path(path).stem
    buf = io.BytesIO()
    try:
        try:
            doc.init_forms()
        except Exception:
            pass
        idx = parse_pages(pages, len(doc))
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as zf:
            for i in idx:
                pg = doc[i - 1]
                w, h = pg.get_size()
                s = max(0.1, min(float(scale), 8.0, 8000 / max(w, h, 1)))
                img = io.BytesIO()
                render_pil(pg, s).save(img, "PNG", compress_level=6)
                pg.close()
                zf.writestr(f"{stem}-page-{i:03d}.png", img.getvalue())
        return buf.getvalue()
    finally:
        doc.close()
