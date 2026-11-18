"""Capture a live website: find its pages, fetch them, and save each as a document."""
import gzip
import re
import urllib.parse
import urllib.request
import urllib.robotparser
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser

UA = "Mozilla/5.0 (compatible; RedFlagReview/1.0; attorney review tool)"
MAX_PAGES = 40
MAX_BYTES = 3_000_000
SKIP_EXT = re.compile(r"\.(pdf|jpe?g|png|gif|svg|webp|ico|css|js|json|xml|zip|mp4|mp3|mov|woff2?|ttf|docx?|xlsx?|pptx?)$", re.I)
# Pages most likely to matter in a red flag review are captured first.
PRIORITY = ["privacy", "terms", "pricing", "price", "plans", "faq", "how-it-works", "how", "about", "services",
            "treatment", "conditions", "medication", "product", "science", "clinical", "results", "reviews",
            "security", "hipaa", "providers", "clinicians", "doctors", "insurance", "medicare", "ai", "app"]


class CaptureError(Exception):
    pass


def domain_of(url):
    u = url if "://" in url else "https://" + url
    return urllib.parse.urlsplit(u).netloc.lower().replace("www.", "") or url


def normalize(url):
    url = url.strip()
    if not re.match(r"^https?://", url, re.I):
        url = "https://" + url
    p = urllib.parse.urlsplit(url)
    if not p.netloc:
        raise CaptureError("That does not look like a web address.")
    return urllib.parse.urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path or "/", p.query, ""))


def fetch(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
                                               "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        ctype = r.headers.get("Content-Type", "")
        data = r.read(MAX_BYTES)
        if r.headers.get("Content-Encoding") == "gzip":
            data = gzip.decompress(data)
        return r.geturl(), ctype, data


class _Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.icons = []   # (rank, url): lower rank is better

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "a" and a.get("href"):
            self.links.append(a["href"])
        if tag == "link" and a.get("href"):
            rel = (a.get("rel") or "").lower()
            size = max([int(x) for x in re.findall(r"(\d+)x\d+", a.get("sizes") or "")] or [0])
            if "apple-touch-icon" in rel:
                self.icons.append((2, a["href"]))
            elif "icon" in rel:
                self.icons.append((3 if size >= 64 or a["href"].endswith(".svg") else 4, a["href"]))
        if tag == "img":
            hint = " ".join((a.get(k) or "") for k in ("src", "alt", "class", "id")).lower()
            if "logo" in hint and a.get("src") and not a["src"].startswith("data:"):
                self.icons.append((0, a["src"]))


def _same_site(a, b):
    def strip(h):
        return re.sub(r"^www\.", "", h.split(":")[0].lower())
    return strip(a) == strip(b)


def _clean(base, href):
    href = href.strip()
    if href.startswith(("mailto:", "tel:", "javascript:", "#")):
        return None
    u = urllib.parse.urljoin(base, href)
    p = urllib.parse.urlsplit(u)
    if p.scheme not in ("http", "https") or SKIP_EXT.search(p.path):
        return None
    return urllib.parse.urlunsplit((p.scheme, p.netloc.lower(), p.path or "/", p.query, ""))


def _score(url):
    path = urllib.parse.urlsplit(url).path.lower()
    depth = path.strip("/").count("/")
    for n, word in enumerate(PRIORITY):
        if word in path:
            return (0, n, depth, len(path))
    blog = any(w in path for w in ("blog", "news", "article", "press", "careers", "jobs", "tag/", "category/"))
    return (2 if blog else 1, 0, depth, len(path))


INLINE_SVG = re.compile(
    r"""<svg\b[^>]*(?:class|id|aria-label|title)\s*=\s*["'][^"']*logo[^"']*["'][^>]*>.*?</svg>"""
    r"""|<(?:a|div|span)\b[^>]*(?:class|id|aria-label)\s*=\s*["'][^"']*logo[^"']*["'][^>]*>\s*(<svg\b.*?</svg>)""",
    re.I | re.S)


GENERIC = {"home", "homepage", "home page", "welcome", "index", "official site", "official website"}


def site_name(html, fallback=""):
    """The company name from the home page: og:site_name, else the useful part of the title."""
    text = html.decode("utf-8", "replace") if isinstance(html, bytes) else html
    m = re.search(r"""<meta[^>]+property=["']og:site_name["'][^>]+content=["']([^"']+)""", text, re.I) or \
        re.search(r"""<meta[^>]+content=["']([^"']+)["'][^>]+property=["']og:site_name""", text, re.I)
    if m:
        return _unescape(m.group(1)).strip()
    m = re.search(r"<title[^>]*>(.*?)</title>", text, re.I | re.S)
    if m:
        parts = [p.strip() for p in re.split(r"\s[|\u2013\u2014-]\s|:\s", _unescape(m.group(1))) if p.strip()]
        parts = [p for p in parts if p.lower() not in GENERIC]
        stem = re.sub(r"[^a-z]", "", fallback.split(".")[0].lower())
        for p in parts:
            if stem and len(stem) > 3 and stem[:5] in re.sub(r"[^a-z]", "", p.lower()):
                return p[:60]
        if parts:
            return parts[0][:60]
    return fallback


def _unescape(s):
    import html as h
    return re.sub(r"\s+", " ", h.unescape(s))


def find_logo(home_url, html):
    """Return (extension, bytes) of the site's logo, or None. Header logos first, then app icons, then the favicon."""
    text = html.decode("utf-8", "replace")
    m = INLINE_SVG.search(text)
    inline = None
    if m:
        svg = m.group(1) or m.group(0)
        if "xmlns=" not in svg[:200]:
            svg = svg.replace("<svg", '<svg xmlns="http://www.w3.org/2000/svg"', 1)
        if len(svg) < 300000 and "<script" not in svg.lower():
            inline = (".svg", svg.encode())
    p = _Links()
    try:
        p.feed(html.decode("utf-8", "replace"))
    except Exception:
        return None
    ranked = sorted(p.icons, key=lambda x: x[0])
    if inline and (not ranked or ranked[0][0] > 0):
        return inline
    cands = [urllib.parse.urljoin(home_url, u) for _, u in ranked]
    cands.append(urllib.parse.urljoin(home_url, "/favicon.ico"))
    types = {"image/png": ".png", "image/svg+xml": ".svg", "image/jpeg": ".jpg", "image/webp": ".webp",
             "image/x-icon": ".ico", "image/vnd.microsoft.icon": ".ico", "image/gif": ".gif"}
    for u in cands[:6]:
        try:
            _, ctype, data = fetch(u, timeout=10)
        except Exception:
            continue
        ext = types.get(ctype.split(";")[0].strip().lower())
        if ext and 0 < len(data) < 1_000_000:
            return ext, data
    return inline


def discover(start, log=lambda m: None):
    """Return (home_url, list of candidate page URLs, home bytes)."""
    final, ctype, home = fetch(start)
    if "html" not in ctype.lower():
        raise CaptureError("The address did not return a web page.")
    host = urllib.parse.urlsplit(final).netloc
    root = "%s://%s" % (urllib.parse.urlsplit(final).scheme, host)
    robots = urllib.robotparser.RobotFileParser()
    try:
        robots.parse(fetch(root + "/robots.txt", timeout=10)[2].decode("utf-8", "replace").splitlines())
    except Exception:
        robots.parse([])
    found = []

    def add(u):
        if u and _same_site(urllib.parse.urlsplit(u).netloc, host) and u not in found and u != final \
                and robots.can_fetch(UA, u):
            found.append(u)

    p = _Links()
    p.feed(home.decode("utf-8", "replace"))
    for h in p.links:
        add(_clean(final, h))
    try:
        sm = fetch(root + "/sitemap.xml", timeout=15)[2].decode("utf-8", "replace")
        locs = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", sm)
        subs = [l for l in locs if l.endswith(".xml")][:3]
        for s in subs:
            try:
                locs += re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", fetch(s, timeout=15)[2].decode("utf-8", "replace"))
            except Exception:
                pass
        for l in locs:
            if not l.endswith(".xml"):
                add(_clean(final, l))
    except Exception:
        pass
    log("Found %d pages linked from the home page and sitemap." % len(found))
    found.sort(key=_score)
    return final, found[:MAX_PAGES - 1], home


def page_name(url, used):
    path = re.sub(r"\.(html?|php|aspx?)$", "", urllib.parse.urlsplit(url).path.strip("/"), flags=re.I)
    name = re.sub(r"[^a-z0-9]+", "-", path.lower()).strip("-") or "index"
    name = name[:80]
    base, n = name, 2
    while name in used:
        name = "%s-%d" % (base, n)
        n += 1
    used.add(name)
    return "website/%s.html" % name


def capture(start, log=lambda m: None):
    """Returns (files, urls, problems, logo). files: list of (path, bytes). urls: path -> url. logo: (ext, bytes) or None."""
    start = normalize(start)
    try:
        home_url, pages, home = discover(start, log)
    except CaptureError:
        raise
    except Exception as e:
        raise CaptureError("Could not open %s (%s)." % (start, getattr(e, "reason", e)))
    used = set()
    files, urls, problems = [], {}, []
    name = page_name(home_url, used)
    files.append((name, home))
    urls[name] = home_url

    def get(u):
        try:
            final, ctype, data = fetch(u)
            if "html" not in ctype.lower():
                return u, None, "Not a web page (%s)." % ctype.split(";")[0]
            return u, data, None
        except Exception as e:
            return u, None, "Could not fetch (%s)." % getattr(e, "code", getattr(e, "reason", e.__class__.__name__))

    with ThreadPoolExecutor(max_workers=6) as pool:
        for u, data, err in pool.map(get, pages):
            if err:
                problems.append({"path": u, "reason": err})
                continue
            n = page_name(u, used)
            files.append((n, data))
            urls[n] = u
    log("Fetched %d pages." % len(files))
    logo = find_logo(home_url, home)
    return files, urls, problems, logo
