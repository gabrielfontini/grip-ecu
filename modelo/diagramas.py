#!/usr/bin/env python3
"""Gera os diagramas SysML/UML (M1, atualizados no M3) em modelo/svg/ (só biblioteca padrão).

    python3 modelo/diagramas.py

Cada função abaixo é a fonte de um diagrama; os nomes de tarefas, objetos,
PGNs e tempos seguem firmware/traction_ecu/Core/Src/traction_ecu.c e
analise/tarefas.md.
"""
from __future__ import annotations

from pathlib import Path

from svglib import FILL, MUTED, Seq, Svg

OUT = Path(__file__).resolve().parent / "svg"


# --------------------------------------------------------------------------- #
# 1. Diagrama de requisitos
# --------------------------------------------------------------------------- #
def req() -> Svg:
    s = Svg(1120, 500, "req Requisitos temporais")
    s.frame("req", "[pacote] Requisitos da ECU de tração")

    s.req(410, 34, 300, 94, "TCS", "ECU de controle de tração",
          "Limitar o torque do motor pelo slip das\nrodas motrizes via CAN/J1939, com fail-safe")
    s.req(20, 34, 330, 94, "F1–F5", "Funcionais (Must)",
          "F1 ler HRW/EEC1 · F2 limitar torque por slip\nF3 enviar TSC1 · F4 fail-safe 0 % · F5 planta")
    s.req(770, 34, 330, 94, "R1–R11", "Piso técnico (Must)",
          "tarefas, periodicidade, ISR, sincronização, filas,\nmutex, timer, memória, driver, WCET, RTA")
    s.line(350, 81, 404, 81)
    s.cplus(410, 81)
    s.line(770, 81, 716, 81)
    s.cplus(710, 81)

    rts = [
        ("RT1", "Quadro CAN de roda", "Tratar HRW/EBC2/EEC1\nTmin = D = 2,5 ms · firm",
         "tCanRx", "FDCAN1_IT0 → can_rx_queue",
         "E5 · rajada cangen", "perdas = 0 · R ≤ 2,5 ms"),
        ("RT2", "Lei de controle", "Slip e limite de torque\nT = D = 5 ms · hard",
         "tTractionCtrl", "tEstimator → estado (mutex)",
         "E2 · degrau de μ", "0x83: misses = 0, R ≤ 5 ms"),
        ("RT3", "Comando TSC1", "Enviar TSC1 ao motor\nT = D = 10 ms · hard",
         "tCanTx", "gatekeeper do FDCAN TX",
         "E1 · período do TSC1", "candump: Δt = 10 ± 1 ms"),
        ("RT4", "Evento seguro", "B1 ou bus-off → torque 0 %\nTmin = 20 ms · D = 5 ms · hard",
         "tSafety", "EXTI B1 / FDCAN_IT1 → notif.",
         "E7 / E4 · B1 e bus-off", "latência B1 ≤ 5 ms"),
        ("RT5", "Dados vencidos", "Roda sem dados > 50 ms → 0 %\nT = D = 20 ms · hard",
         "tSafety + tTractionCtrl", "idade > 50 ms → STALE",
         "E3 · perda de HRW", "0 % em ≤ 50 + 20 ms"),
    ]
    for i, (rid, name, text, blk, blk_txt, tc, tc_txt) in enumerate(rts):
        x = 20 + i * 220
        s.req(x, 176, 200, 94, rid, name, text)
        px = 470 + i * 45
        s.line(x + 100, 176, px, 140)
        s.cplus(px, 134)
        # bloco que satisfaz
        s.block(x + 28, 322, 172, 62, blk, comps=[("", [blk_txt])], name_size=11)
        s.line(x + 114, 322, x + 114, 272, dash="6,4", end="open")
        s.label(x + 114, 302, "«satisfy»", size=9, italic=True)
        # caso de teste que verifica
        s.block(x + 28, 410, 172, 62, tc, stereo="testCase", fill=FILL["test"],
                comps=[("", [tc_txt])], name_size=11)
        s.path([(x + 28, 441), (x + 12, 441), (x + 12, 272)], dash="6,4", end="open")
        s.label(x + 12, 395, "«verify»", size=9, italic=True, anchor="start")
    s.text(1100, 492, "IDs RT1–RT5 da proposta M0; ensaios E0–E9 do plano de verificação (seção 6)",
           anchor="end", size=9, color=MUTED, italic=True)
    return s


# --------------------------------------------------------------------------- #
# 2. BDD
# --------------------------------------------------------------------------- #
def bdd() -> Svg:
    s = Svg(1120, 610, "bdd Arquitetura")
    s.frame("bdd", "[pacote] Arquitetura do sistema TCS-HIL")
    s.block(440, 34, 240, 52, "Sistema TCS-HIL")

    row = [
        (20, 200, "PC de bancada", FILL["pc"],
         [("parts", ["planta : PlantaVeicular", "painel : PainelWeb", "can0 : SocketCAN"]),
          ("values", ["Python 3 · passo de 10 ms"])]),
        (240, 190, "C3CAN", FILL["hw"],
         [("parts", ["mcu : ESP32-C3 (TWAI)", "xcvr : SN65HVD251 (5 V)"]),
          ("values", ["SLCAN, S6 = 500 kbit/s"])]),
        (450, 170, "BarramentoCAN", FILL["hw"],
         [("values", ["500 kbit/s · J1939 29 bits", "2 × 120 Ω (≈ 60 Ω)"])]),
        (640, 170, "Transceiver", FILL["hw"],
         [("parts", ["SN65HVD251 (5 V)"]),
          ("values", ["R → divisor 1k/2k → PA11", "D ← PA12 (3,3 V TTL)"])]),
        (830, 270, "NUCLEO-G431RB", FILL["hw"],
         [("parts", ["mcu : STM32G431RB · 170 MHz", "fdcan1 : FDCAN1 (PA12/PA11)",
                     "lpuart1 : LPUART1 → VCP", "tim2 : TIM2 1 MHz (timestamps)",
                     "b1 : Botão B1 (PC13, EXTI)", "stlink : ST-LINK (VCP, SWD)",
                     "trace : PB10, PB5, PA8"]),
          ("values", ["128 KiB Flash · 32 KiB SRAM"])]),
    ]
    s.line(560, 86, 560, 112, start="dia")
    s.line(120, 112, 965, 112)
    for x, w, name, fill, comps in row:
        h = 180 if name == "NUCLEO-G431RB" else 150
        s.block(x, 136, w, h, name, comps=comps, fill=fill)
        s.line(x + w / 2, 112, x + w / 2, 136)

    # firmware
    s.block(250, 350, 470, 92, "FirmwareECU", fill=FILL["sw"],
            comps=[("values", ["FreeRTOS 10.3.1 / CMSIS-RTOS v2 · preemptivo · tick 1 kHz",
                               "heap_4 16 KiB · 9 tarefas de aplicação/HIL + Tmr Svc"])])
    s.path([(720, 390), (965, 390), (965, 318)], dash="6,4", end="open")
    s.label(850, 386, "«allocate» (executa em mcu)", size=9, italic=True)

    mods = [
        ("CanDriver", ["Init (filtros PGN)", "Send(frame, timeout)", "ServiceBusOff(hold)",
                       "ISR RX → fila"]),
        ("HilUartDriver", ["Init(stream, tx_task)", "Send(buf, n, timeout)",
                           "ISR RX → stream"]),
        ("J1939Codec", ["DecodeHrw / Ebc2", "DecodeEec1", "EncodeTsc1",
                        "EncodeTractionStatus"]),
        ("TractionControl", ["Init(config)", "Step(in, dt, out)", "12 % / 8 % + PI"]),
        ("HilProtocol", ["ParseByte (estados)", "Crc16 CCITT", "contadores CRC/cabeç."]),
        ("EcuDiag", ["RecordRelease (jitter)", "RecordExecution (DWT)", "IsrExit (DWT, M3)"]),
        ("TractionEcu", ["Create: tarefas e", "objetos do núcleo", "Panic(reason)"]),
    ]
    s.line(485, 442, 485, 466, start="dia")
    s.line(8 + 75, 466, 8 + 6 * 158 + 75, 466)
    for i, (name, ops) in enumerate(mods):
        x = 8 + i * 158
        s.block(x, 490, 150, 108, name, stereo="block", fill="#ffffff", name_size=11,
                comps=[("operations", ops)])
        s.line(x + 75, 466, x + 75, 490)
    return s


# --------------------------------------------------------------------------- #
# 3. IBD
# --------------------------------------------------------------------------- #
def ibd() -> Svg:
    s = Svg(1120, 580, "ibd Sistema TCS-HIL")
    s.frame("ibd", "[block] Sistema TCS-HIL")

    # PC
    s.rect(20, 44, 200, 420, fill=FILL["pc"], rx=3)
    s.text(120, 62, "pc : PC de bancada", anchor="middle", size=11, weight="bold")
    s.block(36, 80, 168, 56, "planta :\nPlantaVeicular", stereo="", fill="#ffffff",
            name_size=10.5)
    s.block(36, 190, 168, 40, "can0 : SocketCAN", stereo="", fill="#ffffff", name_size=10.5)
    s.block(36, 340, 168, 40, "tty : VCP (ttyACM)", stereo="", fill="#ffffff",
            name_size=10.5)
    s.block(36, 406, 168, 40, "painel : PainelWeb", stereo="", fill="#ffffff",
            name_size=10.5)
    s.line(110, 136, 110, 190, end="arr")
    s.path([(36, 116), (28, 116), (28, 360), (36, 360)], end="arr", start="arr")
    s.line(120, 380, 120, 406, end="arr", start="arr")
    s.label(116, 165, "frames", size=9, anchor="start")
    s.label(34, 300, "0x01 / 0x8x", size=9, anchor="start")

    # C3CAN, barramento, transceiver
    s.block(262, 180, 120, 60, "c3can :\nC3CAN", stereo="", fill=FILL["hw"], name_size=10.5)
    s.block(420, 170, 80, 80, "bus :\nBarramento\nCAN", stereo="", fill=FILL["hw"],
            name_size=10)
    s.block(540, 180, 110, 60, "xcvr :\nSN65HVD251", stereo="", fill=FILL["hw"],
            name_size=10.5)

    # NUCLEO
    s.rect(690, 44, 410, 420, fill=FILL["hw"], rx=3)
    s.text(895, 62, "nucleo : NUCLEO-G431RB", anchor="middle", size=11, weight="bold")
    s.block(850, 190, 120, 40, "fdcan1 : FDCAN1", stereo="", fill="#ffffff", name_size=10)
    s.block(710, 262, 115, 40, "b1 : Botão B1", stereo="", fill="#ffffff", name_size=10)
    s.block(850, 262, 120, 40, "exti : EXTI13", stereo="", fill="#ffffff", name_size=10)
    s.block(710, 340, 115, 40, "stlink : VCP", stereo="", fill="#ffffff", name_size=10)
    s.block(850, 340, 120, 40, "lpuart1 : LPUART1", stereo="", fill="#ffffff", name_size=10)
    s.block(850, 404, 120, 40, "trace : GPIO", stereo="", fill="#ffffff", name_size=10)
    s.block(1000, 84, 86, 360, "fw :\nFirmware\nECU", stereo="", fill=FILL["sw"],
            name_size=10.5)
    s.text(1043, 200, "tCanRx\ntSafety\ntEstimator\ntTraction-\n  Ctrl\ntCanTx\ntHilRx\ntHilCtrl\n"
           "tHilTx\ntDiagnostics", anchor="middle", size=9, color=MUTED)

    # portas e conectores — cadeia CAN (y = 210)
    for x in (220, 262, 382, 420, 500, 540, 650, 690):
        s.port(x, 210)
    s.line(224, 210, 258, 210, end="arr", start="arr")
    s.line(386, 210, 416, 210, end="arr", start="arr")
    s.line(504, 210, 536, 210, end="arr", start="arr")
    s.line(654, 210, 686, 210, end="arr", start="arr")
    s.line(204, 210, 216, 210)
    s.line(694, 210, 850, 210, end="arr", start="arr")
    s.line(970, 210, 1000, 210, end="arr", start="arr")
    s.label(240, 230, "USB\nSLCAN", size=8.5)
    s.label(401, 232, "CANH\nCANL", size=8.5)
    s.label(520, 232, "CANH\nCANL", size=8.5)
    s.label(670, 232, "CTX/CRX", size=8.5)
    s.label(770, 204, "PA12 / PA11", size=8.5)

    s.note(250, 84, 420, 64,
           "itemFlow → ECU: HRW 65134 (20 ms) · EEC1 61444 (20 ms)\n"
           "                         EBC2 65215 (100 ms)\n"
           "itemFlow ← ECU: TSC1 PGN 0 (10 ms) · status 0xFF20 (100 ms)")
    s.line(460, 148, 460, 170, dash="3,3", sw=1)

    # cadeia VCP (y = 360)
    for x in (220, 690):
        s.port(x, 360)
    s.line(204, 360, 216, 360)
    s.line(224, 360, 686, 360, end="arr", start="arr")
    s.line(694, 360, 710, 360)
    s.line(825, 360, 850, 360, end="arr", start="arr")
    s.line(970, 360, 1000, 360, end="arr", start="arr")
    s.label(455, 352, "→ 0x01 estado da planta, 36 B a cada 10 ms (230 400 8N1, CRC-16)", size=9)
    s.label(455, 378, "← 0x81 comando a cada 10 ms · 0x82–0x86, 0x89: uma a cada 200 ms",
            size=9)
    s.label(455, 400, "USB (ST-LINK VCP)", size=8.5, italic=True)

    # B1 e trace
    s.line(825, 282, 850, 282, end="arr")
    s.line(970, 282, 1000, 282, end="arr")
    s.label(985, 275, "IRQ", size=8)
    s.line(1000, 424, 970, 424, end="arr")
    s.port(910, 464)
    s.line(910, 444, 910, 460)
    s.line(910, 468, 910, 500, end="arr")
    s.block(820, 500, 180, 44, "osc : Osciloscópio 6074BE", stereo="", fill=FILL["obj"],
            name_size=10)
    s.label(916, 486, "PB10 ISR · PB5 controle · PA8 e2e", size=8.5, anchor="start")
    s.text(24, 560, "Portas: quadrados nas bordas. Setas duplas = fluxo nos dois sentidos. "
           "Os PGNs e mensagens HIL são os itemFlows de cada conector.",
           size=9, color=MUTED, italic=True)
    return s


# --------------------------------------------------------------------------- #
# 4. Máquina de estados — tTractionCtrl
# --------------------------------------------------------------------------- #
def stm_ctrl() -> Svg:
    s = Svg(1120, 520, "stm tTractionCtrl")
    s.frame("stm", "tTractionCtrl")

    # modo do controlador -------------------------------------------------
    s.initial(60, 78)
    s.line(60, 84, 60, 118, end="arr")
    s.state(30, 120, 220, 84, "Inativo",
            ["entry / integral := 0", "do / limite := demanda do motorista",
             "TC_ACTIVE := 0"])
    s.rect(420, 66, 340, 236, fill="#f6f9fd", rx=12)
    s.text(590, 84, "Intervindo  (TC_ACTIVE := 1)", anchor="middle", size=11, weight="bold")
    s.state(436, 116, 140, 86, "Regulando",
            ["do / redução = 8 % +", "  Kp·e + Ki·∫e", "e = slip − 8 %"], fill="#ffffff")
    s.state(612, 116, 138, 86, "Retendo",
            ["slip ≤ 8 % e", "SLIP_HOLD = 1", "do / mantém redução"], fill="#ffffff")
    s.line(576, 142, 612, 142, end="arr")
    s.line(612, 180, 576, 180, end="arr")
    s.label(594, 110, "[slip ≤ 8 %]", size=8.5)
    s.label(594, 214, "[slip > 8 %]", size=8.5)
    # auto-transição de Regulando
    s.path([(470, 202), (470, 226), (520, 226), (520, 204)], end="arr")
    s.label(495, 240, "[slip ≥ 12 %] / xTimerReset(tmSlipHold)", size=8.5)
    s.note(436, 258, 312, 38,
           "tmSlipHold (one-shot, 150 ms) expira → callback\nlimpa SLIP_HOLD no event group (Tmr Svc)", size=9)

    s.line(250, 150, 436, 150, end="arr")
    s.label(338, 138, "[v ≥ 1 m/s ∧ slip ≥ 12 %]", size=9)
    s.label(338, 164, "/ SLIP_HOLD := 1", size=9)
    # Retendo → Inativo (por cima)
    s.path([(681, 116), (681, 46), (140, 46), (140, 120)], end="arr")
    s.label(400, 42, "[slip ≤ 8 % ∧ SLIP_HOLD = 0] / integral := 0", size=9)
    # Intervindo → Inativo por velocidade baixa
    s.path([(420, 272), (330, 272), (330, 190), (250, 190)], end="arr")
    s.label(372, 266, "[v < 1 m/s]", size=9)

    s.state(180, 390, 300, 90, "FailSafe",
            ["entry / integral := 0 ; TC_ACTIVE := 1", "do / limite := 0 % (TSC1 override)",
             "failsafe_active := 1"], fill=FILL["fail"])
    s.path([(60, 204), (60, 432), (180, 432)], end="arr")
    s.label(64, 330, "[G_fs]", size=9, anchor="start")
    s.path([(600, 302), (600, 432), (480, 432)], end="arr")
    s.label(604, 360, "[G_fs]", size=9, anchor="start")
    s.line(230, 390, 230, 204, end="arr")
    s.label(236, 330, "[dados válidos ∧ ¬INHIBIT ∧ ¬BUS_OFF]", size=9, anchor="start")
    s.note(500, 440, 262, 60,
           "G_fs = idade(roda) > 50 ms ∨ MANUAL_INHIBIT\n         ∨ CAN_BUS_OFF  (tem prioridade)\n"
           "Guardas avaliadas a cada 5 ms.", size=9)

    # ciclo da tarefa (visão do núcleo) ------------------------------------
    s.line(790, 30, 790, 505, dash="6,5", stroke=MUTED, sw=1)
    s.text(950, 46, "Ciclo da tarefa (núcleo)", anchor="middle", size=11, weight="bold")
    s.initial(950, 64)
    s.line(950, 70, 950, 84, end="arr")
    s.state(860, 86, 180, 50, "Bloqueada", ["vTaskDelayUntil(5 ms)"])
    s.line(950, 136, 950, 168, end="arr")
    s.label(955, 156, "[liberação a cada 5 ms]", size=8.5, anchor="start")
    s.state(860, 170, 180, 72, "LendoEntradas",
            ["take state_mutex (≤ 1 ms)", "copia estimado + idade", "give; xEventGroupGetBits"])
    s.line(950, 242, 950, 268, end="arr")
    s.state(860, 270, 180, 50, "Calculando", ["TractionControl_Step; PB5↑"])
    s.line(950, 320, 950, 346, end="arr")
    s.state(860, 348, 180, 86, "Publicando",
            ["xQueueOverwrite × 2", "(control / hil mailbox)", "xTimerReset se slip ≥ 12 %",
             "PA8↓ PB5↓; mede e2e"])
    s.path([(1040, 391), (1062, 391), (1062, 111), (1040, 111)], end="arr")
    s.label(1066, 250, "WCET\n(DWT)", size=8.5, anchor="start")
    s.text(950, 460, "Mutex indisponível em 1 ms → usa\na última cópia (não bloqueia o prazo).",
           anchor="middle", size=9, color=MUTED, italic=True)
    return s


# --------------------------------------------------------------------------- #
# 5. Máquina de estados — tSafety (regiões ortogonais)
# --------------------------------------------------------------------------- #
def stm_safety() -> Svg:
    s = Svg(1120, 490, "stm tSafety")
    s.frame("stm", "tSafety")
    s.rect(16, 34, 1088, 444, fill="#fbfcfe", rx=12)
    s.text(560, 52, "Operando — ativada por xTaskNotifyWait(B1 | CAN_ERROR) ou timeout de 20 ms;"
           " cada ativação avalia as três regiões  (D = 5 ms, RT4)",
           anchor="middle", size=10.5, weight="bold")
    s.line(16, 62, 1104, 62, sw=0.8)
    s.line(16, 188, 1104, 188, dash="8,5")
    s.line(16, 318, 1104, 318, dash="8,5")

    # região 1 — inibição manual
    s.text(26, 80, "Inibição manual (B1)", size=10, italic=True, color=MUTED)
    s.initial(110, 130)
    s.line(116, 130, 158, 130, end="arr")
    s.state(160, 100, 210, 62, "Liberado", ["MANUAL_INHIBIT = 0"])
    s.state(640, 100, 230, 62, "Inibido", ["MANUAL_INHIBIT = 1", "→ controle força 0 %"],
            fill=FILL["fail"])
    s.line(370, 116, 640, 116, end="arr")
    s.label(505, 110, "B1 [Δt ≥ 100 ms] / set bit; mede latência (0x82)", size=9)
    s.line(640, 150, 370, 150, end="arr")
    s.label(505, 166, "B1 [Δt ≥ 100 ms] / clear bit", size=9)
    s.note(890, 96, 200, 52, "B1 com Δt < 100 ms:\nignorado (bounce); o debounce\né na tarefa, não na ISR", size=9)

    # região 2 — dados de roda
    s.text(26, 206, "Dados de roda (HRW / EBC2)", size=10, italic=True, color=MUTED)
    s.state(160, 226, 210, 62, "Válidos", ["SENSOR_STALE = 0"])
    s.state(640, 226, 230, 62, "Vencidos", ["SENSOR_STALE = 1", "→ controle força 0 %"],
            fill=FILL["fail"])
    s.line(370, 242, 640, 242, end="arr")
    s.label(505, 236, "[idade da roda > 50 ms] / set SENSOR_STALE", size=9)
    s.line(640, 276, 370, 276, end="arr")
    s.label(505, 292, "[quadro novo, idade ≤ 50 ms] / clear", size=9)
    s.initial(930, 257)
    s.line(924, 257, 872, 257, end="arr")
    s.label(940, 280, "boot: sem dados", size=9, anchor="start", bg=False)

    # região 3 — barramento CAN
    s.text(26, 336, "Barramento CAN (CanDriver_ServiceBusOff)", size=10, italic=True,
           color=MUTED)
    s.initial(46, 386)
    s.line(52, 386, 78, 386, end="arr")
    s.state(80, 356, 200, 60, "ErrorActive", ["CAN_BUS_OFF = 0"])
    s.state(440, 352, 210, 72, "BusOff",
            ["FDCAN fora do barramento", "CCCR.INIT = 1 · torque 0 %"], fill=FILL["fail"])
    s.state(820, 356, 230, 60, "Religando", ["128 × 11 bits recessivos"])
    s.line(280, 380, 440, 380, end="arr")
    s.label(360, 368, "FDCAN1_IT1 [PSR.BO = 1]", size=9)
    s.label(360, 396, "/ ISR: set CAN_BUS_OFF, notifica", size=9)
    s.line(650, 380, 820, 380, end="arr")
    s.label(735, 368, "[t − t_busoff ≥ 100 ms]", size=9)
    s.label(735, 396, "/ CCCR.INIT := 0", size=9)
    s.path([(935, 416), (935, 456), (180, 456), (180, 416)], end="arr")
    s.label(558, 452, "[PSR.BO = 0] / clear CAN_BUS_OFF ; bus_off_recoveries++", size=9)
    return s


# --------------------------------------------------------------------------- #
# 6. Máquina de estados — parser HIL (tHilRx)
# --------------------------------------------------------------------------- #
def stm_hilrx() -> Svg:
    s = Svg(1120, 400, "stm tHilRx")
    s.frame("stm", "tHilRx · periódica 10 ms (M3) · HilProtocol_ParseByte")
    # nível da tarefa
    s.initial(30, 74)
    s.line(36, 74, 58, 74, end="arr")
    s.state(60, 50, 250, 48, "Bloqueada", acts=["vTaskDelayUntil(10 ms)"])
    s.state(420, 50, 330, 48, "Esvaziando", acts=["xStreamBufferReceive(…, 0) até vazio ou 512 B"])
    s.line(310, 74, 418, 74, end="arr")
    s.label(364, 66, "[tick de liberação]", size=9)
    s.path([(750, 66), (800, 66), (800, 40), (370, 40), (370, 58), (312, 58)], end="arr")
    s.label(585, 36, "[stream vazio ∨ 512 B] / RecordExecution", size=9)
    s.path([(585, 98), (585, 128)], end="arr")
    s.label(700, 116, "cada byte → parser (abaixo)", size=9)
    s.note(830, 44, 270, 58,
           "M2: bloqueava no stream com nível de\ndisparo 1 B → ~3 400 ativações/s.\n"
           "M3: T = 10 ms exato; buffer de 512 B cobre\nT + R ≤ 20 ms (461 B a 230 400 bit/s).")
    # parser (subestados)
    s.rect(20, 132, 1080, 248, fill="#ffffff", rx=8, dash="5,4")
    s.text(32, 150, "Parser (estado mantido entre ativações)", size=10, weight="bold")
    names = ["SOF_1", "SOF_2", "HEADER", "PAYLOAD", "CRC_0", "CRC_1"]
    xs = [40, 205, 370, 590, 760, 930]
    y = 206
    for x, n in zip(xs, names):
        s.state(x, y, 120, 46, n)
    s.initial(30, y + 23)
    s.line(34, y + 23, 38, y + 23, end="arr")
    labels = ["[b = 0xA5]", "[b = 0x5A]", "[4 B: ver = 1,\nlen 1..64]", "[len bytes]",
              "[1 byte]"]
    for i, lab in enumerate(labels):
        x1, x2 = xs[i] + 120, xs[i + 1]
        s.line(x1, y + 23, x2, y + 23, end="arr")
        s.label((x1 + x2) / 2, y + 16 - (6 if "\n" in lab else 0), lab, size=9)
    s.path([(430, y), (430, 172), (820, 172), (820, y)], end="arr")
    s.label(625, 168, "[len = 0]", size=9)
    s.path([(265, y + 46), (265, y + 70), (100, y + 70), (100, y + 46)], end="arr")
    s.label(185, y + 84, "[outro byte]", size=9)
    s.path([(430, y + 46), (430, y + 100), (80, y + 100), (80, y + 46)], end="arr")
    s.label(260, y + 114, "[ver ≠ 1 ∨ len > 64] / header_errors++", size=9)
    s.path([(990, y + 46), (990, y + 136), (60, y + 136), (60, y + 46)], end="arr")
    s.label(560, y + 132, "[CRC ok] / frames_ok++, xQueueSend(hil_plant_queue)   ·   "
            "[CRC erro] / crc_errors++", size=9)
    s.text(1100, 392, "contadores do parser saem na mensagem 0x89 (E6: lixo injetado na VCP)",
           anchor="end", size=9, color=MUTED, italic=True)
    return s


# --------------------------------------------------------------------------- #
# 7. Sequência — cadeia principal com a ISR
# --------------------------------------------------------------------------- #
def seq_main() -> Svg:
    s = Svg(1360, 820, "sd Cadeia principal")
    s.frame("sd", "Cadeia principal HRW → TSC1 (com a ISR FDCAN1)")
    q = Seq(s, [
        ("pl", "Planta\n(PC)", "pc"), ("bus", "C3CAN +\nbarramento", "hw"),
        ("fd", "FDCAN1\n(periférico)", "hw"), ("isr", "ISR\nFDCAN1", "isr"),
        ("q", "can_rx_queue\n(32)", "obj"), ("rx", "tCanRx\n(prio 10)", "task"),
        ("st", "estado\n(state_mutex)", "obj"), ("est", "tEstimator\n(prio 8)", "task"),
        ("ctl", "tTractionCtrl\n(prio 7)", "task"), ("mb", "control_\nmailbox (1)", "obj"),
        ("tx", "tCanTx\n(prio 6)", "task"),
    ], x0=72, dx=104, top=36)
    bottom = 790
    q.heads(bottom)
    q.y = 106
    q.msg("pl", "bus", "HRW 65134 (20 ms)", async_=True)
    q.msg("bus", "fd", "quadro 29 bits", async_=True)
    y_irq = q.msg("fd", "isr", "IRQ RF0N (filtro)", async_=True)
    q.msg("isr", "isr", "TIM2 → timestamp; PA8↑ PB10↑")
    q.msg("isr", "q", "xQueueSendFromISR", async_=True)
    y_isr_end = q.msg("isr", "isr", "portYIELD_FROM_ISR; PB10↓")
    q.act("isr", y_irq, y_isr_end + 14, fill=FILL["isr"])
    y_rx = q.msg("q", "rx", "desbloqueia", async_=True)
    q.msg("rx", "rx", "J1939_DecodeHrw")
    y_rx_end = q.msg("rx", "st", "take; raw ← HRW; give")
    q.act("rx", y_rx, y_rx_end + 6)
    q.bracket(1250, y_irq, y_rx_end, "RT1: R ≤ 2,5 ms")

    y = q.y + 4
    s.label(640, y, "··· próxima liberação de 5 ms (espera ≤ 5 ms) ···", size=9.5,
            italic=True, color=MUTED)
    q.y = y + 26
    y_est = q.msg("est", "st", "take; filtro α = 0,35; give", off_b=0)
    q.act("est", y_est - 8, y_est + 8)
    y_ctl = q.msg("ctl", "st", "take; copia estimado e idade; give")
    q.msg("ctl", "ctl", "PB5↑; TractionControl_Step")
    q.msg("ctl", "ctl", "slip ≥ 12 % → xTimerReset")
    y_ctl_end = q.msg("ctl", "mb", "xQueueOverwrite(cmd)", async_=True)
    q.msg("ctl", "ctl", "PA8↓ PB5↓; e2e, misses")
    q.act("ctl", y_ctl - 8, y_ctl_end + 34)
    q.bracket(1250, y_est - 8, y_ctl_end + 30, "RT2: D = 5 ms")
    q.bracket(1318, y_irq, y_ctl_end + 30, "e2e\n0x83")

    y = q.y + 4
    s.label(640, y, "··· próxima liberação de 10 ms (espera ≤ 10 ms) ···", size=9.5,
            italic=True, color=MUTED)
    q.y = y + 26
    y_tx = q.msg("tx", "mb", "xQueuePeek")
    q.msg("tx", "tx", "J1939_EncodeTsc1")
    q.msg("tx", "fd", "CanDriver_Send(TSC1, timeout 2 ms)")
    y_out = q.msg("fd", "bus", "TSC1 PGN 0 (limite %)", async_=True)
    q.msg("bus", "pl", "TSC1 → limita torque", async_=True)
    y_tc = q.msg("fd", "isr", "IRQ TX completo", async_=True)
    y_ntf = q.msg("isr", "tx", "vTaskNotifyGiveFromISR (só se a FIFO TX estava cheia)",
                  async_=True)
    q.act("isr", y_tc, y_ntf + 6, fill=FILL["isr"])
    q.act("tx", y_tx - 8, y_out + 4)
    q.bracket(1250, y_tx - 8, y_out, "RT3: T = 10 ms")
    s.text(24, 810, "Setas abertas = assíncronas (fila, notificação, barramento); cheias = chamada. "
           "PA8 (TRACE_E2E) sobe na ISR e desce no fim do controle: latência fim a fim no osciloscópio.",
           size=9, color=MUTED, italic=True)
    return s


# --------------------------------------------------------------------------- #
# 8. Sequência — evento esporádico B1 (R3 / RT4)
# --------------------------------------------------------------------------- #
def seq_b1() -> Svg:
    s = Svg(1160, 600, "sd Evento B1")
    s.frame("sd", "Evento esporádico B1 → torque seguro (R3, RT4)")
    q = Seq(s, [
        ("op", "Operador", "pc"), ("isr", "ISR EXTI15_10\n(B1, PC13)", "isr"),
        ("saf", "tSafety\n(prio 9)", "task"), ("ev", "ecu.events\n(event group)", "obj"),
        ("ctl", "tTractionCtrl\n(prio 7)", "task"), ("mb", "control_\nmailbox", "obj"),
        ("tx", "tCanTx\n(prio 6)", "task"), ("pl", "Planta\n(PC)", "pc"),
    ], x0=76, dx=124, top=36)
    q.heads(580)
    q.y = 106
    y0 = q.msg("op", "isr", "pressiona B1 (borda)", async_=True)
    q.msg("isr", "isr", "timestamp ← TIM2")
    q.msg("isr", "saf", "xTaskNotifyFromISR(BUTTON)", async_=True)
    y_isr = q.msg("isr", "isr", "portYIELD_FROM_ISR")
    q.act("isr", y0, y_isr + 14, fill=FILL["isr"])
    y_saf = q.msg("saf", "saf", "acorda e preempta prio < 9")
    fy = q.y - 8
    q.y += 18
    q.msg("saf", "ev", "xEventGroupSetBits(MANUAL_INHIBIT)")
    y_lat = q.msg("saf", "saf", "latência = NowUs − timestamp → máx (0x82)")
    s.line(150, q.y - 6, 900, q.y - 6, dash="6,4", sw=1)
    s.text(156, q.y + 8, "[Δt < 100 ms] ignora (bounce)", size=9.5, italic=True)
    q.fragment(150, fy, 750, q.y + 18 - fy, "alt", "[Δt ≥ 100 ms]")
    q.y += 30
    q.act("saf", y_saf - 6, y_lat + 16)
    q.bracket(975, y0, y_lat + 12, "RT4:\nD = 5 ms")

    y = q.y + 2
    s.label(560, y, "··· próxima liberação de 5 ms ···", size=9.5, italic=True, color=MUTED)
    q.y = y + 26
    y_c = q.msg("ctl", "ev", "xEventGroupGetBits → force_failsafe")
    q.msg("ctl", "ctl", "limite := 0 %")
    y_c2 = q.msg("ctl", "mb", "xQueueOverwrite(0 %)", async_=True)
    q.act("ctl", y_c - 8, y_c2 + 6)
    y = q.y + 2
    s.label(560, y, "··· próxima liberação de 10 ms ···", size=9.5, italic=True, color=MUTED)
    q.y = y + 26
    y_t = q.msg("tx", "mb", "xQueuePeek")
    y_t2 = q.msg("tx", "pl", "TSC1 override, limite 0 %", async_=True)
    q.act("tx", y_t - 8, y_t2 + 6)
    q.bracket(1060, y0, y_t2, "B1 → TSC1\n0 % em\n≤ 18,2 ms")
    s.text(24, 592, "O bus-off segue o mesmo caminho: FDCAN1_IT1 → set CAN_BUS_OFF (FromISR) + "
           "xTaskNotifyFromISR(CAN_ERROR) → tSafety.", size=9, color=MUTED, italic=True)
    return s


DIAGRAMS = {
    "01_req": req, "02_bdd": bdd, "03_ibd": ibd, "04_stm_tTractionCtrl": stm_ctrl,
    "05_stm_tSafety": stm_safety, "06_stm_tHilRx": stm_hilrx,
    "07_sd_cadeia_principal": seq_main, "08_sd_evento_B1": seq_b1,
}


def main() -> None:
    OUT.mkdir(exist_ok=True)
    for name, fn in DIAGRAMS.items():
        (OUT / f"{name}.svg").write_text(fn().svg(), encoding="utf-8")
        print(f"modelo/svg/{name}.svg")


if __name__ == "__main__":
    main()
