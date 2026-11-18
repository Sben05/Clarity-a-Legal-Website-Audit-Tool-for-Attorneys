"""Turn uploaded files into documents made of numbered paragraphs."""
import io
import re
import zipfile
from html.parser import HTMLParser
from xml.etree import ElementTree

TEXT_EXT = (".txt", ".md")
HTML_EXT = (".html", ".htm")
DOCX_EXT = (".docx",)
READABLE = TEXT_EXT + HTML_EXT + DOCX_EXT

KIND_WORDS = [
    ("entity", ["certificate", "incorporation", "bylaws", "board", "consent", "stock", "safe", "charter",
                "cap-table", "cap_table", "captable", "founder", "option", "resolution", "entity", "financing"]),
    ("contract", ["agreement", "contract", "baa", "msa", "addendum", "order", "license", "lease", "contracts"]),
    ("marketing", ["email", "social", "ad-", "ads", "brochure", "one-pager", "onepager", "press", "app-store",
                   "appstore", "campaign", "flyer", "marketing", "deck"]),
]
KIND_NAMES = {"website": "Website page", "marketing": "Marketing", "contract": "Contract", "entity": "Entity document"}
PART_OF_KIND = {"website": "web", "marketing": "web", "contract": "docs", "entity": "docs"}


def guess_kind(path):
    low = path.lower()
    folders = low.split("/")[:-1]
    for kind in ("website", "marketing", "contract", "entity"):
        if any(f.startswith(kind) for f in folders):
            return kind
    if "contracts" in folders:
        return "contract"
    name = low.split("/")[-1]
    for kind, words in KIND_WORDS:
        if any(w in name for w in words):
            return kind
    return "website" if name.endswith(HTML_EXT) else "contract"


class _Html(HTMLParser):
    BLOCK = {"p", "li", "h1", "h2", "h3", "h4", "h5", "h6", "td", "th", "blockquote", "figcaption",
             "button", "label", "dt", "dd", "title", "div", "section", "footer", "header", "summary", "a"}
    SKIP = {"style", "noscript", "svg"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.paras, self.scripts, self.buf = [], [], []
        self.heading, self.skip, self.in_script, self.cur_tag = "", 0, False, ""

    def flush(self):
        text = re.sub(r"\s+", " ", "".join(self.buf)).strip()
        self.buf = []
        if text:
            self.paras.append({"text": text, "heading": self.heading})
            if self.cur_tag in ("h1", "h2", "h3", "h4"):
                self.heading = text

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "script":
            self.in_script = True
            if a.get("src"):
                self.scripts.append(a["src"])
            return
        if tag in self.SKIP:
            self.skip += 1
        elif tag in self.BLOCK or tag == "br":
            if tag != "a":
                self.flush()
                self.cur_tag = tag
        if tag == "img" and a.get("alt"):
            self.buf.append(" " + a["alt"] + " ")

    def handle_endtag(self, tag):
        if tag == "script":
            self.in_script = False
        elif tag in self.SKIP:
            self.skip = max(0, self.skip - 1)
        elif tag in self.BLOCK and tag != "a":
            self.flush()

    def handle_data(self, data):
        if self.in_script:
            # Inline tracker snippets: keep the URLs they load.
            for url in re.findall(r"https?://[\w./-]+", data):
                self.scripts.append(url)
            return
        if not self.skip:
            self.buf.append(data)


def _from_html(raw):
    p = _Html()
    p.feed(raw)
    p.flush()
    return p.paras


def _from_text(raw):
    paras, heading = [], ""
    for chunk in re.split(r"\n\s*\n", raw):
        text = re.sub(r"\s+", " ", chunk).strip()
        if not text:
            continue
        if text.startswith("#"):
            text = text.lstrip("#").strip()
            heading = text
        elif len(text) < 90 and (text.isupper() or re.match(r"^(section|article)?\s*\d+(\.\d+)*\.?\s+\S", text, re.I)) \
                and not text.endswith("."):
            heading = text
        paras.append({"text": text, "heading": heading})
    return paras


def _from_docx(data):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        xml = z.read("word/document.xml")
    ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    root = ElementTree.fromstring(xml)
    lines = []
    for p in root.iter(ns + "p"):
        lines.append("".join(t.text or "" for t in p.iter(ns + "t")))
    return _from_text("\n\n".join(lines))


def read_file(path, data):
    """Return a document dict, or None with a reason."""
    low = path.lower()
    try:
        if low.endswith(HTML_EXT):
            paras = _from_html(data.decode("utf-8", "replace"))
        elif low.endswith(TEXT_EXT):
            paras = _from_text(data.decode("utf-8", "replace"))
        elif low.endswith(DOCX_EXT):
            paras = _from_docx(data)
        else:
            return None, "File type not supported. Use .html, .txt, .md or .docx."
    except Exception as e:  # damaged file
        return None, "Could not read the file (%s)." % e.__class__.__name__
    if not paras:
        return None, "No text found."
    kind = guess_kind(path)
    return {"path": path, "kind": kind, "part": PART_OF_KIND[kind], "paragraphs": paras}, None


def unpack(files):
    """files: list of (name, bytes). Zip files are expanded. Returns list of (path, bytes)."""
    out = []
    for name, data in files:
        if name.lower().endswith(".zip"):
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                for info in z.infolist():
                    n = info.filename
                    if info.is_dir() or "__MACOSX" in n or n.split("/")[-1].startswith("."):
                        continue
                    out.append((n, z.read(info)))
        else:
            out.append((name, data))
    # Drop a shared top folder so paths read "website/index.html".
    parts = [p.split("/") for p, _ in out]
    if parts and all(len(p) > 1 for p in parts) and len({p[0] for p in parts}) == 1:
        out = [("/".join(p[1:]), d) for p, (_, d) in zip(parts, out)]
    return out
