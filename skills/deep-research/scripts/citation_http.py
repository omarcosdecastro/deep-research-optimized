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
import ssl
import threading
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from functools import lru_cache

USER_AGENT = "Mozilla/5.0 (compatible; citation-check/3.10)"
NETWORK_ERRORS = (OSError, http.client.HTTPException, ValueError, OverflowError)
MAX_URL_CHARS = 4096
# One URL can take a HEAD, a GET and redirects. This bounds all of them together.
DEADLINE_FACTOR = 3
DNS_CONTROL_HOST = "example.com"
NAT64 = ipaddress.ip_network("64:ff9b::/96")
NAT64_LOCAL = ipaddress.ip_network("64:ff9b:1::/48")
IPV4_COMPATIBLE = ipaddress.ip_network("::/96")


def parse_http_url(url: str) -> urllib.parse.SplitResult | None:
    if len(url) > MAX_URL_CHARS or "\\" in url or re.search(r"\s", url):
        return None
    # Control and invisible format characters can disguise a destination in terminal output.
    if not url.isascii() or not url.isprintable():
        if any(unicodedata.category(character) in {"Cc", "Cf", "Cs"} for character in url):
            return None
    try:
        parts = urllib.parse.urlsplit(url)
        if parts.scheme not in {"http", "https"} or not parts.hostname or parts.username is not None:
            return None
        if parts.port == 0 or parts.netloc.endswith(":") or "%" in parts.hostname:
            return None
        if len(parts.hostname) > 253:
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


def is_public_address(value: str) -> bool:
    address = ipaddress.ip_address(value.split("%")[0])
    if address.version == 6:
        # These forms carry an IPv4 destination that Python can report as global.
        embedded = address.ipv4_mapped or address.sixtofour
        if embedded is None and (address in NAT64 or address in IPV4_COMPATIBLE):
            embedded = ipaddress.ip_address(int(address) & 0xFFFFFFFF)
        if embedded is not None:
            return is_public_address(str(embedded))
        if address.is_site_local or address in NAT64_LOCAL:
            return False
    return address.is_global and not address.is_multicast


def is_public_host(host: str) -> bool:
    addresses = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
    return bool(addresses) and all(is_public_address(str(info[4][0])) for info in addresses)


def uses_proxy(parts: urllib.parse.SplitResult) -> bool:
    return (parts.scheme in urllib.request.getproxies()
            and not urllib.request.proxy_bypass(parts.hostname))


def dns_works() -> bool:
    try:
        return bool(socket.getaddrinfo(DNS_CONTROL_HOST, None, type=socket.SOCK_STREAM))
    except OSError:
        return False


@lru_cache(maxsize=1)
def tls_context() -> ssl.SSLContext:
    return ssl.create_default_context()


class Connector:
    """Open sockets for one URL check, to validated addresses, within a deadline."""

    def __init__(self, allow_private: bool, seconds: float) -> None:
        self.allow_private = allow_private
        self.expired = False
        self._handles: list[socket.socket] = []
        self._lock = threading.Lock()
        self._timer = threading.Timer(seconds, self._expire)
        self._timer.daemon = True

    def __enter__(self) -> Connector:
        self._timer.start()
        return self

    def __exit__(self, *_: object) -> None:
        self._timer.cancel()
        with self._lock:
            for handle in self._handles:
                handle.close()
            self._handles.clear()

    def _expire(self) -> None:
        with self._lock:
            self.expired = True
            for handle in self._handles:
                try:
                    handle.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass

    def _track(self, connection: socket.socket) -> socket.socket:
        with self._lock:
            if self.expired:
                connection.close()
                raise TimeoutError("time limit reached")
            # TLS detaches the original socket. A duplicate handle still reaches the connection.
            self._handles.append(connection.dup())
        return connection

    def proxy(self, address, timeout, source_address=None) -> socket.socket:
        return self._track(socket.create_connection(address, timeout, source_address))

    def direct(self, address, timeout, source_address=None) -> socket.socket:
        """Connect to the address that was checked, so DNS cannot change in between."""
        candidates = socket.getaddrinfo(address[0], address[1], type=socket.SOCK_STREAM)
        if not self.allow_private and not all(is_public_address(str(c[4][0])) for c in candidates):
            raise OSError("non-public address")
        failure: OSError = OSError("no address")
        for family, kind, protocol, _, target in candidates:
            if self.expired:
                break
            connection = None
            try:
                connection = socket.socket(family, kind, protocol)
                connection.settimeout(timeout)
                connection.connect(target)
                return self._track(connection)
            except OSError as error:
                failure = error
                if connection is not None:
                    connection.close()
        raise failure

    def factory(self, connection_type, request):
        proxied = request.has_proxy() or bool(getattr(request, "_tunnel_host", None))

        def build(host, **options):
            connection = connection_type(host, **options)
            connection._create_connection = self.proxy if proxied else self.direct
            return connection
        return build


class CheckedHTTP(urllib.request.HTTPHandler):
    def __init__(self, connector: Connector) -> None:
        super().__init__()
        self.connector = connector

    def http_open(self, req):
        return self.do_open(self.connector.factory(http.client.HTTPConnection, req), req)


class CheckedHTTPS(urllib.request.HTTPSHandler):
    def __init__(self, connector: Connector) -> None:
        super().__init__(context=tls_context())
        self.connector = connector

    def https_open(self, req):
        return self.do_open(
            self.connector.factory(http.client.HTTPSConnection, req), req, context=tls_context())


class PublicRedirects(urllib.request.HTTPRedirectHandler):
    max_redirections = 5

    def __init__(self, allow_private: bool) -> None:
        self.allow_private = allow_private

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        fp.close()  # urllib would otherwise read the whole redirect body
        target = parse_http_url(newurl)
        if target is None:
            raise urllib.error.URLError("redirect to an invalid HTTP(S) URL")
        if not self.allow_private and not is_public_host(target.hostname):
            raise urllib.error.URLError("redirect to a non-public host")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def live_status(requested: str, final: str, code: int) -> tuple[str, str]:
    """A deep link that lands on the home page often means the page is gone."""
    start, end = urllib.parse.urlsplit(requested), urllib.parse.urlsplit(final)
    if start.path.strip("/") and not end.path.strip("/") and not end.query:
        return "UNKNOWN", f"HTTP {code}; redirects to the site root, the page may be gone"
    moved = f"; redirects to {end.hostname}" if end.hostname != start.hostname else ""
    return "LIVE", f"HTTP {code}{moved}"


def fetch_status(url: str, timeout: float, allow_private: bool) -> tuple[str, str]:
    parts = parse_http_url(url)
    if parts is None:
        return "DEAD", "invalid HTTP(S) URL"
    try:
        if not allow_private and not is_public_host(parts.hostname):
            return "UNKNOWN", "skipped non-public host"
    except socket.gaierror as error:
        if error.errno not in {socket.EAI_NONAME, getattr(socket, "EAI_NODATA", socket.EAI_NONAME)}:
            return "UNKNOWN", "DNS lookup failed"
        if uses_proxy(parts):
            return "UNKNOWN", "host does not resolve locally; a proxy is configured"
        # An offline machine gives the same error as a host that does not exist.
        if not dns_works():
            return "UNKNOWN", "DNS is unavailable"
        return "DEAD", "host does not resolve"
    except NETWORK_ERRORS:
        return "UNKNOWN", "host lookup failed"

    target = request_url(parts)
    last = ""
    with Connector(allow_private, timeout * DEADLINE_FACTOR) as connector:
        opener = urllib.request.build_opener(
            PublicRedirects(allow_private), CheckedHTTP(connector), CheckedHTTPS(connector))
        for method in ("HEAD", "GET"):
            headers = {"User-Agent": USER_AGENT, "Accept": "*/*"}
            if method == "GET":
                headers["Range"] = "bytes=0-1023"
            try:
                request = urllib.request.Request(target, method=method, headers=headers)
                with opener.open(request, timeout=timeout) as response:
                    if connector.expired:  # the cut connection looks like complete headers
                        return "UNKNOWN", "time limit reached"
                    return live_status(target, response.url, response.status)
            except urllib.error.HTTPError as error:
                error.close()
                last = f"HTTP {error.code}"
                if method == "HEAD":
                    continue
                if error.code in (404, 410):
                    return "DEAD", last
                if error.code in (401, 402, 403, 407, 429, 451):
                    return "BLOCKED", last
                if error.code == 416:  # the page exists but is shorter than the range
                    return "LIVE", last
            except NETWORK_ERRORS as error:
                if connector.expired:
                    return "UNKNOWN", "time limit reached"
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
