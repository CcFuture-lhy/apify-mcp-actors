"""Core B2B Website Contact, Tech Stack & Redesign Lead Audit Engine.

Zero-browser, 256MB-RAM async HTTP crawler that extracts:
- Verified public business emails (excluding image/font/placeholder addresses)
- Phone numbers & clickable tel: link validation (detecting malformed/missing tel:)
- Social profile links (LinkedIn, Facebook, Instagram, X/Twitter, YouTube, TikTok)
- CMS, frontend, booking & analytics tech stack signatures
- SEO/mobile/UX issues, copyright staleness & 0-100 Redesign Opportunity Score + pitch hooks
"""

from __future__ import annotations

import ipaddress
import re
import socket
from datetime import datetime, timezone
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urljoin, urlparse

import httpx

EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,12}")
PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s.\-]?)?(?:\(\d{2,4}\)|\d{2,4})[\s.\-]\d{3,4}[\s.\-]\d{3,4}")
COPYRIGHT_RE = re.compile(r"(?:©|&copy;|copyright)\s*(?:19|20)\d{2}(?:\s*[-–]\s*((?:19|20)\d{2}))?", re.I)
BAD_EMAIL_DOMAINS = {
    "example.com", "example.org", "sentry.io", "wixpress.com", "domain.com",
    "email.com", "yoursite.com", "yourdomain.com", "test.com", "placeholder.com",
}
BAD_EMAIL_EXTS = (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".woff", ".woff2", ".css", ".js")

SOCIAL_PATTERNS = {
    "linkedin": re.compile(r"https?://(?:www\.)?linkedin\.com/(?:company|in)/[^\s\"'<>]+", re.I),
    "facebook": re.compile(r"https?://(?:www\.)?facebook\.com/(?!sharer|share\.php)[^\s\"'<>]+", re.I),
    "instagram": re.compile(r"https?://(?:www\.)?instagram\.com/[^\s\"'<>]+", re.I),
    "x_twitter": re.compile(r"https?://(?:www\.)?(?:twitter\.com|x\.com)/(?!intent|share)[^\s\"'<>]+", re.I),
    "youtube": re.compile(r"https?://(?:www\.)?youtube\.com/(?:@|channel/|c/|user/)[^\s\"'<>]+", re.I),
    "tiktok": re.compile(r"https?://(?:www\.)?tiktok\.com/@[^\s\"'<>]+", re.I),
}

TECH_SIGNATURES: list[tuple[str, str]] = [
    ("WordPress", "wp-content/"),
    ("Shopify", "cdn.shopify.com"),
    ("Wix", "wixstatic.com"),
    ("Squarespace", "static1.squarespace.com"),
    ("Webflow", "assets.website-files.com"),
    ("GoDaddy Builder", "img1.wsimg.com"),
    ("React / Next.js", "__NEXT_DATA__"),
    ("Google Analytics 4", "googletagmanager.com/gtag"),
    ("Google Tag Manager", "googletagmanager.com/gtm.js"),
    ("Meta Pixel", "connect.facebook.net/en_US/fbevents.js"),
    ("HubSpot", "js.hs-scripts.com"),
    ("Calendly", "assets.calendly.com"),
    ("UserWay Overlay", "cdn.userway.org"),
    ("Cloudflare", "cloudflareinsights.com"),
]


def normalize_and_validate_url(raw: str) -> str:
    """Normalize domain/URL and block private/loopback/link-local SSRF targets."""
    u = raw.strip()
    if not u:
        raise ValueError("Empty URL")
    if not re.match(r"^https?://", u, re.I):
        u = "https://" + u
    parsed = urlparse(u)
    host = (parsed.hostname or "").strip().lower()
    if parsed.scheme not in ("http", "https") or not host or "." not in host:
        raise ValueError(f"Invalid public URL: {raw}")
    if host in ("localhost", "127.0.0.1", "0.0.0.0", "::1") or host.endswith(".local") or host.endswith(".internal"):
        raise ValueError(f"Blocked internal host: {host}")
    try:
        ip = ipaddress.ip_address(host)
        if not ip.is_global:
            raise ValueError(f"Blocked non-global IP: {host}")
    except ValueError:
        try:
            infos = socket.getaddrinfo(host, None)
            for info in infos:
                addr = ipaddress.ip_address(info[4][0])
                if not addr.is_global:
                    raise ValueError(f"Blocked private DNS target for {host}")
        except socket.gaierror:
            pass
    return f"{parsed.scheme}://{parsed.netloc}{parsed.path or '/'}"


class _PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.title_chunks: list[str] = []
        self._in_title = False
        self._in_h1 = False
        self._in_script_or_style = False
        self.h1s: list[str] = []
        self.meta_desc = ""
        self.has_viewport = False
        self.forms_count = 0
        self.links: list[str] = []
        self.mailto_emails: list[str] = []
        self.tel_links: list[str] = []
        self.text_chunks: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        ad = {k.lower(): (v or "") for k, v in attrs}
        if t == "title":
            self._in_title = True
        elif t == "h1":
            self._in_h1 = True
        elif t in ("script", "style", "noscript"):
            self._in_script_or_style = True
        elif t == "form":
            self.forms_count += 1
        elif t == "meta":
            name = ad.get("name", "").lower()
            if name == "description" and not self.meta_desc:
                self.meta_desc = ad.get("content", "").strip()
            elif name == "viewport":
                self.has_viewport = True
        elif t == "a":
            href = ad.get("href", "").strip()
            if href.lower().startswith("mailto:"):
                em = href[7:].split("?")[0].strip().lower()
                if em:
                    self.mailto_emails.append(em)
            elif href.lower().startswith("tel:"):
                self.tel_links.append(href[4:].strip())
            elif href and not href.startswith("#") and not href.lower().startswith("javascript:"):
                self.links.append(href)

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t == "title":
            self._in_title = False
        elif t == "h1":
            self._in_h1 = False
        elif t in ("script", "style", "noscript"):
            self._in_script_or_style = False

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title_chunks.append(data)
        elif self._in_h1:
            txt = data.strip()
            if txt:
                self.h1s.append(txt)
        if not self._in_script_or_style:
            s = data.strip()
            if s:
                self.text_chunks.append(s)


def _clean_emails(candidates: list[str]) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for raw in candidates:
        em = raw.strip().strip(".,;:()[]<>\"'").lower()
        if "@" not in em or len(em) > 90:
            continue
        if em.endswith(BAD_EMAIL_EXTS):
            continue
        domain = em.split("@", 1)[1]
        if domain in BAD_EMAIL_DOMAINS or "." not in domain:
            continue
        if em not in seen:
            seen.add(em)
            out.append(em)
    return out


def _extract_copyright_year(text: str) -> int | None:
    years: list[int] = []
    for m in COPYRIGHT_RE.finditer(text):
        snippet = m.group(0)
        found = [int(y) for y in re.findall(r"(?:19|20)\d{2}", snippet)]
        years.extend(y for y in found if 1995 <= y <= 2030)
    return max(years) if years else None


def _pick_secondary_pages(base_url: str, links: list[str], limit: int) -> list[str]:
    base_host = (urlparse(base_url).hostname or "").lower()
    keywords = ("contact", "about", "book", "schedule", "appointment", "service", "team")
    picked: list[str] = []
    seen = {base_url.rstrip("/")}
    for href in links:
        full = urljoin(base_url, href).split("#")[0]
        p = urlparse(full)
        if (p.hostname or "").lower() != base_host or p.scheme not in ("http", "https"):
            continue
        key = full.rstrip("/")
        if key in seen:
            continue
        path_low = p.path.lower()
        if any(k in path_low for k in keywords) and not path_low.endswith((".pdf", ".jpg", ".png", ".zip")):
            seen.add(key)
            picked.append(full)
            if len(picked) >= limit:
                break
    return picked


async def enrich_and_audit_website(
    raw_url: str,
    crawl_contact_pages: bool = True,
    max_pages_per_site: int = 3,
    timeout_seconds: int = 12,
    client: httpx.AsyncClient | None = None,
) -> dict[str, Any]:
    """Fetch and enrich a single B2B website, returning contacts, tech stack, and redesign opportunity score."""
    url = normalize_and_validate_url(raw_url)
    own_client = client is None
    if own_client:
        client = httpx.AsyncClient(
            timeout=httpx.Timeout(timeout_seconds),
            follow_redirects=True,
            headers={"User-Agent": "CCFuture-B2B-AuditBot/1.0 (+https://ccfuture-lhy.github.io/)"},
        )
    try:
        pages_crawled: list[str] = []
        emails: list[str] = []
        phones: list[str] = []
        tel_links: list[str] = []
        socials: dict[str, str] = {}
        tech: set[str] = set()
        forms_total = 0
        title = ""
        meta_desc = ""
        h1_count = 0
        has_viewport = False
        copyright_year: int | None = None
        final_url = url
        status_code = 0

        r0 = await client.get(url)
        status_code = r0.status_code
        final_url = str(r0.url)
        html0 = r0.text or ""
        pages_crawled.append(final_url)

        if "cloudflare" in (r0.headers.get("server", "").lower()):
            tech.add("Cloudflare")

        def process_html(html: str, is_home: bool) -> _PageParser:
            nonlocal forms_total, title, meta_desc, h1_count, has_viewport, copyright_year
            parser = _PageParser()
            parser.feed(html)
            visible_text = " ".join(parser.text_chunks)
            emails.extend(parser.mailto_emails)
            emails.extend(EMAIL_RE.findall(html))
            tel_links.extend(parser.tel_links)
            phones.extend(PHONE_RE.findall(visible_text)[:8])
            forms_total += parser.forms_count
            for net, pat in SOCIAL_PATTERNS.items():
                if net not in socials:
                    m = pat.search(html)
                    if m:
                        socials[net] = m.group(0).rstrip(".,;)\"'")
            low_html = html.lower()
            for name, sig in TECH_SIGNATURES:
                if sig.lower() in low_html:
                    tech.add(name)
            cy = _extract_copyright_year(visible_text)
            if cy and (copyright_year is None or cy > copyright_year):
                copyright_year = cy
            if is_home:
                title = " ".join("".join(parser.title_chunks).split())
                meta_desc = parser.meta_desc
                h1_count = len(parser.h1s)
                has_viewport = parser.has_viewport
            return parser

        p0 = process_html(html0, is_home=True)

        if crawl_contact_pages and max_pages_per_site > 1 and status_code < 400:
            sub_urls = _pick_secondary_pages(final_url, p0.links, max_pages_per_site - 1)
            for su in sub_urls:
                try:
                    rs = await client.get(su)
                    if rs.status_code < 400 and "text/html" in rs.headers.get("content-type", "").lower():
                        pages_crawled.append(str(rs.url))
                        process_html(rs.text or "", is_home=False)
                except Exception:
                    continue

        clean_emails = _clean_emails(emails)
        clean_phones = list(dict.fromkeys(p.strip() for p in phones if len(re.sub(r"\D", "", p)) >= 10))[:6]
        clean_tels = list(dict.fromkeys(tel_links))[:6]
        malformed_tels = [t for t in clean_tels if len(re.sub(r"\D", "", t)) < 10]

        # Compute 0-100 Redesign Opportunity Score (higher = stronger B2B pitch opportunity)
        issues: list[str] = []
        score = 0
        if not final_url.startswith("https://"):
            issues.append("Site is not served over HTTPS")
            score += 25
        if not has_viewport:
            issues.append("Missing mobile viewport meta tag")
            score += 20
        if h1_count == 0:
            issues.append("Missing primary <h1> heading on homepage")
            score += 12
        if len(title) == 0:
            issues.append("Missing <title> tag")
            score += 12
        elif len(title) > 120:
            issues.append(f"Overly long keyword-stuffed <title> tag ({len(title)} chars)")
            score += 15
        if not meta_desc:
            issues.append("Missing meta description")
            score += 8
        if forms_total == 0:
            issues.append("No inline lead/booking <form> detected across crawled pages")
            score += 18
        if clean_phones and not clean_tels:
            issues.append("Phone number displayed in text but not clickable (missing tel: link)")
            score += 14
        if malformed_tels:
            issues.append(f"Potentially broken short tel: link(s): {', '.join(malformed_tels)}")
            score += 20
        current_year = datetime.now(timezone.utc).year
        if copyright_year and copyright_year <= current_year - 2:
            issues.append(f"Outdated copyright footer year ({copyright_year})")
            score += 14
        if "GoDaddy Builder" in tech or "Wix" in tech:
            issues.append("Built on basic drag-and-drop site builder")
            score += 10
        if "UserWay Overlay" in tech:
            issues.append("Relies on third-party accessibility overlay widget")
            score += 8

        opportunity_score = min(100, score)
        tier = "hot" if opportunity_score >= 45 else "warm" if opportunity_score >= 22 else "low"

        return {
            "input_url": raw_url,
            "final_url": final_url,
            "domain": (urlparse(final_url).hostname or "").lower(),
            "http_status": status_code,
            "pages_crawled": pages_crawled,
            "title": title[:200],
            "title_length": len(title),
            "meta_description": meta_desc[:240],
            "emails": clean_emails,
            "primary_email": clean_emails[0] if clean_emails else None,
            "phones": clean_phones,
            "clickable_tel_links": clean_tels,
            "social_links": socials,
            "tech_stack": sorted(tech),
            "forms_detected": forms_total,
            "has_mobile_viewport": has_viewport,
            "h1_count": h1_count,
            "copyright_year": copyright_year,
            "redesign_opportunity_score": opportunity_score,
            "lead_priority": tier,
            "detected_issues": issues,
            "audited_at": datetime.now(timezone.utc).isoformat(),
        }
    finally:
        if own_client:
            await client.aclose()
