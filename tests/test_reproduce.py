from __future__ import annotations

import json
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from reproduce import check


def card(url: str) -> dict:
    return {
        "name": "Hermes SDK reproduction fixture",
        "description": "A canned Hermes A2A endpoint",
        "version": "1.0.0",
        "supportedInterfaces": [{
            "url": url,
            "protocolBinding": "JSONRPC",
            "protocolVersion": "1.0",
        }],
        "capabilities": {"streaming": True},
        "defaultInputModes": ["text/plain"],
        "defaultOutputModes": ["text/plain"],
        "skills": [],
    }


def task(*, invalid_timestamps: bool) -> dict:
    value = {
        "id": "task-1",
        "contextId": "context-1",
        "status": {"state": "TASK_STATE_COMPLETED"},
    }
    if invalid_timestamps:
        value.update({
            "createdAt": "2026-07-07T00:00:00.000Z",
            "lastModified": "2026-07-07T00:00:00.000Z",
        })
    return value


@contextmanager
def endpoint(*, patched: bool):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def do_GET(self):  # noqa: N802
            body = json.dumps(card(base_url)).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):  # noqa: N802
            length = int(self.headers.get("Content-Length", "0"))
            rpc = json.loads(self.rfile.read(length))
            result = {"task": task(invalid_timestamps=not patched)}
            envelope = {"jsonrpc": "2.0", "id": rpc["id"], "result": result}
            if rpc["method"] == "SendMessage":
                body = json.dumps(envelope).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            stream_value = {"task": task(invalid_timestamps=not patched)}
            frame = (
                {"jsonrpc": "2.0", "id": rpc["id"], "result": stream_value}
                if patched else stream_value
            )
            body = f"data: {json.dumps(frame)}\n\n".encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    base_url = f"http://127.0.0.1:{server.server_port}/"
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield base_url
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


@pytest.mark.asyncio
@pytest.mark.parametrize("operation", ["send", "stream"])
async def test_unmodified_plugin_is_rejected_by_sdk(operation):
    with endpoint(patched=False) as url:
        result = await check("unmodified", url, operation, "hello", None, 5)
    assert not result.passed
    if operation == "send":
        assert "createdAt" in result.detail
    else:
        assert "Either result or error should be used" in result.detail


@pytest.mark.asyncio
@pytest.mark.parametrize("operation", ["send", "stream"])
async def test_modified_plugin_is_accepted_by_sdk(operation):
    with endpoint(patched=True) as url:
        result = await check("modified", url, operation, "hello", None, 5)
    assert result.passed, result.detail
