#!/usr/bin/env python3
"""Run one bench test (ensaio) headless and store the evidence.

    python3 run_ensaio.py --name launch --scenario launch --duration 60 \\
        --can-interface can0 --serial-port auto

    # fallback without CAN (firmware built with `make firmware WHEEL_SRC=hil`)
    python3 run_ensaio.py --name hil_split --scenario split_mu --actuator hil \\
        --serial-port auto --duration 120 --slip-every 6

Creates ensaios/<YYYY-MM-DD>_<name>/ with
    plant.csv      100 Hz plant log (speeds, slip, torque limit, TSC1 age...)
    ecu.jsonl      every ECU supervision message 0x82-0x86 and 0x89, plus the
                   PC-side HIL parse errors with their time (JSON Lines)
    summary.json   plant-side figures: command arrivals/late/timeouts,
                   HIL round trip per frame, CAN/HIL counters, last ECU data
    meta.json      git commit, arguments and start time

`python3 ../analise/medicoes.py ensaios/<dir>` turns this into tables.
"""

from __future__ import annotations

import argparse
from datetime import datetime
import glob
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time

from backend.dynamics import PROFILES, SCENARIOS
from backend.engine import SimulationEngine

ROOT = Path(__file__).resolve().parents[1]


def git_info() -> dict[str, object]:
    def run(*args: str) -> str:
        try:
            return subprocess.run(["git", *args], cwd=ROOT, capture_output=True,
                                  text=True, check=True).stdout.strip()
        except (OSError, subprocess.CalledProcessError):
            return ""
    return {"commit": run("rev-parse", "HEAD"),
            "describe": run("describe", "--tags", "--always", "--dirty"),
            "dirty": bool(run("status", "--porcelain", "--untracked-files=no"))}


def resolve_serial(port: str | None) -> str | None:
    if port != "auto":
        return port
    matches = sorted(glob.glob("/dev/serial/by-id/*STMicroelectronics*"))
    if not matches:
        sys.exit("--serial-port auto: nenhuma NUCLEO em /dev/serial/by-id")
    return matches[0]


def reset_ecu() -> None:
    cli = shutil.which("STM32_Programmer_CLI") or next(iter(sorted(glob.glob(
        "/opt/st/stm32cubeclt*/STM32CubeProgrammer/bin/STM32_Programmer_CLI"))), None)
    if cli is None:
        sys.exit("--reset-ecu: STM32_Programmer_CLI não encontrado; aperte RESET na NUCLEO")
    try:
        subprocess.run([cli, "-c", "port=SWD", "-rst"], check=True, capture_output=True,
                       timeout=20)
    except (OSError, subprocess.SubprocessError) as exc:
        sys.exit(f"--reset-ecu falhou ({exc}); aperte o botão RESET da NUCLEO e rode sem a opção")
    time.sleep(1.5)            # boot + tBootstrap


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--name", required=True, help="short test name, e.g. split_mu")
    parser.add_argument("--scenario", default="wet_exit", choices=sorted(SCENARIOS))
    parser.add_argument("--profile", default="formula", choices=sorted(PROFILES))
    parser.add_argument("--duration", type=float, default=60.0, help="seconds")
    parser.add_argument("--throttle", type=float,
                        help="fixed throttle %% (disables the autopilot)")
    parser.add_argument("--slip-every", type=float, default=0.0,
                        help="inject the low-mu event every N s (0 = never)")
    parser.add_argument("--can-interface")
    parser.add_argument("--serial-port", help="VCP path or 'auto'")
    parser.add_argument("--actuator", choices=("can", "hil"), default="can")
    parser.add_argument("--reset-ecu", action="store_true",
                        help="reset the NUCLEO through the ST-LINK first, so the "
                             "ECU maxima (C, R, J, B) start from zero")
    parser.add_argument("--cangen", metavar="ARGS",
                        help="run `cangen <can-interface> ARGS` during the test, e.g. "
                             "\"-g 2 -e -I 18FEBFFE -L 8 -D FFFFFFFFFFFFFFFF\" (EBC2 from "
                             "SA 0xFE with 'not available' data: passes the FDCAN "
                             "filter, reaches tCanRx and is ignored)")
    parser.add_argument("--cangen-from", type=float, default=0.0,
                        help="start cangen N s into the test")
    parser.add_argument("--mute-can-every", type=float, default=0.0,
                        help="E3: stop HRW/EEC1/EBC2 every N s (0 = never)")
    parser.add_argument("--mute-can-for", type=float, default=0.5,
                        help="E3: how long each CAN silence lasts [s]")
    parser.add_argument("--garbage-every", type=float, default=0.0,
                        help="E6: write noise + bad-CRC + bad-length frames on the "
                             "VCP every N s (0 = never)")
    parser.add_argument("--garbage-bytes", type=int, default=64)
    parser.add_argument("--note", default="", help="free text stored in meta.json")
    parser.add_argument("--out", default=str(ROOT / "ensaios"))
    args = parser.parse_args()

    serial_port = resolve_serial(args.serial_port)
    if args.reset_ecu:
        reset_ecu()
    out = Path(args.out) / f"{datetime.now():%Y-%m-%d}_{args.name}"
    out.mkdir(parents=True, exist_ok=True)

    engine = SimulationEngine(args.can_interface, serial_port, str(out / "plant.csv"),
                              actuator=args.actuator,
                              ecu_log_path=str(out / "ecu.jsonl"))
    for error in (engine.can.error, engine.hil.error):
        if error:
            print(f"aviso: {error}", flush=True)
    if args.actuator == "hil" and engine.link != "hil":
        sys.exit("--actuator hil precisa da VCP (--serial-port)")
    engine.command({"profile": args.profile, "scenario": args.scenario})
    if args.throttle is not None:
        engine.command({"throttle_pct": args.throttle})

    meta = {"name": args.name, "started": datetime.now().isoformat(timespec="seconds"),
            "args": vars(args) | {"serial_port": serial_port},
            "link": engine.link or "virtual", "git": git_info()}
    (out / "meta.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False),
                                   encoding="utf-8")
    print(f"ensaio {out.relative_to(ROOT) if out.is_relative_to(ROOT) else out} · "
          f"ligação {meta['link']} · {args.duration:.0f} s", flush=True)

    engine.start()
    start = time.monotonic()
    never = float("inf")
    next_slip = args.slip_every if args.slip_every > 0 else never
    next_mute = args.mute_can_every if args.mute_can_every > 0 else never
    next_garbage = args.garbage_every if args.garbage_every > 0 else never
    cangen: subprocess.Popen | None = None
    cangen_at = args.cangen_from if args.cangen else never
    next_print = 5.0
    try:
        while (elapsed := time.monotonic() - start) < args.duration:
            if elapsed >= next_slip:
                engine.command({"action": "inject_slip"})
                next_slip += args.slip_every
            if elapsed >= next_mute:
                engine.command({"action": "mute_can", "duration_s": args.mute_can_for})
                next_mute += args.mute_can_every
            if elapsed >= next_garbage:
                engine.command({"action": "inject_garbage", "nbytes": args.garbage_bytes})
                next_garbage += args.garbage_every
            if elapsed >= cangen_at:
                cangen_at = never
                cangen = subprocess.Popen(["cangen", args.can_interface or "can0",
                                           *args.cangen.split()])
                print(f"  cangen {args.cangen} (pid {cangen.pid})", flush=True)
            if elapsed >= next_print:
                next_print += 5.0
                snap = engine.snapshot(include_history=False)
                slip = max(w["slip_pct"] for w in snap["wheels"])
                cpu = snap["ecu_runtime"].get("cpu_load_pct")
                print(f"  t={elapsed:5.1f}s v={snap['vehicle_speed_kph']:6.1f} km/h "
                      f"slip={slip:5.1f}% limite={snap['torque_limit_pct']:5.1f}% "
                      f"cmd atrasados={snap['tsc1']['late']} "
                      f"CPU={'—' if cpu is None else f'{cpu:.1f}%'}", flush=True)
            time.sleep(0.1)
    except KeyboardInterrupt:
        print("interrompido", flush=True)
    finally:
        if cangen is not None:
            cangen.terminate()
            cangen.wait(timeout=2)
        summary = engine.summary()
        engine.stop()
        (out / "summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False),
                                          encoding="utf-8")
    for fault in summary["faults"]:
        print(f"  {fault}", flush=True)
    cmd = summary["ecu_command"]
    print(f"comandos da ECU: {cmd['received']} recebidos, {cmd['late']} atrasados "
          f"(> 15 ms), {cmd['timeouts']} timeouts; maior intervalo "
          f"{cmd['max_interval_ms']:.1f} ms", flush=True)
    rt = summary["hil_round_trip"]
    if rt["count"]:
        print(f"ida e volta HIL por quadro: n={rt['count']} p50={rt['p50_ms']:.2f} ms "
              f"p99={rt['p99_ms']:.2f} ms máx={rt['max_ms']:.2f} ms", flush=True)
    print(f"evidências em {out}", flush=True)


if __name__ == "__main__":
    main()
