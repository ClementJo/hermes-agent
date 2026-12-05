from types import SimpleNamespace
from urllib.parse import urlencode

from starlette.requests import Request

from hermes_cli import web_server_file_tickets as tickets


def request(ticket, receipt="artifact-1", path="/api/plugins/store/download"):
    return Request({"type": "http", "method": "GET", "path": path, "headers": [],
                    "query_string": urlencode({"receipt_id": receipt, "ticket": ticket}).encode(),
                    "app": SimpleNamespace(state=SimpleNamespace())})


def test_receipt_requires_its_owner_route_and_reference():
    token = tickets.mint_receipt("/api/plugins/store/download", "artifact-1", owner="alice")
    assert tickets.redeem(request(token)) is False
    assert tickets.redeem_receipt(request(token), owner="bob") is None
    assert tickets.redeem_receipt(request(token, receipt="artifact-2"), owner="alice") is None
    assert tickets.redeem_receipt(request(token, path="/api/fs/download"), owner="alice") is None
    for _ in range(tickets.DOWNLOAD_MAX_REDEMPTIONS):
        assert tickets.redeem_receipt(request(token), owner="alice") == "artifact-1"
    assert tickets.redeem_receipt(request(token), owner="alice") is None


def test_receipt_expires_like_a_file_download(monkeypatch):
    now = tickets.time.monotonic()
    monkeypatch.setattr(tickets.time, "monotonic", lambda: now)
    token = tickets.mint_receipt("/api/plugins/store/download", "artifact-1", owner="alice")
    now += tickets.DOWNLOAD_TTL_SECONDS
    assert tickets.redeem_receipt(request(token), owner="alice") is None
