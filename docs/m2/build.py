#!/usr/bin/env python3
"""Gera docs/M2_Integracao_e_Medicoes.pdf a partir dos ensaios de bancada.

    python3 docs/m2/build.py        (ou: make m2)

Os ensaios usados estão em docs/m2/config.json:
    ensaio_principal  medições (C, R, J, pilhas, CPU, B) — de preferência o
                      de carga combinada máxima (E8)
    ensaio_malha      gráfico e tabela da malha fechada (degrau de baixo μ, E2)
Para cada um roda analise/medicoes.py, que também gera a planilha rta_m2.fods.
Figuras extras: arquivos .png/.jpg/.svg dentro da pasta do ensaio cujo nome
comece por "foto", "osc" ou "captura" entram no PDF; candump.log também.
Sem ensaios configurados o PDF sai com as células marcadas como pendentes.
"""
from __future__ import annotations

import base64
import json
import mimetypes
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "analise"))

import medicoes  # noqa: E402

PEND = "<span class='pend'>pendente (bancada)</span>"


def n(v, nd: int = 1, unit: str = "") -> str:
    if v is None:
        return "—"
    if isinstance(v, float):
        s = f"{v:,.{nd}f}".replace(",", " ").replace(".", ",")
    elif isinstance(v, int):
        s = f"{v:,}".replace(",", " ")
    else:
        s = str(v)
    return s + (f" {unit}" if unit else "")


def load_config() -> dict:
    path = Path(os.environ.get("M2_CONFIG", HERE / "config.json"))
    return json.loads(path.read_text(encoding="utf-8"))


def rel(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def run_dir(cfg: dict, key: str) -> Path | None:
    value = cfg.get(key) or ""
    path = ROOT / value
    return path if value and (path / "ecu.jsonl").exists() else None


def link_text(link: str | None) -> str:
    return {"can": "CAN 500 kbit/s/J1939 (C3CAN ↔ FDCAN1)",
            "hil": "VCP/LPUART1 (plano B, firmware <code>WHEEL_SRC=hil</code>)"}.get(link or "", "?")


def figure_files(path: Path | None) -> list[Path]:
    if path is None:
        return []
    return sorted(p for p in path.iterdir()
                  if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".svg")
                  and p.name.lower().startswith(("foto", "osc", "captura")))


def img_tag(path: Path) -> str:
    mime = mimetypes.guess_type(path.name)[0] or "image/png"
    data = base64.b64encode(path.read_bytes()).decode()
    return f"<img src='data:{mime};base64,{data}' alt='{path.name}'>"


# --------------------------------------------------------------------------- #
def task_table(res: dict | None) -> str:
    if res is None:
        return f"<p>{PEND}</p>"
    out = ["<table><tr><th>Tarefa</th><th class='n'>Prio</th><th class='n'>n</th>"
           "<th class='n'>C máx [µs]</th><th class='n'>C médio [µs]</th><th class='n'>R máx [µs]</th>"
           "<th class='n'>J máx [µs]</th><th class='n'>Seção crítica máx [µs]</th>"
           "<th class='n'>Pilha usada [palavras]</th><th class='n'>CPU média [%]</th></tr>"]
    for r in res["tasks"]:
        stack = (f"{r['stack_words'] - r['hwm_words']} / {r['stack_words']} ({n(r['stack_used_pct'])} %)"
                 if r["hwm_words"] is not None else "—")
        hold = n(r["mutex_hold_max_us"]) if r["task"] in medicoes.MUTEX_USERS else "—"
        out.append(f"<tr><td><code>{r['task']}</code></td><td class='n'>{r['prio']}</td>"
                   f"<td class='n'>{n(r['n'])}</td><td class='n'><b>{n(r['C_max_us'])}</b></td>"
                   f"<td class='n'>{n(r['C_avg_us'])}</td><td class='n'><b>{n(r['R_max_us'])}</b></td>"
                   f"<td class='n'>{n(r['jitter_us'])}</td><td class='n'>{hold}</td>"
                   f"<td class='n'>{stack}</td><td class='n'>{n(r['cpu_avg_pct'], 2)}</td></tr>")
    out.append("</table>")
    return "\n".join(out)


def system_table(res: dict | None) -> str:
    if res is None:
        return f"<p>{PEND}</p>"
    s = res["system"]
    heap = s["heap_free_min_bytes"]
    rows = [
        ("CPU total (média / máx. por janela de 1 s)",
         f"{n(s['cpu_load_avg_pct'])} % / {n(s['cpu_load_max_pct'])} %"),
        ("Heap livre mínimo desde o boot (heap_4, 16 384 B)",
         f"{n(heap)} B" + (f" ({n(100.0 * heap / 16384)} % livre)" if heap else "")),
        ("Ativações do controle / prazos de 5 ms perdidos",
         f"{n(s['control_activations'])} / {n(s['control_deadline_misses'])}"),
        ("Maior trecho com o scheduler suspenso (uxTaskGetSystemState)", n(s["scheduler_lock_max_us"], unit="µs")),
        ("Timeouts ao tomar o state_mutex (1 ms)", n(s["mutex_timeouts"])),
        ("CAN: quadros RX / perdas na fila / quadros TX / timeouts TX",
         f"{n(s['can_rx_frames'])} / {n(s['can_rx_losses'])} / {n(s['can_tx_frames'])} / {n(s['can_tx_timeouts'])}"),
        ("CAN: TEC / REC / eventos de bus-off", f"{n(s['can_tec'])} / {n(s['can_rec'])} / {n(s['can_bus_off_events'])}"),
        ("HIL: mensagens descartadas / bytes RX descartados / timeouts TX",
         f"{n(s['hil_message_losses'])} / {n(s['hil_uart_dropped_bytes'])} / {n(s['hil_uart_tx_timeouts'])}"),
        ("B1: bordas na ISR / acionamentos aceitos (debounce 100 ms)",
         f"{n(s['button_edges'])} / {n(s['button_accepted'])}"),
        ("B1: ISR → tSafety tratou (máx.)", n(s["button_latency_max_us"], unit="µs")),
    ]
    return ("<table><tr><th>Grandeza</th><th class='n'>Valor</th></tr>" +
            "".join(f"<tr><td>{k}</td><td class='n'>{v}</td></tr>" for k, v in rows) + "</table>")


def e2e_table(res: dict | None, loop: dict | None = None) -> str:
    if res is None:
        return f"<p>{PEND}</p>"
    s = res["system"]
    plant = s["plant"]
    cmd, rt = plant.get("ecu_command", {}), plant.get("hil_round_trip", {})
    link = res["meta"].get("link")
    chain = res["rta"]["chain"]
    src = "ISR FDCAN (HRW)" if link == "can" else "quadro 0x01 completo na tHilRx"
    measured = s["e2e_isr_to_control_max_us"]
    bound = chain["isr_to_control_us"]
    ok = measured is not None and measured <= bound
    rows = [
        (f"Na placa (TIM2): {src} → fim da tTractionCtrl, máximo",
         n(measured, unit="µs"),
         f"limite analítico {n(bound, 0)} µs = C da ISR + R tCanRx + espera até a liberação do "
         f"tEstimator (≤ 5 ms) + R tTractionCtrl "
         f"({'<span class=ok>medido ≤ analítico</span>' if ok else '<span class=bad>revisar</span>'})"),
        ("Na planta: intervalo entre comandos TSC1 da ECU (T = 10 ms), máximo",
         n(cmd.get("max_interval_ms"), 2, "ms"), f"{n(cmd.get('received'))} comandos; "
         f"{n(cmd.get('late'))} acima de 15 ms; {n(cmd.get('timeouts'))} timeouts de 100 ms"),
    ]
    if loop is not None:
        rx = loop["control"].get("reaction_ms", {})
        hrw = 20_000.0
        r_bound = (hrw + chain["total_us"] + 10_000.0) / 1000.0
        rows.append(
            (f"Na planta (CSV 100 Hz, ensaio <code>{loop['run']}</code>): slip ≥ 12 % → limite de torque "
             "aplicado na planta",
             f"p50 {n(rx.get('p50'), 0)} · máx {n(rx.get('max'), 0)} ms",
             f"n = {n(rx.get('n'))} intervenções. Cadeia inteira: período do HRW (20 ms) + HRW no FDCAN → TSC1 "
             f"no barramento ({n(chain['total_us'] / 1000.0)} ms analítico) + amostragem da planta (10 ms) = "
             f"{n(r_bound)} ms. Resolução de 10 ms; a ECU vê o slip médio das rodas tracionadas e a planta o "
             "da pior roda."))
    if rt.get("count"):
        rows.append(("Na planta: ida e volta por quadro PC → ECU → PC (0x01 → 0x81 com eco da sequência)",
                     f"p50 {n(rt['p50_ms'], 2)} · p99 {n(rt['p99_ms'], 2)} · máx {n(rt['max_ms'], 2)} ms",
                     f"n = {n(rt['count'])}; inclui USB/VCP nos dois sentidos"))
    return ("<table><tr><th>Medida</th><th class='n'>Valor</th><th>Critério / observação</th></tr>" +
            "".join(f"<tr><td>{a}</td><td class='n'><b>{b}</b></td><td>{c}</td></tr>" for a, b, c in rows) +
            "</table>")


def hiltx(res: dict | None, key: str) -> str:
    if res is None:
        return "—"
    row = next((r for r in res["rta"]["rows"] if r["task"] == "tHilTx"), {})
    return n(row.get(key), 0)


def b1_block(res: dict | None) -> str:
    """R3: evento esporádico do B1 (ISR EXTI → tSafety)."""
    if res is None:
        return ""
    s = res["system"]
    if not s.get("button_accepted"):
        return ("<p class='pend'>B1 (R3): o botão não foi acionado neste ensaio; latência a medir "
                "(ensaio E7).</p>")
    edges, acc = s.get("button_edges"), s.get("button_accepted")
    return ("<h3>Evento esporádico de hardware (R3): B1 → tSafety</h3>"
            f"<p>Ensaio <code>{res['run']}</code>: {n(acc)} acionamentos aceitos de {n(edges)} bordas na ISR "
            f"(debounce de 100 ms na tSafety). Latência ISR EXTI → fim do tratamento na tSafety, máxima: "
            f"<b>{n(s.get('button_latency_max_us'), unit='µs')}</b>, contra D = 5 ms da tSafety. A ISR só carimba o "
            "instante (TIM2) e chama <code>xTaskNotifyFromISR</code>; a inibição manual leva o limite de torque a 0 %.</p>")


def scope_block(res: dict | None, path: Path | None) -> str:
    if res is None:
        return ""
    parts = []
    if res["scope"]:
        parts.append("<h3>Osciloscópio</h3><table><tr><th>Medida (GPIO)</th><th class='n'>Valor</th></tr>" +
                     "".join(f"<tr><td>{k}</td><td class='n'>{v}</td></tr>" for k, v in res["scope"].items()) +
                     "</table>")
    osc = [p for p in figure_files(path) if p.name.lower().startswith("osc")]
    if osc:
        if not parts:
            parts.append("<h3>Osciloscópio</h3>")
        parts.append("<div class='imgs'>" + "".join(
            f"<figure>{img_tag(p)}<figcaption>{p.stem}</figcaption></figure>" for p in osc) + "</div>")
    if not parts:
        parts.append("<p class='small'>Osciloscópio (PB10 = ISR FDCAN, PB5 = tTractionCtrl, PA8 = chegada do "
                     "dado de roda → fim do controle): conferência externa das medidas da placa prevista para o "
                     "M3; neste marco os números vêm do DWT/TIM2 da própria NUCLEO.</p>")
    return "\n".join(parts)


def rta_table(res: dict | None) -> tuple[str, str]:
    if res is None:
        return f"<p>{PEND}</p>", ""
    rows = ["<table><tr><th>Tarefa</th><th class='n'>T [µs]</th><th class='n'>D [µs]</th>"
            "<th class='n'>C [µs]</th><th class='n'>B [µs]</th><th class='n'>S [µs]</th>"
            "<th class='n'>R analítico [µs]</th><th class='n'>R medido [µs]</th><th>R ≤ D e medido ≤ analítico</th></tr>"]
    bad = []
    for r in res["rta"]["rows"]:
        ok = r["ok"]
        if not ok:
            bad.append(r["task"])
        rows.append(f"<tr><td><code>{r['task']}</code></td><td class='n'>{n(int(r['T_us']))}</td>"
                    f"<td class='n'>{n(int(r['D_us']))}</td><td class='n'>{n(int(r['C_us']))}</td>"
                    f"<td class='n'>{n(r['B_us'])}</td><td class='n'>{n(int(r['S_us']))}</td>"
                    f"<td class='n'><b>{n(int(r['R_analytic_us']))}</b></td><td class='n'>{n(r['R_measured_us'])}</td>"
                    f"<td>{'<span class=ok>OK</span>' if ok else '<span class=bad>revisar</span>'}</td></tr>")
    rows.append("</table>")
    u = res["rta"]["u_total"] * 100
    note = (f"<p>Utilização com C × margem e ISRs: {n(u)} %. ")
    if bad:
        note += ("Linhas marcadas para revisar: o R medido passou do analítico ou o analítico passou de D — "
                 f"{', '.join(bad)}. Isso indica um termo que o modelo ainda não cobre (ISR com C orçado "
                 "abaixo do real, interferência não modelada) e é item do M3.</p>")
    else:
        note += "Em todas as tarefas R medido ≤ R analítico ≤ D: o modelo cobre o comportamento observado.</p>"
    return "\n".join(rows), note


def object_rows(res: dict | None) -> str:
    s = res["system"] if res else {}
    tasks = {t["task"]: t for t in res["tasks"]} if res else {}
    ev = res["control"] if res else {}

    def ev_(text: str) -> str:
        return text if res else PEND

    wait = max((t["mutex_wait_max_us"] or 0) for t in tasks.values()) if tasks else None
    hold = max((t["mutex_hold_max_us"] or 0.0) for t in tasks.values()) if tasks else None
    rows = [
        ("<code>can_rx_queue</code>", "fila 32 × <code>EcuCanFrame</code>", "ISR FDCAN1 → tCanRx",
         "desacopla a ISR curta da decodificação J1939; preserva ordem",
         ev_(f"{n(s.get('can_rx_frames'))} quadros, {n(s.get('can_rx_losses'))} perdas")),
        ("<code>state_mutex</code>", "mutex (herança de prioridade)", "tCanRx, tSafety, tEstimator, tTractionCtrl, tHilCtrl",
         "estado do veículo compartilhado; seções só copiam estruturas",
         ev_(f"maior seção {n(hold)} µs, maior espera {n(wait)} µs, {n(s.get('mutex_timeouts'))} timeouts")),
        ("<code>control_mailbox</code>, <code>hil_control_mailbox</code>", "fila de 1 + <code>xQueueOverwrite</code>",
         "tTractionCtrl → tCanTx / tHilCtrl", "consumidor só quer o comando mais recente; produtor nunca bloqueia",
         ev_(f"{n(tasks.get('tCanTx', {}).get('n'))} ativações da tCanTx, "
             f"{n(s.get('plant', {}).get('ecu_command', {}).get('late'))} comandos atrasados na planta")),
        ("<code>hil_rx_stream</code>", "stream buffer 512 B", "ISR LPUART1 → tHilRx",
         "bytes sem fronteira de mensagem; parser ressíncrono",
         ev_(f"{n(s.get('hil_uart_dropped_bytes'))} bytes descartados")),
        ("<code>hil_plant_queue</code> / <code>hil_tx_queue</code>", "filas 4 / 8", "tHilRx → tHilCtrl; várias → tHilTx",
         "ao lotar descarta o mais antigo e conta", ev_(f"{n(s.get('hil_message_losses'))} mensagens descartadas")),
        ("<code>ecu.events</code>", "event group", "todas; ISR FDCAN1_IT1",
         "estado (TC ativo, retenção, inibição, dado vencido, bus-off) lido sem consumir",
         ev_(f"{n(ev.get('count'))} intervenções sinalizadas por <code>TC_ACTIVE</code> na 0x81/status")),
        ("notificações", "<code>xTaskNotifyFromISR</code>, <code>vTaskNotifyGiveFromISR</code>",
         "B1, erro FDCAN → tSafety; TX completo → tCanTx/tHilTx", "receptor único: mais leve que semáforo",
         ev_(f"B1 {n(s.get('button_accepted'))} aceitos; timeouts TX CAN {n(s.get('can_tx_timeouts'))}, "
             f"UART {n(s.get('hil_uart_tx_timeouts'))}")),
        ("<code>tmSlipHold</code>", "timer one-shot 150 ms", "tTractionCtrl reinicia; callback limpa SLIP_HOLD",
         "retenção mínima da intervenção sem tarefa extra",
         ev_(f"menor intervenção {n(ev.get('min_dur_ms'))} ms (≥ 150 ms esperado)")),
    ]
    return "\n".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)


def loop_section(res: dict | None, path: Path | None) -> tuple[str, str, str]:
    if res is None or path is None:
        return f"<p>{PEND}</p>", "", ""
    figs = []
    for name, cap in (("grafico_intervencao.svg", "Detalhe da primeira intervenção"),
                      ("grafico_malha.svg", "Ensaio completo")):
        f = path / name
        if f.exists():
            figs.append(f"<figure>{f.read_text(encoding='utf-8')}<figcaption>{cap} — ensaio "
                        f"<code>{path.name}</code> (CSV da planta a 100 Hz).</figcaption></figure>")
    ev = res["control"]
    rows = "".join(f"<tr><td class='n'>{n(e['t_on_s'], 2)}</td><td class='n'>{n(e['slip_on_pct'])}</td>"
                   f"<td class='n'>{n(e['dur_ms'])}</td><td class='n'>{n(e['slip_off_pct'])}</td></tr>"
                   for e in ev["events"][:8])
    table = (f"<p>{n(ev['count'])} intervenções no ensaio; menor duração {n(ev['min_dur_ms'])} ms; maior idade "
             f"do comando da ECU vista pela planta {n(ev['cmd_age_max_ms'])} ms (timeout da planta: 100 ms).</p>"
             "<table><tr><th class='n'>início [s]</th><th class='n'>slip ao entrar [%]</th>"
             f"<th class='n'>duração [ms]</th><th class='n'>slip ao sair [%]</th></tr>{rows}</table>"
             if ev["events"] else "")
    extra = [p for p in figure_files(path) if not p.name.lower().startswith("osc")]
    images = ""
    if extra:
        images = "<div class='imgs'>" + "".join(
            f"<figure>{img_tag(p)}<figcaption>{p.stem}</figcaption></figure>" for p in extra) + "</div>"
    dump = path / "candump.log"
    if dump.exists():
        lines = dump.read_text(encoding="utf-8", errors="replace").splitlines()[:14]
        images += ("<h3>Trecho do barramento (<code>candump -L</code>)</h3><pre>" +
                   "\n".join(lines).replace("<", "&lt;") + "</pre>")
    return "\n".join(figs), table, images


def main() -> None:
    cfg = load_config()
    margin = float(cfg.get("margem", 1.2))
    main_dir, loop_dir = run_dir(cfg, "ensaio_principal"), run_dir(cfg, "ensaio_malha")
    b1_dir = run_dir(cfg, "ensaio_b1")
    res_b1 = medicoes.analyse(b1_dir, margin) if b1_dir else None
    res_main = medicoes.analyse(main_dir, margin) if main_dir else None
    res_loop = (res_main if loop_dir == main_dir else
                medicoes.analyse(loop_dir, margin) if loop_dir else None)

    ref = res_main or res_loop
    meta = ref["meta"] if ref else {}
    link = meta.get("link")
    if res_loop:
        cmd = res_loop["system"]["plant"].get("ecu_command", {})
        chain_summary = (f"pela {link_text(res_loop['meta'].get('link'))}: {n(res_loop['control']['count'])} "
                         f"intervenções do controle, {n(cmd.get('late'))} comandos atrasados e "
                         f"{n(cmd.get('timeouts'))} timeouts na planta")
    else:
        chain_summary = f"— {PEND}"
    chain_text = (
        "A cadeia completa roda na NUCLEO sob FreeRTOS: a planta Python publica HRW/EBC2/EEC1, a ISR do FDCAN1 "
        "carimba e enfileira cada quadro, tCanRx decodifica e atualiza o estado sob <code>state_mutex</code>, "
        "tEstimator filtra, tTractionCtrl calcula o slip e o limite de torque a cada 5 ms e publica no mailbox, e "
        "tCanTx transmite o TSC1 a cada 10 ms, que a planta aplica ao motor. ")
    if link == "hil":
        chain_text += (
            "<b>Nos ensaios deste M2 o barramento CAN não estava disponível</b> (adaptador C3CAN em troca de "
            "transceiver), então foi usada a variante <code>WHEEL_SRC=hil</code>: o quadro de planta 0x01 pela VCP "
            "faz o papel do sensor de roda (ISR LPUART1 → <code>hil_rx_stream</code> → tHilRx → "
            "<code>state_mutex</code>) e o comando volta na 0x81 (tHilCtrl → <code>hil_tx_queue</code> → tHilTx). "
            "Estimador, controle, timer, event group e mailboxes são os mesmos; só a entrada e a saída mudam.")
    elif link == "can":
        chain_text += "Os ensaios usaram o barramento CAN real a 500 kbit/s (C3CAN ↔ transceiver ↔ FDCAN1)."
    figs, control_table, bench = loop_section(res_loop, loop_dir)

    if res_main:
        a = res_main["meta"].get("args", {})
        method = (f"Ensaio <code>{res_main['run']}</code>: cenário <code>{a.get('scenario')}</code>, "
                  f"{n(a.get('duration'), 0)} s, evento de baixo μ a cada {n(a.get('slip_every'), 0)} s "
                  f"(0 = sem evento), ligação {link_text(res_main['meta'].get('link'))}. Firmware "
                  f"<code>{res_main['meta'].get('git', {}).get('describe')}</code> compilado com "
                  "<code>arm-none-eabi-gcc -O0 -g3</code> (configuração Debug, a mesma do CubeIDE), placa resetada "
                  "antes do ensaio: os máximos valem desde o boot. n = nº de ativações medidas de cada tarefa. "
                  "Um WCET medido é uma estimativa por baixo: a RTA usa margem sobre ele.")
    else:
        method = PEND
    rta_html, rta_note = rta_table(res_main)

    seq_svg = (ROOT / "modelo/svg/07_sd_cadeia_principal.svg").read_text(encoding="utf-8")
    subs = {
        "FW_REV": meta.get("git", {}).get("describe", "—") if ref else "—",
        "DATE": cfg.get("data", ""),
        "VIDEO": cfg.get("video") or "demonstração em aula",
        "CHAIN_SUMMARY": chain_summary,
        "EXTRA_TODO": "".join(f"<li>{t}</li>" for t in cfg.get("falta_extra", [])),
        "MARGIN_PCT": f"{(margin - 1) * 100:.0f} %",
        "MARGIN": f"{margin:g}".replace(".", ","),
        "CHAIN_TEXT": chain_text, "SVG_SEQ": seq_svg, "LOOP_FIGS": figs,
        "CONTROL_TABLE": control_table, "BENCH_IMAGES": bench,
        "OBJECT_ROWS": object_rows(res_main), "METHOD": method,
        "TASK_TABLE": task_table(res_main), "SYSTEM_TABLE": system_table(res_main),
        "E2E_TABLE": e2e_table(res_main, res_loop), "SCOPE": scope_block(res_main, main_dir),
        "RTA_FILE": rel(main_dir / "rta_m2.fods") if main_dir else "—",
        "RTA_TABLE": rta_html, "RTA_NOTE": rta_note,
        "AI_DECLARATION": cfg.get("declaracao_ia", ""),
        "B1_BLOCK": b1_block(res_b1 or res_main),
        "HILTX_R": hiltx(res_main, "R_analytic_us"), "HILTX_RM": hiltx(res_main, "R_measured_us"),
    }
    html = (HERE / "template.html").read_text(encoding="utf-8")
    for key, val in subs.items():
        html = html.replace(f"{{{{{key}}}}}", str(val))
    assert "{{" not in html, "placeholder sem valor no template"
    out_html = HERE / "M2.html"
    out_html.write_text(html, encoding="utf-8")

    chrome = next((shutil.which(c) for c in ("google-chrome", "chromium", "chromium-browser",
                                             "google-chrome-stable") if shutil.which(c)), None)
    if chrome is None:
        sys.exit("Chrome/Chromium não encontrado: abra docs/m2/M2.html e imprima em PDF.")
    pdf = ROOT / "docs" / "M2_Integracao_e_Medicoes.pdf"
    with tempfile.TemporaryDirectory() as profile:
        subprocess.run([chrome, "--headless=new", "--disable-gpu", f"--user-data-dir={profile}",
                        "--no-pdf-header-footer", f"--print-to-pdf={pdf}", out_html.as_uri()],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(pdf.relative_to(ROOT))
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if soffice and main_dir:
        with tempfile.TemporaryDirectory() as profile:
            subprocess.run([soffice, f"-env:UserInstallation=file://{profile}", "--headless",
                            "--convert-to", "xlsx", "--outdir", str(main_dir),
                            str(main_dir / "rta_m2.fods")],
                           check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print(rel(main_dir / "rta_m2.xlsx"))


if __name__ == "__main__":
    os.chdir(ROOT)
    main()
