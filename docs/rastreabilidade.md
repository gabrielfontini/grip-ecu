# Rastreabilidade — requisito → modelo → código → ensaio → medição (M3)

Numeração igual à do enunciado (R1–R11, seção 4) e da proposta M0 (RT1–RT5,
F1–F9). Código: caminhos relativos a `firmware/traction_ecu/Core/`; "função"
indica onde o requisito é atendido. Modelo: diagramas em `modelo/svg/`
(gerados por `modelo/diagramas.py`). Ensaios: pastas `ensaios/<data>_<nome>/`
gravadas por `planta/run_ensaio.py`, com `medicoes.md` gerado por
`analise/medicoes.py`. O ensaio de carga é `ensaios/2026-11-29_e8_carga`
(chamado E8 abaixo).

## Requisitos temporais da proposta (RT)

| ID | Requisito (T / D) | Modelo | Código | Verificação | Medição | Status |
|---|---|---|---|---|---|---|
| RT1 | tratar quadro CAN de roda (Tmín 2,5 / D 2,5 ms, firm) | 01_req RT1; 07_sd (ISR FDCAN → fila → tCanRx) | `Src/can_driver.c` · `HAL_FDCAN_RxFifo0Callback`; `Src/traction_ecu.c` · `CanRxTask` | E8 (carga + cangen 500 quadros/s pelo filtro), E5 (rajada) | R da tCanRx desde o timestamp da ISR (0x85) ≤ 2,5 ms; perdas na fila = 0 (0x82) | atendido |
| RT2 | calcular slip e limite de torque (T = D = 5 ms, hard) | 01_req RT2; 04_stm_tTractionCtrl | `ControlTask`, `EstimatorTask`; `Src/traction_control.c` · `TractionControl_Step` | E2 (degrau de μ), E8 | R da tTractionCtrl desde o tick (0x85); prazos de 5 ms perdidos = 0 (0x83); PB5 no osciloscópio | atendido |
| RT3 | enviar TSC1 (T = D = 10 ms, hard) | 01_req RT3; 07_sd | `CanTxTask` → `CanDriver_Send` (gatekeeper) | E8 (planta conta atrasos > 15 ms e ausências > 100 ms); E9 (perda proposital) | maior intervalo entre TSC1 na planta (`summary.json`); R da tCanTx | atendido |
| RT4 | B1 ou bus-off → torque seguro (Tmín 20 / D 5 ms, hard) | 01_req RT4; 05_stm_tSafety; 08_sd_evento_B1 | `BSP_PB_Callback` (EXTI, `xTaskNotifyFromISR`); `SafetyTask`; `CanDriver_ServiceBusOff` | E8 com B1 (~10 acionamentos), E7 (M2), E4 (bus-off) | latência ISR B1 → tSafety (0x82 `button_latency_us_max`); bordas × aceitos (0x85); `bus_off_recoveries` (0x83) | atendido |
| RT5 | roda sem dados > 50 ms → torque 0 % (T = D = 20 ms, hard) | 01_req RT5; 05_stm_tSafety | `SafetyTask` (`ECU_EVT_SENSOR_STALE`); `ControlTask` (`data_valid`) | E3 (planta para HRW/EEC1/EBC2 por 0,5 s a cada 5 s) | tempo do último HRW até o primeiro TSC1 com limite 0 %, medido na planta (`summary.json` → `faults`), critério ≤ 50 + 20 + 10 ms | atendido |

## Requisitos funcionais (F) e contrato MoSCoW

| ID | MoSCoW | Requisito | Modelo | Código | Verificação | Status |
|---|---|---|---|---|---|---|
| F1 | Must | ler HRW/EEC1 (e EBC2 como reserva) pelo FDCAN | 02_bdd CanDriver/J1939Codec; 03_ibd | `Src/j1939_codec.c` · `J1939_DecodeHrw`, `J1939_DecodeEec1`, `J1939_DecodeEbc2`; filtros em `CanDriver_Init` | `tests/test_firmware.c`; E1/E2/E8 (`candump.log`) | atendido |
| F2 | Must | limitar torque por slip (entra 12 %, sai 8 %, retenção 150 ms) | 04_stm_tTractionCtrl | `TractionControl_Step`; `tmSlipHold` | E2 e E8: `medicoes.md` → intervenções, menor duração ≥ 150 ms, reação slip ≥ 12 % → limite | atendido |
| F3 | Must | enviar TSC1 | 07_sd | `J1939_EncodeTsc1`, `CanTxTask` | E8: 30 000 TSC1 em 300 s, 0 atrasados | atendido |
| F4 | Must | fail-safe → torque 0 % (dado vencido, bus-off, B1, falha fatal) | 05_stm_tSafety | `SafetyTask`, `ControlTask` (`force_failsafe`), `TractionEcu_Panic` | E3, E4, E8 (B1) | atendido |
| F5 | Must | planta Python própria (SI, fonte, flag, falha física) | 02_bdd PlantaVeicular | `planta/backend/dynamics.py`, `planta/PARAMETROS.md` | `make plant-test`; superaquecimento no E8/E9 | atendido |
| F6 | Should | diagnóstico pela VCP (WCET, jitter, pilhas, CPU) | 03_ibd (0x82–0x86, 0x89) | `DiagnosticsTask`, `Src/ecu_diag.c` | todos os ensaios (`ecu.jsonl`) | atendido |
| F7 | Should | painel slip × torque e CSV dos ensaios | — | `planta/web/`, `planta/run_ensaio.py` | `plant.csv` de cada ensaio, vídeo | atendido |
| F8 | Could | cenários split-μ e perfis de veículo | — | `planta/backend/dynamics.py` (`SCENARIOS`, `PROFILES`) | E8 (split μ) | atendido |
| F9 | Could | traçamento com SystemView | — | — | substituído por hooks de trace + DWT (`ecu_diag.c`) e osciloscópio | não feito |

Won't (proposta): veículo real, ABS/ESC, CAN FD, address claim e transport
protocol J1939 — nada disso foi implementado. Mudanças de hardware e de
análise em `docs/mudancas.md`; nenhuma mudança de escopo (Must/Should) depois
do M1.

## Piso técnico do enunciado (R1–R11)

| ID | Requisito | Modelo | Código (arquivo · função) | Verificação (ensaio / evidência) | Medição | Status |
|---|---|---|---|---|---|---|
| R1 | ≥ 4 tarefas de aplicação; prioridades DM ou desvio justificado | 02_bdd FirmwareECU; 03_ibd | `Src/traction_ecu.c` · `TractionEcu_Create` (`PRIO_*`): tCanRx, tSafety, tEstimator, tTractionCtrl, tCanTx, tDiagnostics + tHilRx/tHilCtrl/tHilTx | `analise/tarefas.md` (DM e desempates) | — | atendido |
| R2 | periódicas com `vTaskDelayUntil`; jitter de ativação medido | 04_stm (laço periódico); 06_stm_tHilRx | `EstimatorTask`, `ControlTask`, `CanTxTask`, `HilRxTask` (M3), `HilControlTask`, `DiagnosticsTask`; `Src/ecu_diag.c` · `EcuDiag_RecordRelease` | E8 | J por tarefa (0x83, TIM2) e jitter do período de PB5 no osciloscópio (`osciloscopio.json`) | atendido |
| R3 | evento esporádico de ISR de hardware, ISR curta, FromISR | 08_sd_evento_B1; 05_stm_tSafety | `BSP_PB_Callback` → `xTaskNotifyFromISR` → `SafetyTask`; ISR medida em `Src/stm32g4xx_it.c` · `EXTI15_10_IRQHandler` | E8 (B1 apertado durante a carga); E7 do M2 | latência ISR → resposta (0x82), R da tSafety (0x85), C da ISR EXTI (0x89) | atendido |
| R4 | semáforo, event group ou notificação, justificados | 07_sd, 08_sd | notificações (B1, erro FDCAN, TX FDCAN e UART completos); event group `ecu.events` | justificativa em `analise/tarefas.md` e no relatório §IV | — | atendido |
| R5 | fila/stream/mailbox dimensionados + contador de perdas | 02_bdd; 07_sd | `can_rx_queue` (32), anel de RX do HIL (512 B, `HilUart_Read`), `hil_plant_queue` (4), `hil_tx_queue` (8), mailboxes `xQueueOverwrite`; contadores em `CanDriverStats`, `hil_message_losses`, `rx_dropped_bytes` | E5 (rajada CAN), E8 (cangen), E6 (lixo na VCP) | `can_rx_losses`, `hil_message_losses`, `hil_uart_dropped_bytes` (0x82) | atendido |
| R6 | mutex com herança ou gatekeeper; B na RTA | 07_sd | `state_mutex` (`state_lock`/`state_unlock`); gatekeepers `CanTxTask`, `HilTxTask` | RTA do E8 (`rta_m3.fods`, planilha oficial) | maior seção crítica do `state_mutex` por tarefa (0x86) = B; desde o M3 nenhum trecho com o escalonador suspenso (0x85 = 0) | atendido |
| R7 | temporizador de software com função clara | 04_stm_tTractionCtrl (retenção) | `tmSlipHold` one-shot 150 ms · `SlipHoldTimerCallback` | E2/E8: menor intervenção ≥ 150 ms (`medicoes.md`) | duração das intervenções no CSV | atendido |
| R8 | alocação estática ou heap_x justificado; margem de pilha | 02_bdd (heap_4 16 KiB) | `Inc/FreeRTOSConfig.h` (`configTOTAL_HEAP_SIZE`, `configCHECK_FOR_STACK_OVERFLOW 2`); `DiagnosticsTask` · `uxTaskGetStackHighWaterMark` | E8 | high-water mark de todas as pilhas e heap livre mínimo (0x82), `analise/filas_e_memoria.md` | atendido |
| R9 | driver próprio (.h, timeout, sem espera ocupada, IRQ) + teste | 02_bdd CanDriver | `Inc/can_driver.h`, `Src/can_driver.c`: filtros, ISR RX → fila, `CanDriver_Send` (notificação + timeout), erros por IRQ, `CanDriver_ServiceBusOff` | `firmware/can_smoke_test` + `tools/can_smoke_check.py` (camada física); E4 (bus-off); E5 (rajada) | `can_tx_timeouts`, `bus_off_events/recoveries`, TEC/REC (0x83) | atendido |
| R10 | WCET medido; run-time stats; hooks de pilha e malloc | 03_ibd (trace) | DWT + `traceTASK_SWITCHED_IN/OUT` (`Src/ecu_diag.c`); ISRs por DWT (`EcuDiag_IsrExit`, M3); run-time stats `build_runtime_payload`; hooks em `Src/app_freertos.c` → `TractionEcu_Panic` | E8 (-O0) e E8 -O2; osciloscópio PB10/PB5/PA8 | C máx, médio e n por tarefa (0x85/0x86); C das ISRs (0x89); larguras no osciloscópio | atendido |
| R11 | RTA com bloqueio × R medido | — | `analise/rta.py`, `analise/medicoes.py`, `analise/planilha_oficial.py` | E8: `rta_m3.fods`, `planilha_rta_oficial.xlsx/.pdf` | R analítico ≤ D e R medido ≤ R analítico para todas as tarefas | atendido |

## Requisitos da planta virtual (enunciado, seção 2.2)

| Exigência | Implementação | Evidência |
|---|---|---|
| modelo dinâmico próprio | `planta/backend/dynamics.py` (quatro rodas, slip, transferência de carga, arrasto, pneu térmico) | `make plant-test` |
| parâmetros SI com fonte | `planta/PARAMETROS.md` | — |
| ≥ 1 evento esporádico (flag) | `FLAG_LOW_MU_EVENT`: placa de baixo μ (`--slip-every`) | `plant_flags` no CSV |
| condição de falha física | `FLAG_TYRE_OVERHEAT`: banda > 140 °C reduz μ em 30 % até 110 °C | E8 (tabela de superaquecimentos), E9 |
| degrada quando o firmware perde prazo | sem TSC1 por > 100 ms a planta aplica a demanda sem limite (`FLAG_ECU_TIMEOUT`); atrasos > 15 ms são contados | E9 (`make firmware TEST=overrun`) |
| periféricos reais da placa | FDCAN1 + transceiver, B1/EXTI, TIM2, DWT, LPUART1, GPIO de trace | README (pinagem) |
| CSV dos ensaios | `plant.csv` de cada pasta de ensaio | `ensaios/` |

## Critérios de fail-safe implementados

- HRW e EBC2 ausentes por mais de 50 ms: `ECU_EVT_SENSOR_STALE` e torque 0 % (E3).
- bus-off: torque 0 % até o controlador voltar a error-active; religa após 100 ms (E4).
- B1: alterna a inibição manual de forma adiada, com debounce de 100 ms (E8/E7).
- timeout de TX CAN/UART: contado, sem espera ocupada.
- falha de alocação ou estouro de pilha: IRQs desabilitadas, LED aceso, laço fatal.

O firmware é uma ECU acadêmica para planta virtual/HIL e não deve ser
apresentado como validado em veículo real.
