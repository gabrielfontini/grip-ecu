#!/usr/bin/env python3
"""Start the vehicle plant and open the dashboard. Python 3.10+ only.

    python3 run_dashboard.py                                   # virtual ECU
    python3 run_dashboard.py --can-interface can0              # C3CAN + NUCLEO
    python3 run_dashboard.py --can-interface can0 \\
        --serial-port /dev/serial/by-id/usb-STMicroelectronics_* \\
        --csv ../ensaios/wet_exit.csv
    python3 run_dashboard.py --actuator hil \\
        --serial-port /dev/serial/by-id/usb-STMicroelectronics_*   # sem CAN
"""

from __future__ import annotations

import argparse
import threading
import webbrowser

from backend.server import add_arguments, serve


def main() -> None:
    parser = argparse.ArgumentParser(description="Vortex TCS Lab")
    add_arguments(parser)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    def open_browser(url: str) -> None:
        if not args.no_browser:
            threading.Timer(0.6, webbrowser.open, (url,)).start()
        print("Ctrl+C para encerrar.", flush=True)

    serve(args.host, args.port, args.can_interface, args.serial_port, args.csv,
          on_ready=open_browser, actuator=args.actuator, ecu_log=args.ecu_log)


if __name__ == "__main__":
    main()
