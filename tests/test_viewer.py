import http.client
import json
import threading

import pytest

from amr_sentinel.report import save_report
from amr_sentinel.viewer import MAX_BYTES, create_server


@pytest.fixture
def viewer():
    with create_server(0) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield server.server_address[1]
        finally:
            server.shutdown()
            thread.join(timeout=5)


def request(port, method, path, body=None, headers=None):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        connection.request(method, path, body=body, headers=headers or {})
        response = connection.getresponse()
        return response.status, dict(response.getheaders()), response.read()
    finally:
        connection.close()


@pytest.mark.parametrize("path,content_type", [
    ("/", "text/html"), ("/app.css", "text/css"), ("/app.js", "text/javascript"),
    ("/workspace.mjs", "text/javascript"),
])
def test_viewer_serves_only_local_assets(viewer, path, content_type):
    status, headers, body = request(viewer, "GET", path)
    assert status == 200
    assert headers["Content-Type"].startswith(content_type)
    assert "default-src 'self'" in headers["Content-Security-Policy"]
    assert body


def test_rejects_unlisted_routes_and_hosts(viewer):
    assert request(viewer, "GET", "/../report.py")[0] == 404
    assert request(viewer, "GET", "/", headers={"Host": "example.org"})[0] == 403


def test_validates_without_storing(viewer, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    source = tmp_path / "input.txt"
    source.write_text("synthetic input", encoding="utf-8")
    path = save_report({"organism": "example"}, [], {}, source)
    headers = {"Content-Type": "application/json"}
    status, _, body = request(viewer, "POST", "/api/validate", path.read_bytes(), headers)
    assert status == 200
    assert json.loads(body) == {"valid": True, "issues": []}
    status, _, body = request(viewer, "POST", "/api/validate", b"{}", headers)
    assert status == 200
    assert json.loads(body)["valid"] is False


@pytest.mark.parametrize("body,headers,expected", [
    (b"{", {"Content-Type": "application/json"}, 400),
    (b"NaN", {"Content-Type": "application/json"}, 400),
    (b'{"a": 1, "a": 2}', {"Content-Type": "application/json"}, 400),
    (b'{"a": 1e999}', {"Content-Type": "application/json"}, 400),
    (b"{}", {"Content-Type": "text/plain"}, 415),
    (b"{}", {"Content-Type": "application/json", "Origin": "https://example.org"}, 403),
    (b"", {"Content-Type": "application/json", "Content-Length": str(MAX_BYTES + 1)}, 413),
])
def test_rejects_invalid_requests(viewer, body, headers, expected):
    assert request(viewer, "POST", "/api/validate", body, headers)[0] == expected
