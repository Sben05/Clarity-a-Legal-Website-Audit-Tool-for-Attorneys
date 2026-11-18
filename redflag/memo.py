"""The review memo (short bullets, as a web page and a Word file) and the email text for one or more flags."""
import io
import time
import zipfile
from xml.sax.saxutils import escape

from . import checklist, review


def _date(t):
    return time.strftime("%B %-d, %Y", time.localtime(t)) if t else ""


def checked_on(r):
    return _date(r.get("finished") or r["created"])


def pick(r, nums=None):
    """The flags to include: the given numbers, or every flag that is not dismissed."""
    if nums is not None:
        want = set(nums)
        return [x for x in r["issues"] if x["n"] in want]
    return [x for x in r["issues"] if review.state(x) != "Dismissed"]


def _where(r, x):
    d = r["documents"][x["doc"]]
    return d.get("url") or d["path"]


def _flag_lines(r, x):
    """(label, text) rows for one flag."""
    it = checklist.item_of(x)
    rows = [("Category", it["area"]), ("Status", review.state(x)), ("Page", _where(r, x)),
            ("Language", "“%s”" % x["quote"]), ("Why", it["why"])]
    if x.get("finding_type"):
        rows.append(("Review basis", x["finding_type"]))
    if x.get('detection_method'):
        rows.append(('Detection', x['detection_method']))
    if checklist.suggested_fix(x):
        rows.append(("Attorney-entered fix", checklist.suggested_fix(x)))
    if x.get("counseling"):
        rows.append(("Comment", x["counseling"]))
    rows.append(("Authority", it["authority"] if it.get('sources') else it["authority"].split(";")[0]))
    for source in it.get('sources', []):
        rows.append(('Legal source', source['title'] + ': ' + source['url']))
    return rows


def blocks(r, client=None, nums=None):
    """List of (style, text). Styles: legend, title, field, h1, bullet, sub."""
    name = client["name"] if client else r["company"]
    matter = client["matter"] if client else r.get("matter", "")
    flags = pick(r, nums)
    out = [
        ("legend", "Privileged and confidential. Draft for attorney review."),
        ("title", "Flag check: %s" % name),
    ]
    if matter:
        out.append(("field", "Client-matter: " + matter))
    if r.get("url"):
        out.append(("field", "Website: " + r["url"]))
    out.append(("field", "Checked: " + checked_on(r)))
    out.append(("field", "Flags: %d (%s)" % (len(flags), ", ".join(
        "%d %s" % (len([x for x in flags if x["severity"] == s]), s.lower()) for s in checklist.SEVERITIES))))
    for sev in checklist.SEVERITIES:
        group = [x for x in flags if x["severity"] == sev]
        if not group:
            continue
        out.append(("h1", "%s (%d)" % (sev, len(group))))
        for x in group:
            out.append(("bullet", "%d. %s" % (x["n"], checklist.item_of(x)["title"])))
            for label, text in _flag_lines(r, x):
                out.append(("sub", "%s: %s" % (label, text)))
    if not flags:
        out.append(("p", "No flags selected."))
    return out


def email(r, client=None, nums=None):
    """(subject, body) for the selected flags."""
    name = client["name"] if client else r["company"]
    matter = client["matter"] if client else r.get("matter", "")
    flags = pick(r, nums)
    who = "%s (%s)" % (name, matter) if matter else name
    if len(flags) == 1:
        subject = "Flag %d: %s, %s" % (flags[0]["n"], checklist.item_of(flags[0])["title"], who)
    else:
        subject = "%d flags: %s, checked %s" % (len(flags), who, checked_on(r))
    lines = ["Privileged and confidential. Draft for attorney review.", "",
             "Client: " + who, "Checked on: " + checked_on(r)]
    if r.get("url"):
        lines.append("Website: " + r["url"])
    lines.append("")
    for sev in checklist.SEVERITIES:
        group = [x for x in flags if x["severity"] == sev]
        if not group:
            continue
        lines.append("%s (%d)" % (sev.upper(), len(group)))
        for x in group:
            lines.append("- %d. %s" % (x["n"], checklist.item_of(x)["title"]))
            for label, text in _flag_lines(r, x):
                if label in ("Why", "Authority"):
                    continue
                lines.append("    %s: %s" % (label, text))
        lines.append("")
    return subject, "\n".join(lines).rstrip() + "\n"


def _run(text, bold=False, italic=False, size=22):
    props = "<w:rFonts w:ascii=\"Calibri\" w:hAnsi=\"Calibri\"/>"
    if bold:
        props += "<w:b/>"
    if italic:
        props += "<w:i/>"
    props += "<w:sz w:val=\"%d\"/>" % size
    return "<w:r><w:rPr>%s</w:rPr><w:t xml:space=\"preserve\">%s</w:t></w:r>" % (props, escape(text))


def docx(r, client=None, nums=None):
    paras = []
    for style, text in blocks(r, client, nums):
        ppr = "<w:spacing w:after=\"60\"/>"
        if style == "legend":
            run = _run(text, italic=True, size=18)
        elif style == "title":
            run = _run(text, bold=True, size=30)
            ppr = "<w:spacing w:before=\"120\" w:after=\"120\"/>"
        elif style == "h1":
            run = _run(text, bold=True, size=24)
            ppr = "<w:spacing w:before=\"280\" w:after=\"80\"/>"
        elif style == "bullet":
            run = _run("•  " + text, bold=True)
            ppr = "<w:ind w:left=\"360\" w:hanging=\"240\"/><w:spacing w:before=\"140\" w:after=\"40\"/>"
        elif style == "sub":
            label, _, rest = text.partition(": ")
            run = _run(label + ": ", bold=True, size=20) + _run(rest, size=20)
            ppr = "<w:ind w:left=\"720\"/><w:spacing w:after=\"20\"/>"
        else:
            run = _run(text)
        paras.append("<w:p><w:pPr>%s</w:pPr>%s</w:p>" % (ppr, run))
    body = ("<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>"
            "<w:document xmlns:w=\"http://schemas.openxmlformats.org/wordprocessingml/2006/main\"><w:body>%s"
            "<w:sectPr><w:pgSz w:w=\"12240\" w:h=\"15840\"/><w:pgMar w:top=\"1080\" w:right=\"1080\" "
            "w:bottom=\"1080\" w:left=\"1080\" w:header=\"720\" w:footer=\"720\" w:gutter=\"0\"/></w:sectPr>"
            "</w:body></w:document>") % "".join(paras)
    files = {
        "[Content_Types].xml": "<?xml version=\"1.0\" encoding=\"UTF-8\"?><Types xmlns=\"http://schemas.openxmlformats.org/package/2006/content-types\"><Default Extension=\"rels\" ContentType=\"application/vnd.openxmlformats-package.relationships+xml\"/><Default Extension=\"xml\" ContentType=\"application/xml\"/><Override PartName=\"/word/document.xml\" ContentType=\"application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml\"/></Types>",
        "_rels/.rels": "<?xml version=\"1.0\" encoding=\"UTF-8\"?><Relationships xmlns=\"http://schemas.openxmlformats.org/package/2006/relationships\"><Relationship Id=\"rId1\" Type=\"http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument\" Target=\"word/document.xml\"/></Relationships>",
        "word/document.xml": body,
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, content in files.items():
            z.writestr(name, content)
    return buf.getvalue()
