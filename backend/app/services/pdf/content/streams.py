from collections import Counter

from pypdf.generic import ArrayObject, ContentStream, DecodedStreamObject, NameObject

from .interp import Stream


def _content_ids(page) -> set[int]:
    if "/Contents" not in page:
        return set()
    ref = page.raw_get("/Contents")
    obj = ref.get_object()
    refs = [ref, *obj] if isinstance(obj, ArrayObject) else [ref]
    return {r.idnum for r in refs if hasattr(r, "idnum")}


def own_content(writer, pages) -> None:
    """Call before changing a page's content in place: pages may share one stream."""
    users = Counter(i for page in writer.pages for i in _content_ids(page))
    for page in pages:
        mine = _content_ids(page)
        if not any(users[i] > 1 for i in mine):
            continue
        fresh = DecodedStreamObject()
        fresh.set_data(page.get_contents().get_data())
        page[NameObject("/Contents")] = writer._add_object(fresh.flate_encode())
        users.subtract(mine)


def write_page(page, writer, operations: list) -> None:
    cs = ContentStream(None, writer)
    cs.operations = operations
    page.replace_contents(cs)


def new_form(writer, form, operations: list):
    cs = ContentStream(None, writer)
    cs.operations = operations
    out = DecodedStreamObject()
    for k, v in form.items():
        if k not in ("/Length", "/Filter", "/DecodeParms"):
            out[NameObject(k)] = v
    out.set_data(cs.get_data())
    return writer._add_object(out)


def replace_form(writer, page_resources, stream: Stream, operations: list, parent_resources=None) -> str:
    res = parent_resources if parent_resources is not None else page_resources
    xobjects = res.get("/XObject").get_object()
    old = next((k for k, v in xobjects.items() if v.get_object() is stream.xobject), None)
    if old is None:
        raise ValueError("form not found in its parent's resources")
    ref = new_form(writer, stream.xobject, operations)
    n = 1
    while f"{old}_e{n}" in xobjects:
        n += 1
    name = f"{old}_e{n}"
    xobjects[NameObject(name)] = ref
    return name
