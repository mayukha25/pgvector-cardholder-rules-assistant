"""Runs an existing document builder without writing its PDF and returns its story split into sections."""
import importlib
import re

from reportlab.platypus import Paragraph

NUM_H1 = re.compile(r"^(\d+)\.\s")
NUM_H2 = re.compile(r"^(\d+\.\d+)\s")
APPX = re.compile(r"^Appendix ([A-Z])\.")


class _Capture:
    story = None

    def __init__(self, *a, **k):
        pass

    def build(self, story, **k):
        _Capture.story = story


def story_of(module_name):
    mod = importlib.import_module(module_name)
    mod.SimpleDocTemplate = _Capture
    mod.build()
    return mod, _Capture.story


def plain(p):
    return re.sub(r"<[^>]+>", "", p.text)


def sections(story):
    """{key: [(subheading or None, [flowables])]}; key 'front', '4', '4.11', 'A'. Headings themselves are dropped,
    unnumbered h2 headings are kept inside their subchunk."""
    out, key, sub = {"front": [(None, [])]}, "front", None
    order = ["front"]
    for f in story:
        if isinstance(f, Paragraph) and f.style.name in ("h1", "h2"):
            t = plain(f).strip()
            m = NUM_H1.match(t) if f.style.name == "h1" else NUM_H2.match(t)
            a = APPX.match(t)
            if m or a:
                key = m.group(1) if m else a.group(1)
                assert key not in out, f"duplicate section {key}"
                out[key] = [(None, [])]
                order.append(key)
                out[key][0][1].append(("title", t))
                continue
            if f.style.name == "h2":
                out[key].append((t, [f]))
                continue
        out[key][-1][1].append(f)
    return out, order
