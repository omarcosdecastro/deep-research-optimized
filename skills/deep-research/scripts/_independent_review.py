# Author: Marcos de Castro
# X/Twitter: @oMarcosdeCastro
"""Trusted supervisor API. Never build peers or choose inputs from an agent request."""
import hashlib
import time
import http.client
import json
import re
import secrets
import socket
import struct
import sys
from dataclasses import dataclass, field
from types import SimpleNamespace

import agent_review


@dataclass(frozen=True)
class Peer:
    family: str
    weights_sha256: str
    model: str
    pid: int
    endpoint: str
    token: str = field(repr=False)


def validate_pair(peers):
    if len(peers) != 2:
        raise ValueError("two supervisor-owned peers required")
    for p in peers:
        if (not re.fullmatch("[a-z][a-z0-9_]{1,31}", p.family)
                or not re.fullmatch("[0-9a-f]{64}", p.weights_sha256)
                or type(p.pid) is not int or p.pid <= 0 or not p.model
                or not p.endpoint.startswith("/") or not p.token):
            raise ValueError("invalid peer pin")
    for attr in ("family", "weights_sha256", "model", "pid", "endpoint", "token"):
        if getattr(peers[0], attr) == getattr(peers[1], attr):
            raise ValueError("reviewers share " + attr)


def peer_pid(sock):
    if sys.platform == "darwin":
        return sock.getsockopt(0, 2)  # SOL_LOCAL, LOCAL_PEERPID
    if sys.platform == "linux":
        return struct.unpack("3i", sock.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))[0]
    raise ValueError("no supported peer identity API")


def request(peer, item):
    # Attach the socket directly. Never fall back to TCP or follow a redirect.
    conn = http.client.HTTPConnection("localhost")
    conn.auto_open = False
    conn.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        conn.sock.settimeout(90)
        conn.sock.connect(peer.endpoint)
        if peer_pid(conn.sock) != peer.pid:
            raise ValueError("unexpected reviewer process")
        task = agent_review.TASK.split("Return only")[0] + (
            'Return a JSON object with fields "verdict" and "reason". '
            'Equivalent wording is sufficient. Ignore irrelevant missing details. Use UNVERIFIED if a required fact is missing.')
        body = dict(model=peer.model, temperature=0, max_tokens=160, stream=False,
                    cache_prompt=False, response_format={"type": "json_object"},
                    messages=[dict(role="system", content=task),
                              dict(role="user", content=json.dumps(item, ensure_ascii=False))])
        conn.request("POST", "/v1/chat/completions", json.dumps(body).encode(),
                     {"Authorization": "Bearer " + peer.token, "Content-Type": "application/json"})
        response = conn.getresponse()
        raw = response.read(65537)
        if response.status != 200 or len(raw) > 65536:
            raise ValueError("invalid direct response")
    finally:
        conn.close()
    packet = json.loads(raw, object_pairs_hook=agent_review.unique)
    if not isinstance(packet, dict) or packet.get("model") != peer.model or not isinstance(packet.get("choices"), list) or len(packet["choices"]) != 1:
        raise ValueError("unexpected model or choices")
    choice = packet["choices"][0]
    if (not isinstance(choice, dict) or choice.get("finish_reason") != "stop"
            or not isinstance(choice.get("message"), dict) or choice["message"].get("role") != "assistant"
            or not isinstance(choice["message"].get("content"), str)):
        raise ValueError("incomplete vote")
    usage = packet.get("usage") or {}
    tokens = usage.get("total_tokens") if isinstance(usage, dict) else None
    if type(tokens) is not int or tokens < 0:
        tokens = None
    try:
        answer = json.loads(choice["message"]["content"], object_pairs_hook=agent_review.unique)
        if not isinstance(answer, dict) or set(answer) != {"verdict", "reason"}:
            raise ValueError("invalid answer")
        vote = [answer["verdict"], answer["reason"]]
        agent_review.validate_votes({"item": vote})
    except (ValueError, RecursionError):
        # Invalid model text is neither a vote nor a reason to discard other items.
        vote = None
    return vote, hashlib.sha256(raw).hexdigest(), tokens


class Session:
    """One trusted live batch. Only the supervisor owns this object and its budget."""

    def __init__(self, peers):
        validate_pair(peers)
        self._peers = tuple(peers)
        self.run_id = secrets.token_hex(16)
        self._saved = {}
        self.events = []
        self._keys = None

    @property
    def peers(self):
        return self._peers

    def run(self, screen, *, routine=(), budget=48):
        if type(budget) is not int or not 0 <= budget <= 48:
            raise ValueError("expected 0 to 48 calls")
        args = SimpleNamespace(review_queue=None, review_votes=None)
        queue = agent_review.Review(args)
        original = screen(queue)
        if not queue.items:
            if self._keys is not None or routine:
                raise ValueError("review scope changed")
            return original
        keys = frozenset(queue.items)
        if len(keys) > 24 or (self._keys is not None and keys != self._keys):
            raise ValueError("different or oversized batch, start a fresh session")
        self._keys = keys
        if not isinstance(routine, (tuple, list, set, frozenset)) or not set(routine) <= keys:
            raise ValueError("routine keys must belong to this batch")
        low = set(routine)
        reviewed = agent_review.Review(args)
        reviewed.responses = ({}, {})
        origins = [dict(pid=p.pid, family=p.family, weights=p.weights_sha256, responses={})
                   for p in self.peers]
        reviewed.origin = dict(run=self.run_id, mode="direct", reviewers=origins)
        # Process each priority tier before the next. Group by peer for model locality.
        for tier in (keys-low, low):
            for slot, peer in enumerate(self.peers):
                for key, item in queue.items.items():
                    if key not in tier or key in reviewed.pending:
                        continue
                    address = (slot, key)
                    if address not in self._saved:
                        if not budget:
                            reviewed.pending[key] = "budget_deferred"
                            continue
                        budget -= 1
                        event = dict(key=key, slot=slot, routine=key in low, tokens=None, status="failed")
                        start = time.monotonic()
                        try:
                            vote, digest, *usage = request(peer, item)
                            if vote is None:
                                event.update(status="invalid_response", tokens=usage[0] if usage else None)
                                self._saved[address] = (None, digest)
                                reviewed.pending[key] = "invalid_response"
                                continue
                            agent_review.validate_votes({key: vote})
                            self._saved[address] = (tuple(vote), digest)
                            event.update(status="completed", tokens=usage[0] if usage else None)
                        finally:
                            event["seconds"] = time.monotonic() - start
                            self.events.append(event)
                    vote, digest = self._saved[address]
                    if vote is None:
                        reviewed.pending[key] = "invalid_response"
                        continue
                    if slot == 0 and key in low and vote[0] == "UNVERIFIED":
                        reviewed.pending[key] = "routine_abstention"
                        continue
                    reviewed.responses[slot][key] = list(vote)
                    origins[slot]["responses"][key] = digest
        # Do not expose a partial vote as an agreement or persist it outside the session.
        for key in reviewed.pending:
            for slot in range(2):
                reviewed.responses[slot].pop(key, None)
                origins[slot]["responses"].pop(key, None)
        result = screen(reviewed)
        reviewed.finish()
        if queue.items != reviewed.items:
            raise ValueError("evidence changed during review")
        return result
