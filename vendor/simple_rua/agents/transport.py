"""Per-run generation relay. Measure provider requests, never MCP processing."""
from contextlib import contextmanager
from http.client import HTTPConnection, HTTPSConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import secrets
from threading import Thread
import time
from urllib.parse import urlsplit

from .base import ModelRequest


def requests(trace, agent):
    with (trace / f"{agent}-provider.jsonl").open() as stream:
        for line in stream:
            yield ModelRequest(**json.loads(line))


@contextmanager
def relay(agent, base, prepare, auth_header):
    target = urlsplit(base)
    local = target.scheme == "http" and target.hostname in ("127.0.0.1", "localhost", "::1")
    if not (local or target.scheme == "https") or not target.hostname or target.username or target.query or target.fragment:
        raise ValueError("Use HTTPS or a loopback provider endpoint")
    token = secrets.token_hex(24)
    secret = "Bearer " + token if auth_header == "Authorization" else token
    evidence = getattr(agent, "evaluation", None)
    errors = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            if self.headers.get(auth_header) != secret:
                self.send_error(403)
                return
            try:
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                headers = prepare(self.path, body)
                payload = json.dumps(body).encode()
                remote = (HTTPConnection if local else HTTPSConnection)(target.hostname, target.port, timeout=90)
                try:
                    if evidence:
                        evidence.begin_request()
                    start = time.monotonic_ns()
                    remote.request("POST", target.path.rstrip("/") + self.path, payload,
                                   {"Content-Type": "application/json", **headers})
                    with remote.getresponse() as response:
                        self.send_response(response.status)
                        self.send_header("Content-Type", response.headers["Content-Type"])
                        self.end_headers()
                        while data := response.read1(65536):
                            self.wfile.write(data)
                        end = time.monotonic_ns()
                    row = dict(id=f"request-{start}", start_ns=start, end_ns=end,
                               status="completed" if response.status == 200 else "failed",
                               model=agent.model, timing_source="provider.http")
                    print(json.dumps(row), file=stream, flush=True)
                    if evidence:
                        evidence.end_request(ModelRequest(**row))
                finally:
                    remote.close()
            except Exception as exc:
                errors.append(exc)
                self.send_error(502)

    with (ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server,
          (agent.out / f"trace/{agent.name}-provider.jsonl").open("x") as stream):
        thread = Thread(target=server.serve_forever, args=(.05,), daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}", token
        finally:
            server.shutdown()
            thread.join()
            if errors:
                raise RuntimeError("Generation relay failed") from errors[0]
