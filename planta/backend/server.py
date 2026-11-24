"""Local HTTP server: JSON API, Server-Sent Events stream and the web dashboard.

Endpoints
  GET  /                 dashboard (planta/web)
  GET  /api/state        full snapshot, including the 15 s history
  GET  /api/stream       text/event-stream with snapshots at ~30 Hz
  GET  /api/health       liveness
  POST /api/control      {"action": "start"|"pause"|"reset"|"inject_slip",
                          "throttle_pct", "brake_pct", "steering_deg",
                          "profile", "scenario"}
"""

from __future__ import annotations

import argparse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
import time
from typing import Any

from .engine import SimulationEngine

WEB_ROOT = Path(__file__).resolve().parent.parent / "web"
STREAM_PERIOD_S = 1.0 / 30.0


class ApiHandler(BaseHTTPRequestHandler):
    engine: SimulationEngine
    protocol_version = "HTTP/1.1"

    def _cors_headers(self) -> None:
        origin = self.headers.get("Origin", "")
        allowed = origin if origin.startswith(("http://localhost:", "http://127.0.0.1:")) \
            else "http://127.0.0.1"
        self.send_header("Access-Control-Allow-Origin", allowed)
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Cache-Control", "no-store")

    def _json(self, body: Any, status: HTTPStatus = HTTPStatus.OK) -> None:
        encoded = json.dumps(body, separators=(",", ":"), allow_nan=False).encode()
        self.send_response(status)
        self._cors_headers()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def _static(self, path: str) -> None:
        relative = "index.html" if path in ("", "/") else path.lstrip("/")
        target = (WEB_ROOT / relative).resolve()
        if WEB_ROOT not in target.parents or not target.is_file():
            self._json({"error": "not found"}, HTTPStatus.NOT_FOUND)
            return
        body = target.read_bytes()
        content_type = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        if content_type.startswith("text/") or content_type.endswith("javascript"):
            content_type += "; charset=utf-8"
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _stream(self) -> None:
        self.send_response(HTTPStatus.OK)
        self._cors_headers()
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Connection", "keep-alive")
        self.end_headers()
        try:
            while True:
                snapshot = self.engine.snapshot(include_history=False)
                payload = json.dumps(snapshot, separators=(",", ":"), allow_nan=False)
                self.wfile.write(f"data: {payload}\n\n".encode())
                self.wfile.flush()
                time.sleep(STREAM_PERIOD_S)
        except (BrokenPipeError, ConnectionResetError, OSError):
            return

    def do_OPTIONS(self) -> None:  # noqa: N802
        self.send_response(HTTPStatus.NO_CONTENT)
        self._cors_headers()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        if path == "/api/state":
            self._json(self.engine.snapshot())
        elif path == "/api/stream":
            self._stream()
        elif path == "/api/health":
            snapshot = self.engine.snapshot(include_history=False)
            self._json({"status": "ok", "running": snapshot["running"],
                        "connected": snapshot["connected"]})
        else:
            self._static(path)

    def do_POST(self) -> None:  # noqa: N802
        if self.path != "/api/control":
            self._json({"error": "not found"}, HTTPStatus.NOT_FOUND)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length > 16_384:
                raise ValueError("request body too large")
            payload = json.loads(self.rfile.read(length) or b"{}")
            if not isinstance(payload, dict):
                raise ValueError("JSON object required")
            self._json(self.engine.command(payload))
        except (ValueError, json.JSONDecodeError) as exc:
            self._json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)

    def log_message(self, fmt: str, *args: object) -> None:
        return


def serve(host: str, port: int, can_interface: str | None,
          serial_port: str | None, csv_path: str | None = None,
          on_ready: Any = None, actuator: str = "can",
          ecu_log: str | None = None) -> None:
    engine = SimulationEngine(can_interface, serial_port, csv_path,
                              actuator=actuator, ecu_log_path=ecu_log)
    engine.start()
    ApiHandler.engine = engine
    server = ThreadingHTTPServer((host, port), ApiHandler)
    server.daemon_threads = True

    mode = {"can": f"SocketCAN {can_interface}",
            "hil": "ECU pela VCP"}.get(engine.link or "", "ECU virtual")
    print(f"Vortex TCS Lab: http://{host}:{port}  ({mode}, planta a 100 Hz)", flush=True)
    for error in (engine.can.error, engine.hil.error):
        if error:
            print(f"  aviso: {error}", flush=True)
    if engine.ecu_log_path:
        print(f"  log da ECU (0x82-0x86): {engine.ecu_log_path}", flush=True)
    if on_ready is not None:
        on_ready(f"http://{host}:{port}")
    try:
        server.serve_forever(poll_interval=0.2)
    except KeyboardInterrupt:
        pass
    finally:
        engine.stop()
        server.server_close()


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--can-interface", help="SocketCAN interface, e.g. can0 (C3CAN)")
    parser.add_argument("--serial-port", help="ST-LINK VCP, e.g. /dev/serial/by-id/usb-STMicro...")
    parser.add_argument("--csv", help="write a 100 Hz CSV log, e.g. ../ensaios/run1.csv")
    parser.add_argument("--actuator", choices=("can", "hil"), default="can",
                        help="ECU command source: TSC1 over CAN (default) or the "
                             "0x81 HIL frame (fallback, firmware built with WHEEL_SRC=hil)")
    parser.add_argument("--ecu-log", help="JSON Lines log of ECU messages 0x82-0x86 "
                                          "(default: <csv>_ecu.jsonl when --csv is set)")


def main() -> None:
    parser = argparse.ArgumentParser(description="Vortex TCS Lab backend")
    add_arguments(parser)
    args = parser.parse_args()
    serve(args.host, args.port, args.can_interface, args.serial_port, args.csv,
          actuator=args.actuator, ecu_log=args.ecu_log)


if __name__ == "__main__":
    main()
