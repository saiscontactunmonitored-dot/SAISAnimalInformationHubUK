#!/usr/bin/env python3
"""Hourly live health checks for the SAIS Animal Information Hub UK."""
import sys
import urllib.request
import xml.etree.ElementTree as ET
from urllib.parse import urlparse

BASE = "https://information.somersetanimalinformationservices.com"
HEADERS = {"User-Agent": "SAIS-Hub-Monitor/1.0 (+https://github.com/saiscontactunmonitored-dot/SAISAnimalInformationHubUK)"}

def fetch(url, expected=None):
    request = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=30) as response:
        status = response.status
        body = response.read()
        final_url = response.geturl()
        if status != 200:
            raise RuntimeError(f"{url} returned HTTP {status}")
        if expected == "html" and b"<html" not in body[:5000].lower():
            raise RuntimeError(f"{url} did not return an HTML document")
        return body, final_url, status

def main():
    # Check the public homepage and confirm it resolves to the intended Hub domain.
    home, final_url, _ = fetch(BASE + "/", "html")
    if urlparse(final_url).hostname != urlparse(BASE).hostname:
        raise RuntimeError(f"Homepage redirected to an unexpected host: {final_url}")
    if len(home) < 1000:
        raise RuntimeError("Homepage response is unexpectedly small")

    # Verify the sitemap is valid XML and contains pages on the live Hub domain.
    sitemap, _, _ = fetch(BASE + "/sitemap.xml")
    try:
        root = ET.fromstring(sitemap)
    except ET.ParseError as exc:
        raise RuntimeError(f"Sitemap is not valid XML: {exc}")
    ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    urls = [node.text.strip() for node in root.findall(".//sm:loc", ns) if node.text and node.text.strip()]
    if not urls:
        raise RuntimeError("Sitemap contains no page URLs")
    for url in urls:
        parsed = urlparse(url)
        if parsed.scheme != "https" or parsed.hostname != urlparse(BASE).hostname:
            raise RuntimeError(f"Sitemap contains an unexpected URL: {url}")

    # Check a spread of real sitemap pages, including first and last entries.
    sample = list(dict.fromkeys(urls))
    if len(sample) > 8:
        indices = sorted({round(i * (len(sample) - 1) / 7) for i in range(8)})
        sample = [sample[i] for i in indices]
    for url in sample:
        fetch(url, "html")

    # Check key PWA/offline resources without changing or executing them.
    for path in ("/sw.js", "/offline.html", "/robots.txt"):
        body, _, _ = fetch(BASE + path)
        if not body:
            raise RuntimeError(f"Key resource is empty: {path}")

    print(f"MONITOR OK: homepage HTTP 200; sitemap valid with {len(urls)} URLs; {len(sample)} content pages HTTP 200; service worker, offline page and robots.txt available.")

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"MONITOR FAILED: {exc}", file=sys.stderr)
        raise
