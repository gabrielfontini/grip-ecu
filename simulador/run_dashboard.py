#!/usr/bin/env python3
"""Launch both the Python plant and the local telemetry dashboard."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import webbrowser


def main() -> int:
    parser = argparse.ArgumentParser(description="Launch Vortex TCS Lab")
    parser.add_argument("--can-interface", help="SocketCAN interface, e.g. slcan0")
    parser.add_argument("--serial-port", help="ST-LINK VCP, e.g. /dev/ttyACM0")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    backend_command = [sys.executable, "-m", "backend.server"]
    if args.can_interface:
        backend_command += ["--can-interface", args.can_interface]
    if args.serial_port:
        backend_command += ["--serial-port", args.serial_port]

    env = os.environ.copy()
    backend = subprocess.Popen(backend_command, cwd=root, env=env)
    frontend = subprocess.Popen(["npm", "run", "dev"], cwd=root, env=env)
    children = (backend, frontend)

    def stop(_signum: int, _frame: object) -> None:
        for child in children:
            if child.poll() is None:
                child.terminate()

    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)
    try:
        time.sleep(2.5)
        if not args.no_browser:
            webbrowser.open("http://localhost:3000")
        print("\nVortex TCS Lab aberto em http://localhost:3000")
        print("Use Ctrl+C para encerrar.\n")
        while all(child.poll() is None for child in children):
            time.sleep(0.5)
    finally:
        stop(0, None)
        for child in children:
            try:
                child.wait(timeout=3)
            except subprocess.TimeoutExpired:
                child.kill()
    return next((child.returncode or 0 for child in children if child.returncode), 0)


if __name__ == "__main__":
    raise SystemExit(main())

