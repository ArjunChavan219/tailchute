#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "fastapi",
#     "uvicorn",
#     "python-multipart",
#     "pytest",
#     "httpx",
# ]
# ///
"""Smoke tests for tailchute.  Run with:  uv run test_tailchute.py"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import tailchute


@pytest.fixture(autouse=True)
def sandbox(tmp_path, monkeypatch):
    """Point every test at a throwaway drop directory and a clean history."""
    monkeypatch.setattr(tailchute, "DROP_DIR", tmp_path)
    tailchute.recent.clear()
    yield tmp_path


@pytest.fixture
def client():
    return TestClient(tailchute.app)


def test_safe_name_strips_path_traversal():
    assert tailchute.safe_name("../../etc/passwd") == "passwd"
    assert tailchute.safe_name("/absolute/evil.sh") == "evil.sh"
    assert tailchute.safe_name("") == "drop"
    assert tailchute.safe_name("../..") == "drop"


def test_safe_name_keeps_readable_names():
    assert tailchute.safe_name("Q3 Report (final).pdf") == "Q3_Report__final_.pdf"
    assert tailchute.safe_name("paste.png") == "paste.png"


def test_destination_never_overwrites(sandbox):
    a = tailchute.destination("shot.png")
    a.write_bytes(b"first")
    b = tailchute.destination("shot.png")
    assert a != b, "a second drop must not clobber the first"


def test_upload_writes_bytes_verbatim(client, sandbox):
    payload = bytes(range(256))  # binary, not text — the pptx case
    res = client.post("/drop", files={"file": ("deck.pptx", payload)})

    assert res.status_code == 200
    path = Path(res.json()["path"])
    assert path.exists()
    assert path.read_bytes() == payload, "binary must survive the round trip"


def test_upload_returns_an_absolute_path(client):
    res = client.post("/drop", files={"file": ("a.txt", b"hi")})
    assert Path(res.json()["path"]).is_absolute(), "the path is pasted into a prompt; it must be absolute"


def test_recent_lists_the_drop(client):
    client.post("/drop", files={"file": ("a.txt", b"hi")})
    assert len(client.get("/recent").json()) == 1


def test_recent_forgets_files_deleted_from_disk(client):
    path = Path(client.post("/drop", files={"file": ("a.txt", b"hi")}).json()["path"])
    assert len(client.get("/recent").json()) == 1

    path.unlink()
    assert client.get("/recent").json() == [], "a path that no longer exists must not be offered"


def test_index_renders_the_configured_directory(client, sandbox):
    body = client.get("/").text
    assert "tailchute" in body
    assert str(sandbox) in body, "the page should show where drops actually land"


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-v"]))
