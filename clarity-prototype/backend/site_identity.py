"""Name a website from its entry page and captured metadata, never fetch order."""
import re
from html import unescape
from urllib.parse import urlsplit
from bs4 import BeautifulSoup

_GENERIC = re.compile(r"^(?:home|welcome|legal|legal information|privacy(?: policy| notice)?|cookie(?:s)?(?: policy| notice| settings)?|terms(?: of (?:use|service))?(?: and conditions)?|terms & conditions|our approach|services?|about(?: us)?|contact(?: us)?|policies|disclaimer|accessibility|security|billing|pricing|index)$", re.I)
_SPLIT = re.compile(r"\s*[|\u2013\u2014]\s*|\s+-\s+|:\s+")


def generic_title(value):
    return bool(_GENERIC.fullmatch(str(value or '').strip()))


def title_name(value):
    title = re.sub(r'\s+', ' ', unescape(str(value or ''))).strip()
    for part in _SPLIT.split(title):
        part = part.strip()
        if part and not generic_title(part):
            part = re.sub(r'\s+(?:privacy policy|privacy notice|cookie policy|terms of service|terms of use)$', '', part, flags=re.I).strip()
            return part[:120]
    return ''


def page_key(url):
    parts = urlsplit(url)
    path = re.sub(r'/index\.html?$', '', parts.path, flags=re.I).rstrip('/')
    return parts.netloc.lower().removeprefix('www.'), path


def website_name(url, discovered_title='', sources=()):
    same_site = []
    for source in sources:
        if source.get('kind') in ('document', 'technical'): continue
        if page_key(source.get('url', ''))[0] == page_key(url)[0]: same_site.append(source)
    entry = next((source for source in same_site if page_key(source.get('url', '')) == page_key(url)), None)
    if entry:
        soup = BeautifulSoup(entry.get('html') or '', 'html.parser')
        name = soup.find('meta', attrs={'property': 'og:site_name'})
        if name and title_name(name.get('content')): return title_name(name['content'])
        if title_name(entry.get('title')): return title_name(entry['title'])
    if title_name(discovered_title): return title_name(discovered_title)
    # A policy title such as "Privacy | Bloom" still supplies the site's explicit name.
    for source in same_site:
        if len(_SPLIT.split(source.get('title') or '')) > 1 and title_name(source.get('title')):
            return title_name(source['title'])
    parts = urlsplit(url)
    host = (parts.hostname or url).removeprefix('www.')
    if host.endswith(('.github.io', '.pages.dev')) and parts.path.strip('/'):
        return f"{host}/{parts.path.strip('/').split('/')[0]}"[:120]
    return host[:120]
