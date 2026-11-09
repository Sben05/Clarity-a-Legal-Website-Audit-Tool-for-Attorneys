"""Split a page into text blocks with their section and region.

Each block is one heading, paragraph, list item, table row, button, banner or
footer line. The source text is the blocks joined by newlines, so every block
has an exact offset in it and every quote can be checked against one block.
"""
import hashlib
import re

from bs4 import BeautifulSoup, NavigableString, Tag

DROP = {"script", "style", "noscript", "template", "svg", "iframe", "head"}
BLOCK = {"p", "li", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "dt", "dd", "blockquote", "figcaption", "summary",
         "button", "label", "caption", "pre", "div", "section", "article", "main", "aside", "header", "footer",
         "ul", "ol", "table", "tbody", "thead", "form", "details", "dl", "fieldset", "nav", "body"}
# A "leaf" is emitted whole. Containers are walked.
LEAF_FIRST = {"p", "li", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "dt", "dd", "blockquote", "figcaption", "summary", "button", "label", "caption", "pre"}
HEADINGS = {"h1": 1, "h2": 2, "h3": 3, "h4": 4}
BANNER = re.compile(r"cookie|consent|gdpr|ccpa|privacy-?choices|onetrust|cmp|banner", re.I)
SPACE = re.compile(r"\s+")


def clean(text):
    return SPACE.sub(" ", text or "").strip()


def region_of(tag):
    """Nearest meaningful region name for an element."""
    for parent in [tag] + list(tag.parents):
        if not isinstance(parent, Tag):
            continue
        name = parent.name
        attrs = " ".join(str(parent.get(k, "")) for k in ("id", "class", "role", "aria-label"))
        if name == "footer" or "contentinfo" in attrs:
            return "footer"
        if name == "header" or "banner" == parent.get("role"):
            return "header"
        if parent.get("role") in ("dialog", "alertdialog") or BANNER.search(attrs):
            return "banner"
        if name == "nav":
            return "nav"
        if name == "main":
            return "main"
    return "body"


def kind_of(tag):
    name = tag.name
    if name in HEADINGS or name in ("h5", "h6"):
        return "heading"
    if name == "li":
        return "list"
    if name == "tr":
        return "table"
    if name == "button":
        return "button"
    if name == "label":
        return "form"
    return "text"


def segment(html, source_id):
    """Return (blocks, text). Blocks carry start/end offsets into text."""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup.find_all(DROP):
        tag.decompose()
    for tag in soup.select("[aria-hidden=true],[hidden]"):
        tag.decompose()
    for tag in soup.select("nav"):
        tag.decompose()
    root = soup.body or soup
    raw = []
    path = []  # heading path, one entry per level

    def emit(tag, text, kind=None):
        text = clean(text)
        if len(text) < 2:
            return
        raw.append({"kind": kind or kind_of(tag), "region": region_of(tag), "headings": list(path), "text": text, "tag": tag.name})

    def heading(tag):
        level = HEADINGS.get(tag.name, 5)
        del path[level - 1:]
        path.append(clean(tag.get_text(" ")))

    def has_block_child(tag):
        return any(isinstance(c, Tag) and (c.name in BLOCK) for c in tag.descendants)

    def walk(tag):
        for child in list(tag.children):
            if isinstance(child, NavigableString):
                continue
            if not isinstance(child, Tag):
                continue
            name = child.name
            if name in ("img",):
                alt = clean(child.get("alt", ""))
                if alt:
                    emit(child, alt, "alt")
                continue
            if name in ("input", "textarea", "select"):
                label = clean(child.get("placeholder") or child.get("aria-label") or child.get("title") or "")
                if label:
                    emit(child, label, "form")
                continue
            if name in LEAF_FIRST:
                if name in HEADINGS or name in ("h5", "h6"):
                    heading(child)
                if name in ("li", "tr", "summary", "blockquote", "dd", "dt") and has_block_child(child) and name != "tr":
                    # Nested structure: emit this item's own text, then its children.
                    own = " ".join(clean(s) for s in child.find_all(string=True, recursive=False))
                    if own:
                        emit(child, own)
                    walk(child)
                    continue
                if name == "tr":
                    emit(child, " | ".join(clean(c.get_text(" ")) for c in child.find_all(["th", "td"]) if clean(c.get_text(" "))))
                else:
                    emit(child, child.get_text(" "))
                continue
            if name in BLOCK:
                if not has_block_child(child):
                    emit(child, child.get_text(" "), "banner" if region_of(child) == "banner" else None)
                else:
                    # Direct text sitting beside child blocks.
                    own = " ".join(clean(s) for s in child.find_all(string=True, recursive=False))
                    if own:
                        emit(child, own)
                    walk(child)
                continue
            # Inline element at container level (a, span, strong): keep its text.
            text = clean(child.get_text(" "))
            if text and not any(isinstance(c, Tag) and c.name in BLOCK for c in child.descendants):
                emit(child, text)
            else:
                walk(child)

    own = " ".join(clean(s) for s in root.find_all(string=True, recursive=False))
    if own:
        emit(root, own)
    walk(root)

    # Fragments such as "70%" belong with the label after them ("of users improved").
    merged = []
    i = 0
    while i < len(raw):
        item = raw[i]
        if len(item["text"]) < 12 and item["kind"] not in ("heading", "button") and i + 1 < len(raw) and raw[i + 1]["region"] == item["region"] and raw[i + 1]["kind"] != "heading":
            raw[i + 1] = {**raw[i + 1], "text": item["text"] + " " + raw[i + 1]["text"]}
        else:
            merged.append(item)
        i += 1
    raw = merged
    blocks, parts, offset, previous = [], [], 0, None
    for index, item in enumerate(raw):
        if item["text"] == previous:
            continue
        previous = item["text"]
        digest = hashlib.sha256(f"{source_id}:{len(blocks)}:{item['text']}".encode()).hexdigest()[:16]
        blocks.append({"id": digest, "index": len(blocks), "source_id": source_id, "kind": item["kind"], "region": item["region"],
                       "headings": item["headings"][-3:], "text": item["text"], "start": offset, "end": offset + len(item["text"])})
        parts.append(item["text"])
        offset += len(item["text"]) + 1
    return blocks, "\n".join(parts)
