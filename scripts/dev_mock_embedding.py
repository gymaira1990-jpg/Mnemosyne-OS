#!/usr/bin/env python3
"""Deterministic local embedding stub for offline smoke tests and CI.

NOT a semantic model: it hashes the input text into a stable 1024-d unit vector.
Use it only for install smoke tests; never for production retrieval quality.

Endpoint: POST /v1/embeddings  (OpenAI-compatible: {"model","input"})
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DIM = int(os.getenv("EMBED_DIM", "1024"))


def embed(text: str) -> list[float]:
    vals: list[float] = []
    block = 0
    while len(vals) < DIM:
        h = hashlib.sha256(f"{text}:{block}".encode("utf-8")).digest()
        vals.extend((b - 127.5) / 127.5 for b in h)
        block += 1
    vals = vals[:DIM]
    norm = sum(x * x for x in vals) ** 0.5 or 1.0
    return [round(x / norm, 6) for x in vals]


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):  # noqa: N802 (stdlib naming)
        path = self.path.rstrip("/")
        if path not in ("/v1/embeddings", "/embeddings"):
            self.send_response(404)
            self.end_headers()
            return
        try:
            n = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            self.send_response(400)
            self.end_headers()
            return
        inp = body.get("input")
        if isinstance(inp, str):
            texts = [inp]
        elif isinstance(inp, list):
            texts = [it if isinstance(it, str) else (it.get("text", "") if isinstance(it, dict) else str(it)) for it in inp]
        else:
            texts = [str(inp)]
        data = [
            {"object": "embedding", "index": i, "embedding": embed(t)}
            for i, t in enumerate(texts)
        ]
        out = json.dumps({"object": "list", "data": data, "model": body.get("model", "mock-embed")}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, format, *args):  # noqa: A002 (quiet)
        return


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=19999)
    args = ap.parse_args()
    srv = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"mock embedding on http://{args.host}:{args.port}/v1/embeddings (dim={DIM})", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
