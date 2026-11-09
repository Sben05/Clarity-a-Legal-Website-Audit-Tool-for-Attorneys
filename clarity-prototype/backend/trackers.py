"""Map network hosts to companies and categories, and match companies to policy wording.

Curated and small on purpose. It covers the usual advertising, analytics, replay,
chat and embed vendors. A host that is not listed is reported as unclassified,
never guessed. Extend TRACKERS or load a larger list (for example Tracker Radar)
into the same shape.
"""
import re

# domain suffix -> (company, category, names a policy might use)
TRACKERS = {}


def add(company, category, domains, names=()):
    for d in domains:
        TRACKERS[d] = (company, category, tuple(n.lower() for n in (company, *names)))


add("Meta", "advertising", ["facebook.com", "facebook.net", "fbcdn.net", "connect.facebook.net", "instagram.com"], ["facebook", "meta pixel", "facebook pixel", "instagram"])
add("Google Ads", "advertising", ["doubleclick.net", "googleadservices.com", "googlesyndication.com", "ads.google.com"], ["google ads", "doubleclick", "google advertising", "adwords"])
add("Google Analytics", "analytics", ["google-analytics.com", "analytics.google.com", "googletagmanager.com"], ["google analytics", "google tag manager", "ga4"])
add("Google", "embed", ["youtube.com", "youtube-nocookie.com", "ytimg.com", "maps.googleapis.com", "gstatic.com", "recaptcha.net"], ["youtube", "google maps", "recaptcha", "google"])
add("TikTok", "advertising", ["tiktok.com", "analytics.tiktok.com", "byteoversea.com"], ["tiktok pixel", "tik tok"])
add("LinkedIn", "advertising", ["linkedin.com", "licdn.com", "ads.linkedin.com"], ["linkedin insight", "linkedin"])
add("Pinterest", "advertising", ["pinterest.com", "pinimg.com", "ct.pinterest.com"], ["pinterest tag"])
add("Snap", "advertising", ["snapchat.com", "sc-static.net", "tr.snapchat.com"], ["snapchat", "snap pixel"])
add("X (Twitter)", "advertising", ["twitter.com", "t.co", "ads-twitter.com", "x.com"], ["twitter", "x pixel"])
add("Reddit", "advertising", ["reddit.com", "redditstatic.com", "alb.reddit.com"], ["reddit pixel"])
add("Microsoft Advertising", "advertising", ["bat.bing.com", "bing.com"], ["bing ads", "microsoft ads", "uet", "microsoft advertising"])
add("Microsoft Clarity", "session replay", ["clarity.ms"], ["clarity"])
add("Amazon Ads", "advertising", ["amazon-adsystem.com"], ["amazon advertising"])
add("Criteo", "advertising", ["criteo.com", "criteo.net"], [])
add("Taboola", "advertising", ["taboola.com"], [])
add("Outbrain", "advertising", ["outbrain.com", "outbrainimg.com"], [])
add("The Trade Desk", "advertising", ["adsrvr.org"], ["trade desk"])
add("Hotjar", "session replay", ["hotjar.com", "hotjar.io"], [])
add("FullStory", "session replay", ["fullstory.com"], ["full story"])
add("LogRocket", "session replay", ["logrocket.com", "lr-ingest.io"], [])
add("Mouseflow", "session replay", ["mouseflow.com"], [])
add("Lucky Orange", "session replay", ["luckyorange.com", "luckyorange.net"], [])
add("Crazy Egg", "session replay", ["crazyegg.com"], [])
add("Heap", "analytics", ["heap.io", "heapanalytics.com"], [])
add("Mixpanel", "analytics", ["mixpanel.com"], [])
add("Amplitude", "analytics", ["amplitude.com"], [])
add("Segment", "analytics", ["segment.com", "segment.io"], ["twilio segment"])
add("Adobe", "analytics", ["omtrdc.net", "demdex.net", "adobedtm.com", "2o7.net"], ["adobe analytics", "adobe experience"])
add("HubSpot", "marketing", ["hubspot.com", "hs-analytics.net", "hs-scripts.com", "hsforms.com", "hubapi.com", "hsadspixel.net"], [])
add("Salesforce", "marketing", ["salesforce.com", "pardot.com", "exacttarget.com"], ["pardot"])
add("Marketo", "marketing", ["marketo.com", "mktoresp.com"], [])
add("Klaviyo", "marketing", ["klaviyo.com"], [])
add("Mailchimp", "marketing", ["mailchimp.com", "list-manage.com"], [])
add("Intercom", "chat", ["intercom.io", "intercomcdn.com"], [])
add("Drift", "chat", ["drift.com", "driftt.com"], [])
add("Zendesk", "chat", ["zendesk.com", "zdassets.com"], [])
add("LiveChat", "chat", ["livechatinc.com"], [])
add("Tidio", "chat", ["tidio.co"], [])
add("Calendly", "embed", ["calendly.com"], [])
add("Typeform", "embed", ["typeform.com"], [])
add("Vimeo", "embed", ["vimeo.com", "vimeocdn.com"], [])
add("Stripe", "functional", ["stripe.com", "stripe.network"], [])
add("Cloudflare", "functional", ["cloudflare.com", "cloudflareinsights.com", "cdnjs.cloudflare.com"], [])
add("OneTrust", "consent", ["onetrust.com", "cookielaw.org"], [])
add("Osano", "consent", ["osano.com"], [])
add("Cookiebot", "consent", ["cookiebot.com"], [])
add("TrustArc", "consent", ["trustarc.com", "truste.com"], [])
add("Sentry", "functional", ["sentry.io"], [])
add("Datadog", "functional", ["datadoghq.com"], [])

# Categories where a transmission from a health page is the concern.
SENSITIVE_CATEGORIES = {"advertising", "session replay"}
HEALTH_PATH = re.compile(r"symptom|appointment|book|schedule|intake|assess|quiz|screening|consult|get-?started|checkout|enroll|sign-?up|register|treatment|condition|therapy|prescri|medication|mental|anxiety|depress|adhd|addiction|fertility|pregnan|std|hiv|diagnos|results|pricing|plans?", re.I)


def classify(host):
    """Return (company, category, names) for a host, or None."""
    host = (host or "").lower().rstrip(".")
    parts = host.split(".")
    for i in range(len(parts) - 1):
        suffix = ".".join(parts[i:])
        if suffix in TRACKERS:
            return TRACKERS[suffix]
    return None


def mentioned(names, text):
    """Find a company name or alias in policy text. Returns the surrounding quote or None."""
    for name in names:
        match = re.search(r"(?<![A-Za-z0-9])" + re.escape(name) + r"(?![A-Za-z0-9])", text, re.I)
        if match:
            return text[max(0, match.start() - 90):match.end() + 140].strip()
    return None


def is_sensitive_page(url, title=""):
    return bool(HEALTH_PATH.search(url.split("://", 1)[-1].split("/", 1)[-1] + " " + title))
