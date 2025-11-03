# uni_test.py
import argparse
import json
import os
import sys
import time
from urllib.parse import urljoin

import requests
from websocket import create_connection  # pip install websocket-client


def to_ws_url(http_url: str) -> str:
    if http_url.startswith("https://"):
        return "wss://" + http_url[len("https://"):]
    if http_url.startswith("http://"):
        return "ws://" + http_url[len("http://"):]
    # default to ws if no scheme
    return "ws://" + http_url


def test_health(base_url: str) -> None:
    url = urljoin(base_url, "/health")
    r = requests.get(url, timeout=10)
    assert r.status_code == 200, f"/health status {r.status_code}"
    print("✓ GET /health")



def parse_sse_lines(iter_lines):
    """Yield JSON objects from SSE 'data:' lines. (Spec: text/event-stream)"""
    # MDN spec: each event is lines like 'data: ...' ending with a blank line. 
    buffer = []
    for raw in iter_lines:
        if raw is None:
            continue
        line = raw.strip()
        if not line:
            # blank line: end of event
            if buffer:
                data_lines = [l[5:].lstrip() for l in buffer if l.startswith("data:")]
                if data_lines:
                    joined = "\n".join(data_lines)
                    try:
                        yield json.loads(joined)
                    except json.JSONDecodeError:
                        # Not JSON (could be [DONE] or plain text); skip
                        pass
            buffer = []
            continue
        # ignore comments like ': ping'
        if line.startswith(":"):
            continue
        buffer.append(line)


def test_chat_sse(base_url: str, message: str) -> None:
    url = urljoin(base_url, "/api/vanna/v2/chat_sse")
    headers = {
        "Accept": "text/event-stream",
        "Content-Type": "application/json",
    }
    payload = {"message": message, "conversation_id": None}

    with requests.post(url, headers=headers, data=json.dumps(payload), stream=True, timeout=120) as r:
        assert r.status_code == 200, f"chat_sse status {r.status_code}"
        got_json = False
        start = time.time()
        for evt in parse_sse_lines(r.iter_lines(decode_unicode=True)):
            # We expect server to stream JSON 'components' or step updates.
            if isinstance(evt, dict):
                got_json = True
                break
            if time.time() - start > 30:
                break
        assert got_json, "chat_sse: no JSON event received within timeout"

    print("✓ POST /api/vanna/v2/chat_sse (SSE stream)")


def test_chat_websocket(base_url: str, message: str) -> None:
    ws_base = to_ws_url(base_url.rstrip("/"))
    ws_url = ws_base + "/api/vanna/v2/chat_websocket"
    ws = create_connection(ws_url, timeout=30)  # 
    try:
        ws.send(json.dumps({"message": message, "conversation_id": None}))
        ws.settimeout(30)
        ok = False
        # read a couple of frames until we see a JSON object
        for _ in range(5):
            msg = ws.recv()
            try:
                obj = json.loads(msg)
                if isinstance(obj, dict):
                    ok = True
                    break
            except json.JSONDecodeError:
                continue
        assert ok, "chat_websocket: no JSON message received"
    finally:
        ws.close()
    print("✓ WS /api/vanna/v2/chat_websocket")


def main():
    parser = argparse.ArgumentParser(description="Smoke test Vanna FastAPI endpoints")
    parser.add_argument(
        "--base-url",
        default=os.environ.get("VANNA_BASE_URL", "http://localhost:8000"),
        help="Server base URL (default: http://localhost:8000 or $VANNA_BASE_URL)",
    )
    parser.add_argument(
        "--message",
        default="",
        help="Test question to send to chat endpoints",
    )
    args = parser.parse_args()

    failures = []
    for name, fn in [
        ("health", test_health),
        ("chat_sse", test_chat_sse),
        ("chat_websocket", test_chat_websocket),
    ]:
        try:
            fn(args.base_url, args.message) if name != "health" else fn(args.base_url)
        except Exception as e:
            failures.append(f"{name}: {e}")
            print(f"✗ {name} FAILED: {e}")

    if failures:
        print("\nFAILED TESTS:")
        for f in failures:
            print(" -", f)
        sys.exit(1)

    print("\nAll endpoint tests passed ✅")
    sys.exit(0)


if __name__ == "__main__":
    main()
