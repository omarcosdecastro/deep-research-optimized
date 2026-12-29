# Author: Marcos de Castro
# X/Twitter: @oMarcosdeCastro
# SPDX-License-Identifier: Apache-2.0
"""Match article views offline without rewriting retrieval URLs."""
import re
from typing import NamedTuple
from urllib.parse import urlsplit


class Paper(NamedTuple):
    work: str
    revision: str | None
    page: str | None


_VIEW = re.compile(
    r"/(abs|pdf|html)/([0-9]{2}(?:0[1-9]|1[0-2])\.[0-9]{4,5}"
    r"|[a-z-]+(?:\.[A-Z]{2})?/[0-9]{2}(?:0[1-9]|1[0-2])[0-9]{3})"
    r"(v[1-9][0-9]{0,4})?(\.pdf)?/?"
)
_PAGE = re.compile(r"page=([1-9][0-9]{0,5})")
_ARCHIVES = {"arxiv.org", "www.arxiv.org", "export.arxiv.org"}
_VIEWERS = {"alphaxiv.org", "www.alphaxiv.org"}
_RESOLVERS = {"doi.org", "dx.doi.org", "www.doi.org"}


def article_key(url: str) -> Paper | str | None:
    """Return a paper, the exact URL for ambiguous views, or None for ordinary links."""
    parts = urlsplit(url)
    host = parts.hostname
    path = parts.path
    if host in _RESOLVERS and path.lower().startswith("/10.48550/arxiv."):
        path = "/abs/" + path[len("/10.48550/arxiv."):]
    elif host not in _ARCHIVES | _VIEWERS or not path.startswith(("/abs/", "/pdf/", "/html/")):
        return None
    # Preserve ambiguous locators verbatim instead of dropping fragments or revisions.
    port = ":443" if parts.scheme == "https" else ":80"
    if (len(url) > 512 or not url.isascii() or not url.isprintable() or " " in url
            or parts.scheme not in ("http", "https") or parts.netloc.lower() not in (host, host + port)):
        return url
    match = _VIEW.fullmatch(path)
    if not match:
        return url
    view, identifier, revision, suffix = match.groups()
    if suffix and (view != "pdf" or host not in _ARCHIVES):
        return url
    page = None
    if parts.query or parts.fragment:
        locator = _PAGE.fullmatch(parts.query or parts.fragment)
        if view != "pdf" or not locator or (parts.query and parts.fragment):
            return url
        page = locator[1]
    return Paper("arxiv:" + identifier, revision, page)


def compatible(left: Paper | str, right: Paper | str) -> bool:
    """Inline links can add detail but explicit locators must agree."""
    if isinstance(left, Paper) and isinstance(right, Paper):
        return all(a == b or a is None or b is None for a, b in zip(left, right))
    return left == right
