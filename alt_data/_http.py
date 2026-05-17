"""Shared HTTP utilities for alt-data fetchers."""
import gzip
import time
import urllib.request
import urllib.error
import zlib

DEFAULT_UA = "HypothesisTester thepeteryuanlu@gmail.com"


def fetch(url, host=None, ua=DEFAULT_UA, accept=None, retries=3, sleep=1.0):
    """Fetch a URL, handling gzip/deflate and SEC's Host requirement.
    Returns response bytes. Raises on final failure."""
    last_err = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url)
            req.add_header("User-Agent", ua)
            req.add_header("Accept-Encoding", "gzip, deflate")
            if accept:
                req.add_header("Accept", accept)
            if host:
                req.add_header("Host", host)
            with urllib.request.urlopen(req, timeout=45) as resp:
                raw = resp.read()
                enc = resp.headers.get("Content-Encoding", "")
                if enc == "gzip":
                    return gzip.decompress(raw)
                if enc == "deflate":
                    return zlib.decompress(raw)
                return raw
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError) as e:
            last_err = e
            if attempt < retries - 1:
                time.sleep(sleep * (attempt + 1))
                continue
            raise
    raise last_err
