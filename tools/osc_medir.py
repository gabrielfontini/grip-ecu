#!/usr/bin/env python3
"""Medição externa dos pinos de trace com o osciloscópio USB Hantek 6074BE.

    ~/Documents/Projects/hantek/.venv/bin/python tools/osc_medir.py \\
        ensaios/<data>_e8_carga --frames 300 --probe 10

Ligações (GND das pontas no GND da NUCLEO):
    CH1  PB10 TRACE_ISR   (D6)  alto durante o callback de RX da ISR FDCAN
    CH2  PB5  TRACE_CTRL  (D4)  alto do início ao fim de cada job da tTractionCtrl
    CH3  PA8  TRACE_E2E   (D7)  sobe na ISR com o HRW/EBC2, desce no fim do controle

Duas passadas, com buffer de 16 k amostras (com 32 k e 64 k o 6074BE
devolve a escala de tempo errada: o período de 5 ms do PB5 aparece como
16 384 amostras em qualquer taxa):
  1. --tb (padrão 1 ms/div, 1,25 MSa/s, ~13 ms), disparo na subida de PB5:
     largura de PB5 e PA8 e intervalo entre subidas de PB5 (período → jitter);
  2. --isr-tb (padrão 50 µs/div), disparo na subida de PB10: largura da ISR
     com resolução de ~0,1 µs.
Grava, na pasta do ensaio:
    osciloscopio.json   números (lidos por analise/medicoes.py e pelo relatório)
    osc_tracos.svg      o quadro com a maior largura de PB10
Usa a biblioteca do projeto hantek6074be (venv dele); não precisa de GUI.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

try:
    from hantek6074be.acquisition import Acquisition
    from hantek6074be.scope import HardwareScope
    from hantek6074be.settings import ScopeSettings, timediv_for, vdiv_index_for
except ImportError:
    sys.exit("rode com o Python do venv do hantek6074be "
             "(~/Documents/Projects/hantek/.venv/bin/python)")

NAMES = ("PB10 ISR FDCAN RX", "PB5 tTractionCtrl", "PA8 fim a fim (ISR→controle)")
THRESHOLD_V = 1.65          # meio de 3,3 V


def settings(tb_s: float, probe: int, buffer_len: int, trig_ch: int = 1) -> ScopeSettings:
    s = ScopeSettings()
    for i, ch in enumerate(s.channels):
        ch.enabled = i < 3
        ch.probe = probe
        ch.coupling = "DC"
        ch.vdiv_index = vdiv_index_for(1.0, probe)
        ch.offset_div = -2.0
    s.acquisition.buffer_len = buffer_len
    s.acquisition.timediv = timediv_for(tb_s, buffer_len, s.ch_mask)
    s.trigger.source = trig_ch       # 1 = CH2 (PB5), 0 = CH1 (PB10)
    s.trigger.slope = "rise"
    s.trigger.level = THRESHOLD_V
    s.trigger.sweep = "normal"
    s.trigger.position = 10.0
    s.validate()
    return s


def edges(v: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    high = v > THRESHOLD_V
    d = np.diff(high.astype(np.int8))
    return np.flatnonzero(d == 1) + 1, np.flatnonzero(d == -1) + 1


def pulse_widths(v: np.ndarray, fs: float) -> list[float]:
    rise, fall = edges(v)
    out = []
    for r in rise:
        later = fall[fall > r]
        if later.size:
            out.append((later[0] - r) / fs)
    return out


def stats(values: list[float], scale: float = 1e6) -> dict:
    if not values:
        return {"n": 0}
    a = np.asarray(values) * scale
    return {"n": int(a.size), "max_us": round(float(a.max()), 2),
            "mean_us": round(float(a.mean()), 2), "min_us": round(float(a.min()), 2),
            "p99_us": round(float(np.percentile(a, 99)), 2)}


def svg_frame(f, path: Path, title: str) -> None:
    t = f.time() * 1e3
    W, H, L, R, lane = 900, 330, 120, 20, 95
    x = lambda ms: L + (ms - t[0]) / (t[-1] - t[0]) * (W - L - R)  # noqa: E731
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" '
           'font-family="DejaVu Sans, Arial, sans-serif" font-size="11">',
           f'<rect width="{W}" height="{H}" fill="#fff"/>',
           f'<text x="{L}" y="14" fill="#1f2933">{title}</text>']
    colors = ("#d97706", "#2563eb", "#16a34a")
    step = max(1, f.n // 3000)
    for lane_i, ch in enumerate((0, 1, 2)):
        v = f.volts(ch)
        y0 = 30 + lane_i * lane
        y = lambda volts: y0 + 70 - min(max(volts, -0.2), 3.6) / 3.6 * 65  # noqa: E731
        pts = " ".join(f"{x(t[i]):.1f},{y(v[i]):.1f}" for i in range(0, f.n, step))
        out.append(f'<text x="6" y="{y0 + 40}" fill="{colors[lane_i]}">{NAMES[lane_i].split(" ", 1)[0]}</text>')
        out.append(f'<text x="6" y="{y0 + 54}" fill="#64748b" font-size="9">'
                   f'{NAMES[lane_i].split(" ", 1)[1]}</text>')
        out.append(f'<polyline points="{pts}" fill="none" stroke="{colors[lane_i]}" stroke-width="1.2"/>')
    for k in range(11):
        ms = t[0] + (t[-1] - t[0]) * k / 10
        out.append(f'<line x1="{x(ms):.1f}" x2="{x(ms):.1f}" y1="28" y2="{H - 20}" stroke="#e2e8f0"/>')
        label = f"{ms:.1f}" if (t[-1] - t[0]) > 5 else f"{ms:.2f}"
        out.append(f'<text x="{x(ms):.1f}" y="{H - 6}" text-anchor="middle" fill="#475569">{label} ms</text>')
    out.append("</svg>")
    path.write_text("\n".join(out), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run", type=Path, help="pasta do ensaio (ensaios/<data>_<nome>)")
    ap.add_argument("--frames", type=int, default=300)
    ap.add_argument("--tb", type=float, default=1e-3, help="tempo/div [s] (padrão 1 ms)")
    ap.add_argument("--buf", type=int, default=0x4000, help="amostras por canal (16 k)")
    ap.add_argument("--isr-tb", type=float, default=50e-6, help="tempo/div da passada da ISR [s]")
    ap.add_argument("--isr-frames", type=int, default=0,
                    help="quadros da passada da ISR (padrão = --frames)")
    ap.add_argument("--probe", type=int, default=10, choices=(1, 10, 100))
    ap.add_argument("--tag", default="", help="sufixo dos arquivos (ex.: _O2)")
    ap.add_argument("--mock", action="store_true",
                    help="simulador do hantek6074be (testa o script sem o aparelho)")
    args = ap.parse_args()
    args.run.mkdir(parents=True, exist_ok=True)

    s = settings(args.tb, args.probe, args.buf, trig_ch=1)
    s_isr = settings(args.isr_tb, args.probe, args.buf, trig_ch=0)
    widths: list[list[float]] = [[], [], []]
    periods: list[float] = []
    best, best_w, triggered = None, -1.0, 0
    t0 = time.monotonic()
    if args.mock:
        from hantek6074be.mock import MockScope, Signal
        # duty × período ≈ larguras típicas: ISR 6 µs/2,5 ms, controle 40 µs/5 ms, e2e 1 ms/20 ms
        def scope():
            return MockScope([Signal("square", freq=400, vpp=3.3, offset=1.65, duty=0.0024),
                              Signal("square", freq=200, vpp=3.3, offset=1.65, duty=0.008),
                              Signal("square", freq=50, vpp=3.3, offset=1.65, duty=0.05), None],
                             realtime=False)
    else:
        scope = HardwareScope.open

    def frames(sett, count):
        got = 0
        with scope() as sc, Acquisition(sc, sett) as acq:
            acq.start()
            deadline = time.monotonic() + max(30.0, count * 0.5)
            while got < count and time.monotonic() < deadline:
                f = acq.get(timeout=2.0)
                if f is None or not f.triggered:
                    continue
                got += 1
                if got % 100 == 0:
                    print(f"  {got}/{count} quadros", flush=True)
                yield f
            acq.stop()

    slow_best, slow_w = None, -1.0
    for f in frames(s, args.frames):
        triggered += 1
        fs = f.sample_rate
        for i, ch in ((1, 1), (2, 2)):
            w = pulse_widths(f.volts(ch), fs)
            widths[i] += w
            if i == 2 and w and max(w) > slow_w:
                slow_w, slow_best = max(w), f
        rise, _ = edges(f.volts(1))
        periods += list(np.diff(rise) / fs)
    isr_frames = 0
    for f in frames(s_isr, args.isr_frames or args.frames):
        isr_frames += 1
        w = pulse_widths(f.volts(0), f.sample_rate)
        widths[0] += w
        if w and max(w) > best_w:
            best_w, best = max(w), f
    fs = s.sample_rate
    per = np.asarray(periods) * 1e6
    result = {
        "instrumento": "Hantek 6074BE (USB), tools/osc_medir.py",
        "taxa_amostragem_MSa_s": round(fs / 1e6, 3),
        "resolucao_us": round(1e6 / fs, 3),
        "taxa_isr_MSa_s": round(s_isr.sample_rate / 1e6, 3),
        "resolucao_isr_us": round(1e6 / s_isr.sample_rate, 3),
        "quadros": triggered, "quadros_isr": isr_frames,
        "duracao_s": round(time.monotonic() - t0, 1),
        "janela_ms": round(s.record_seconds * 1e3, 3),
        "canais": {NAMES[i]: stats(widths[i]) for i in range(3)},
        "PB5 período": ({"n": int(per.size), "mean_us": round(float(per.mean()), 2),
                         "min_us": round(float(per.min()), 2), "max_us": round(float(per.max()), 2),
                         "jitter_max_us": round(float(np.abs(per - 5000.0).max()), 2)}
                        if per.size else {"n": 0}),
    }
    out = args.run / f"osciloscopio{args.tag}.json"
    out.write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
    if slow_best is not None:
        svg_frame(slow_best, args.run / f"osc_periodo{args.tag}.svg",
                  f"Quadro com o maior fim a fim em PA8 ({slow_w * 1e3:.2f} ms) — "
                  f"{fs / 1e6:.2f} MSa/s, disparo na subida de PB5")
    if best is not None:
        svg_frame(best, args.run / f"osc_tracos{args.tag}.svg",
                  f"Quadro com a maior largura de PB10 ({best_w * 1e6:.2f} µs) — "
                  f"{s_isr.sample_rate / 1e6:.2f} MSa/s, disparo na subida de PB10")
    print(json.dumps(result, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
