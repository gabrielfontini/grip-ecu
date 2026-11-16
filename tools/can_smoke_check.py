#!/usr/bin/env python3
"""Automatic check for firmware/can_smoke_test through SocketCAN.

1. waits for the NUCLEO heartbeat (std 0x123 and ext 0x18FF5021, every 5 s);
2. sends one standard and one extended frame and expects the echo at ID + 1.

Only the Python standard library is used. Run after tools/c3can_up.sh:

    python3 tools/can_smoke_check.py            # interface can0
    python3 tools/can_smoke_check.py -i vcan0   # any SocketCAN interface
"""

from __future__ import annotations

import argparse
import os
import socket
import struct
import sys
import time

FRAME = struct.Struct("=IB3x8s")
EFF_FLAG = 0x80000000
HEARTBEAT_STD = 0x123
HEARTBEAT_EXT = 0x18FF5021
ECHO_TESTS = ((0x321, False), (0x18FF0A55, True))


def describe(identifier: int, extended: bool, data: bytes) -> str:
    ident = f"{identifier:08X}" if extended else f"{identifier:03X}     "
    return f"{ident} [{len(data)}] {data.hex(' ').upper()}"


def receive(sock: socket.socket) -> tuple[int, bool, bytes] | None:
    try:
        raw = sock.recv(FRAME.size)
    except socket.timeout:
        return None
    can_id, length, data = FRAME.unpack(raw)
    extended = bool(can_id & EFF_FLAG)
    identifier = can_id & (0x1FFFFFFF if extended else 0x7FF)
    return identifier, extended, data[:length]


def send(sock: socket.socket, identifier: int, extended: bool, data: bytes) -> None:
    can_id = identifier | (EFF_FLAG if extended else 0)
    sock.send(FRAME.pack(can_id, len(data), data.ljust(8, b"\x00")))


def wait_heartbeat(sock: socket.socket, timeout: float) -> tuple[bool, bool]:
    got_std = got_ext = False
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline and not (got_std and got_ext):
        frame = receive(sock)
        if frame is None:
            continue
        identifier, extended, data = frame
        if not extended and identifier == HEARTBEAT_STD and len(data) == 8:
            counter = int.from_bytes(data[0:4], "big")
            uptime = int.from_bytes(data[4:6], "big")
            print(f"  heartbeat std  {describe(identifier, extended, data)}"
                  f"  (#{counter}, uptime {uptime} s)")
            got_std = True
        elif extended and identifier == HEARTBEAT_EXT:
            print(f"  heartbeat ext  {describe(identifier, extended, data)}")
            got_ext = True
    return got_std, got_ext


def echo_test(sock: socket.socket, identifier: int, extended: bool) -> bool:
    payload = os.urandom(4) + b"\xC3\xCA\x4E\x00"
    expected = (identifier + 1) & (0x1FFFFFFF if extended else 0x7FF)
    send(sock, identifier, extended, payload)
    print(f"  enviado        {describe(identifier, extended, payload)}")
    deadline = time.monotonic() + 1.0
    while time.monotonic() < deadline:
        frame = receive(sock)
        if frame is None:
            continue
        rx_id, rx_ext, data = frame
        if rx_id == expected and rx_ext == extended and data == payload:
            print(f"  eco recebido   {describe(rx_id, rx_ext, data)}")
            return True
    print(f"  eco NÃO recebido (esperado ID {expected:X})")
    return False


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("-i", "--interface", default="can0")
    parser.add_argument("--timeout", type=float, default=7.0,
                        help="seconds to wait for the 5 s heartbeat")
    args = parser.parse_args()

    try:
        sock = socket.socket(socket.PF_CAN, socket.SOCK_RAW, socket.CAN_RAW)
        sock.bind((args.interface,))
    except OSError as exc:
        print(f"Não foi possível abrir {args.interface}: {exc}", file=sys.stderr)
        print("Suba a interface antes: ./tools/c3can_up.sh", file=sys.stderr)
        return 2
    sock.settimeout(0.2)

    print(f"[1/2] aguardando heartbeat da NUCLEO em {args.interface} "
          f"(até {args.timeout:.0f} s)...")
    got_std, got_ext = wait_heartbeat(sock, args.timeout)

    print("[2/2] teste de eco (PC -> NUCLEO -> PC)...")
    echoes = [echo_test(sock, identifier, extended)
              for identifier, extended in ECHO_TESTS]

    checks = {
        "NUCLEO -> PC, ID padrão 11 bits": got_std,
        "NUCLEO -> PC, ID estendido 29 bits": got_ext,
        "PC -> NUCLEO -> PC, ID padrão": echoes[0],
        "PC -> NUCLEO -> PC, ID estendido": echoes[1],
    }
    print()
    for name, ok in checks.items():
        print(f"  {'OK  ' if ok else 'FALHA'}  {name}")
    if all(checks.values()):
        print("\nCircuito CAN, C3CAN, SocketCAN e can-utils funcionando.")
        return 0
    if not any(checks.values()):
        print("\nNada passou: confira bitrate (500k/-s6), CANH/CANL, GND, "
              "terminação e se a NUCLEO está com o firmware can_smoke_test.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
