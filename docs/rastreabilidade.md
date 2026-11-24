# Rastreabilidade — piso técnico R1–R11 do enunciado

Numeração idêntica à tabela da seção 4 do enunciado. Caminhos relativos a
`firmware/traction_ecu/Core/`. "Pendente" = evidência que só existe depois do
ensaio na placa.

| ID | Requisito do enunciado | Implementação (arquivo · função) | Evidência / como medir | Situação |
|---|---|---|---|---|
| R1 | ≥ 4 tarefas de aplicação (sem contar as HIL), prioridades por RMS/DM ou desvio justificado | `Src/traction_ecu.c` · `TractionEcu_Create`: tCanRx, tSafety, tEstimator, tTractionCtrl, tCanTx, tDiagnostics (+ tHilRx/tHilCtrl/tHilTx). Prioridades `PRIO_*` | `analise/tarefas.md` (T, D, prioridade DM e justificativa dos empates) | implementado |
| R2 | periódicas com `vTaskDelayUntil`; jitter de ativação medido | `EstimatorTask`, `ControlTask`, `CanTxTask`, `HilControlTask`, `DiagnosticsTask` · `vTaskDelayUntil`; `Src/ecu_diag.c` · `EcuDiag_RecordRelease` (TIM2, µs) | mensagem HIL 0x83 `release_jitter_us[]`, painel "ECU · temporização"; tabela J em `ensaios/*/medicoes.md` e no M2 §3.1 | M2: medido |
| R3 | evento esporádico de ISR de hardware da placa, ISR curta, trabalho adiado (FromISR) | `BSP_PB_Callback` (B1/PC13 EXTI) → `xTaskNotifyFromISR` → `SafetyTask` (debounce, inibição) | latência botão→resposta `button_latency_us_max` (0x82), R da tSafety a partir da ISR e bordas × aceitos (0x85) | M2: medido no E8 |
| R4 | semáforo, event group ou notificação, com justificativa | notificações: B1, erro FDCAN, TX FDCAN completo (`CanDriver_Send`), TX UART completo (`HilUart_Send`); event group `ecu.events` (estado do sistema) | justificativa em `analise/tarefas.md` | implementado |
| R5 | fila/stream/mailbox dimensionados + contador de perdas | `can_rx_queue` (32), `hil_rx_stream` (256 B), `hil_plant_queue` (4), `hil_tx_queue` (8), mailboxes `xQueueOverwrite`; contadores `rx_queue_overruns`, `rx_hardware_losses`, `hil_message_losses`, `rx_dropped_bytes` | cálculo em `analise/filas_e_memoria.md`; contadores em 0x82 | pendente: ensaio de rajada |
| R6 | mutex com herança de prioridade ou gatekeeper; B na RTA | `state_mutex` (mutex FreeRTOS, herança); gatekeepers `tCanTx` (única tarefa que transmite CAN) e `tHilTx` (única que transmite UART) | `state_lock`/`state_unlock` medem espera e seção crítica por tarefa (0x86); scheduler suspenso (0x85); B entra na RTA de `analise/medicoes.py` | M2: medido |
| R7 | temporizador de software com função clara | `tmSlipHold` one-shot 150 ms · `SlipHoldTimerCallback` (retenção mínima da intervenção) | captura slip × torque no painel/CSV | implementado |
| R8 | alocação estática ou heap_x justificado; margem de pilha | `heap_4` 16 KiB (`FreeRTOSConfig.h`); `DiagnosticsTask` · `uxTaskGetStackHighWaterMark` de todas as tarefas, `xPortGetMinimumEverFreeHeapSize` | `analise/filas_e_memoria.md`; 0x82 `stack_high_water[]`, `minimum_free_heap_bytes` | pendente: valores medidos |
| R9 | driver próprio (interface .h, bloqueio com timeout, sem espera ocupada, IRQ/DMA) + teste | `Inc/can_driver.h`, `Src/can_driver.c`: filtros, ISR RX → fila, `CanDriver_Send` bloqueia por notificação com timeout, erros por IRQ, recuperação de bus-off | bancada: `firmware/can_smoke_test` + `tools/can_smoke_check.py` valida a camada física; ensaios 4–5 de `ensaios/README.md` validam o driver | pendente: ensaio do driver |
| R10 | WCET medido (DWT ou GPIO + analisador); run-time stats ou CLI; hooks de estouro de pilha e malloc | DWT + hooks `traceTASK_SWITCHED_IN/OUT` em `ecu_diag.c` (C sem preempção, 0x85); hook de tick (R desde a liberação); GPIO PB10/PB5/PA8; run-time stats `build_runtime_payload` (0x84); hooks em `Src/app_freertos.c` → `TractionEcu_Panic` | tabela de C/R com método e nº de amostras (0x86) em `ensaios/*/medicoes.md` e M2 §3 | M2: medido; ISRs no M3 |
| R11 | RTA com bloqueio, confrontada com R medido | `analise/rta_preliminar.md` | `analise/medicoes.py` refaz a RTA com C e B medidos (`ensaios/*/rta_m2.fods`) e confronta com o R medido (0x85) | M2: preliminar; final no M3 |

## Além do piso

| Item | Onde |
|---|---|
| FDCAN clássico 500 kbit/s, subconjunto SAE J1939 (HRW, EBC2, EEC1, TSC1) | `Src/can_driver.c`, `Src/j1939_codec.c` |
| Recuperação de bus-off com espera de 100 ms | `CanDriver_ServiceBusOff`, chamada por `SafetyTask` |
| Latência fim a fim (ISR do HRW → fim do controle) e contagem de prazos perdidos do controle | `ControlTask`, mensagem 0x83 |
| Planta com flag esporádico, falha física e monitor de prazo do TSC1 | `planta/backend/dynamics.py`, `planta/backend/engine.py` |

## Requisitos da planta virtual (seção 2.2)

| Exigência | Implementação |
|---|---|
| modelo dinâmico próprio | `planta/backend/dynamics.py` (quatro rodas, slip, transferência de carga, arrasto, modelo térmico do pneu) |
| parâmetros SI com fonte | `planta/PARAMETROS.md` |
| ≥ 1 evento esporádico (flag) | `FLAG_LOW_MU_EVENT`: placa de baixo μ (botão/espaço no painel e cenário *Ice patch*) |
| condição de falha física | `FLAG_TYRE_OVERHEAT`: banda de rodagem > 140 °C reduz μ em 30 % até esfriar a 110 °C |
| a planta degrada quando o firmware perde prazo | sem TSC1 por > 100 ms a planta aplica a demanda sem limite → patinação → superaquecimento (`FLAG_ECU_TIMEOUT`); atrasos > 15 ms são contados |
| periféricos reais da placa | FDCAN1 + transceiver, B1/EXTI, TIM2, DWT, LPUART1 |
| CSV dos ensaios | `run_dashboard.py --csv ../ensaios/<nome>.csv` |

## Critérios de fail-safe implementados

- HRW e EBC2 ausentes por mais de 50 ms: `ECU_EVT_SENSOR_STALE` e torque 0 %.
- bus-off: torque 0 % até o controlador voltar a error-active (religa após 100 ms).
- B1: alterna inibição manual de forma adiada e com debounce de 100 ms.
- timeout de TX CAN/UART: contabilizado, sem espera ocupada.
- falha de alocação ou estouro de pilha: IRQs desabilitadas, LED aceso, laço fatal.

O firmware é uma ECU acadêmica para planta virtual/HIL e não deve ser
apresentado como validado em veículo real.
