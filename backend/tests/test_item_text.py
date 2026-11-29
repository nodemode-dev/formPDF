import io
import json

from pypdf import PdfWriter
from pypdf.generic import ArrayObject, DecodedStreamObject, NameObject, TextStringObject

from _pdfs import letter


def _with_item(tmp_path, item):
    w = PdfWriter(clone_from=io.BytesIO(letter([["One"]])))
    page = w.pages[0]
    s = DecodedStreamObject()
    s.set_data(b"")
    s[NameObject("/FormpdfItem")] = TextStringObject(json.dumps(item))
    refs = page.raw_get("/Contents")
    obj = refs.get_object()
    out = ArrayObject(list(obj) if isinstance(obj, ArrayObject) else [refs])
    out.append(w._add_object(s))
    page[NameObject("/Contents")] = out
    path = tmp_path / "item.pdf"
    with open(path, "wb") as f:
        w.write(f)
    return path


def test_text_items_read_from_a_file_come_back_with_clean_paragraphs(tmp_path):
    from app.services.pdf import items

    odd = '"><img src=x>'
    item = {"v": 1, "id": "a1", "kind": "text", "page": 1, "x": 10, "y": 10, "w": 100, "h": 20, "rot": 0,
            "font": {"family": "sans", "size": "12", "color": odd, "lineHeight": odd},
            "paras": [{"align": odd, "list": odd, "level": odd, "start": odd, "runs": [{"t": "Hello", "color": odd}]},
                      {"align": "center", "list": "number", "level": 2, "start": 3, "runs": [{"t": "Two", "b": True}]}]}
    _, got = items.read(_with_item(tmp_path, item), args={"items_only": True})
    [text] = got["items"]
    first, second = text["paras"]
    assert (first["align"], first["list"], first["level"]) == ("left", "none", 0)
    assert "start" not in first
    assert first["runs"] == [{"t": "Hello", "color": "#111111"}]
    assert (second["align"], second["list"], second["level"], second["start"]) == ("center", "number", 2, 3)
    assert second["runs"] == [{"t": "Two", "b": True}]
    assert text["font"]["color"] == "#111111"
    assert isinstance(text["font"]["lineHeight"], float)
    assert odd not in json.dumps(text)


def test_text_items_with_odd_paragraph_values_still_read(tmp_path):
    from app.services.pdf import items

    base = {"v": 1, "kind": "text", "page": 1, "x": 10, "y": 10, "w": 100, "h": 20, "rot": 0}
    path = _with_item(tmp_path, {**base, "id": "a1", "paras": 5})
    _, got = items.read(path, args={"items_only": True})
    assert got["items"][0]["paras"] == [{"align": "left", "list": "none", "level": 0, "runs": [{"t": ""}]}]
    path = _with_item(tmp_path, {**base, "id": "a2", "paras": [{"runs": 5}]})
    _, got = items.read(path, args={"items_only": True})
    assert got["items"][0]["paras"][0]["runs"] == [{"t": ""}]
