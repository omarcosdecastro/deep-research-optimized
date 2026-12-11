# Author: Marcos de Castro
# X/Twitter: @oMarcosdeCastro
# SPDX-License-Identifier: Apache-2.0
"""URL validation and opt-in, bounded HTTP checks for the citation CLI."""
from __future__ import annotations

import http.client
import ipaddress
import json
import re
import socket
import urllib.error
import urllib.parse
import urllib.request

USER_AGENT = "Mozilla/5.0 (compatible; citation-check/3.2)"
NETWORK_ERRORS = (OSError, http.client.HTTPException, ValueError, OverflowError)


def parse_http_url(url: str) -> urllib.parse.SplitResult | None:
    if re.search(r"[\s\x00-\x1f\x7f\\]", url):
        return None
    try:
        parts = urllib.parse.urlsplit(url)
        if parts.scheme not in {"http", "https"} or not parts.hostname or parts.username is not None:
            return None
        if parts.port == 0 or parts.netloc.endswith(":") or "%" in parts.hostname:
            return None
        parts.hostname.encode("idna")
    except ValueError:
        return None
    return parts


def request_url(parts: urllib.parse.SplitResult) -> str:
    """Encode non-ASCII text once and omit the client-side fragment."""
    host = parts.hostname.encode("idna").decode("ascii")
    if ":" in host:
        host = f"[{host}]"
    if parts.port:
        host += f":{parts.port}"
    path = urllib.parse.quote(parts.path, safe="/:@!$&'()*+,;=-._~%")
    query = urllib.parse.quote(parts.query, safe="/?:@!$&'()*+,;=-._~%[]")
    return urllib.parse.urlunsplit((parts.scheme, host, path, query, ""))


def is_public_host(host: str) -> bool:
    addresses = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
    for info in addresses:
        address = ipaddress.ip_address(str(info[4][0]).split("%")[0])
        if not address.is_global or address.is_multicast:
            return False
    return bool(addresses)


class PublicRedirects(urllib.request.HTTPRedirectHandler):
    max_redirections = 5

    def __init__(self, allow_private: bool) -> None:
        self.allow_private = allow_private

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = parse_http_url(newurl)
        if target is None:
            raise urllib.error.URLError("redirect to an invalid HTTP(S) URL")
        if not self.allow_private and not is_public_host(target.hostname):
            raise urllib.error.URLError("redirect to a non-public host")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch_status(url: str, timeout: float, allow_private: bool) -> tuple[str, str]:
    parts = parse_http_url(url)
    if parts is None:
        return "DEAD", "invalid HTTP(S) URL"
    try:
        if not allow_private and not is_public_host(parts.hostname):
            return "UNKNOWN", "skipped non-public host"
    except socket.gaierror as error:
        if error.errno == socket.EAI_NONAME:
            return "DEAD", "host does not resolve"
        return "UNKNOWN", "DNS lookup failed"
    except NETWORK_ERRORS:
        return "UNKNOWN", "host lookup failed"

    opener = urllib.request.build_opener(PublicRedirects(allow_private))
    target = request_url(parts)
    last = ""
    for method in ("HEAD", "GET"):
        headers = {"User-Agent": USER_AGENT, "Accept": "*/*"}
        if method == "GET":
            headers["Range"] = "bytes=0-1023"
        try:
            request = urllib.request.Request(target, method=method, headers=headers)
            with opener.open(request, timeout=timeout) as response:
                return "LIVE", f"HTTP {response.status}"
        except urllib.error.HTTPError as error:
            error.close()
            last = f"HTTP {error.code}"
            if method == "HEAD":
                continue
            if error.code in (404, 410):
                return "DEAD", last
            if error.code in (401, 403, 429, 451):
                return "BLOCKED", last
        except NETWORK_ERRORS as error:
            reason = getattr(error, "reason", error)
            last = type(reason).__name__ if isinstance(reason, BaseException) else str(reason)[:120]
    return "UNKNOWN", last


def wayback_has_snapshot(url: str, timeout: float) -> bool | None:
    parts = parse_http_url(url)
    if parts is None:
        return None
    try:
        if not is_public_host(parts.hostname):
            return None
        query = urllib.parse.urlencode({"url": request_url(parts)})
        request = urllib.request.Request(
            f"https://archive.org/wayback/available?{query}", headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = json.loads(response.read(65536))
    except (NETWORK_ERRORS + (RecursionError,)):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("archived_snapshots"), dict):
        return None
    snapshots = data["archived_snapshots"]
    if not snapshots:
        return False
    closest = snapshots.get("closest")
    if isinstance(closest, dict) and isinstance(closest.get("available"), bool):
        return closest["available"]
    return None
