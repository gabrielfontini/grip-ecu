# Material de estudo: o projeto inteiro, peça por peça

Este material serve para eu conseguir explicar **o quê**, **por quê** e
**onde está no código** cada parte do projeto. A arguição vale o fator F, que
multiplica a nota inteira. O F só fica em 1,0 se eu explicar com segurança as
decisões e o código.

Como ler: cada seção diz o que é, como usei no projeto, por que escolhi assim
e onde está. Os caminhos de firmware são relativos a
`firmware/traction_ecu/Core/` (ex.: `Src/traction_ecu.c:384`). O mapa
completo "pergunta → arquivo:linha" está em `docs/m3/apresentacao.md`. As
respostas prontas da arguição estão em `docs/m3/arguicao.md`.

---

## 0. O projeto em 1 minuto (decorar)

> "É uma ECU de controle de tração numa NUCLEO-G431RB com FreeRTOS. Uma
> planta veicular em Python roda no PC e manda as velocidades das rodas e o
> estado do motor pelo barramento CAN real, em J1939 a 500 kbit/s, pelo meu
> adaptador C3CAN. A ECU calcula o escorregamento (slip) da roda motriz a cada
> 5 ms. Se passar de 12 %, ela corta o torque mandando um TSC1 a cada 10 ms, e
> só solta abaixo de 8 %, com uma retenção mínima de 150 ms. Se o dado de roda
> sumir, se o barramento cair em bus-off ou se eu apertar o B1, o torque vai a
> 0 %. São 9 tarefas com prioridade por Deadline Monotonic. Medi o C de cada
> tarefa e de cada ISR na própria placa com o DWT, fiz a RTA com bloqueio, e em
> 300 s de carga máxima não perdi nenhum prazo: R medido ≤ R analítico ≤ D em
> todas as tarefas. Também perdi um prazo de propósito (E9) para mostrar a
> planta degradando."

---

## 1. Visão geral: o que tem na bancada

```text
PC (Linux)                                         NUCLEO-G431RB (STM32G431, Cortex-M4F 170 MHz)
 planta Python 100 Hz ── SocketCAN can0            FreeRTOS, 9 tarefas
   │                         │                         │
   │                    slcand (SLCAN)                 │
   │                         │ USB                     │
   │                   C3CAN (ESP32-C3, TWAI)          │
   │                         │                         │
   │                  SN65HVD251 ══ CAN 500k ══ SN65HVD251 ── FDCAN1 (PA11/PA12)
   │                                                   │
   └──── /dev/ttyACM (VCP do ST-LINK) ═ USB ═ ST-LINK ─┴── LPUART1 (PA2/PA3), 230 400 bit/s
                                                       B1 (PC13), LED LD2 (PA5)
                                                       PB10 / PB5 / PA8 → osciloscópio
```

- **Caminho principal (o que conta):** planta → CAN → ECU → CAN → planta.
  Rodas (HRW), motor (EEC1) e reserva (EBC2) chegam pelo CAN, e o comando
  (TSC1) sai pelo CAN.
- **Canal de supervisão (HIL):** pela VCP. A planta manda atrito, flags e
  heartbeat (0x01), e a ECU manda o comando espelhado (0x81) e o diagnóstico
  medido (0x82–0x86, 0x89). O enunciado chama isso de "executor HIL".
- **Por que a planta é virtual:** o enunciado permite planta virtual desde que
  ela tenha modelo dinâmico próprio, parâmetros SI com fonte, evento
  esporádico, falha física e degradação quando o firmware perde prazo. Tudo
  isso está em `planta/backend/dynamics.py` e `planta/backend/engine.py`.
- **Periféricos reais da placa:** FDCAN1 + transceiver, B1 por EXTI, TIM2,
  DWT, LPUART1 e GPIOs de trace.

---

## 2. Hardware

### 2.1 NUCLEO-G431RB e relógio

- STM32G431RB: Cortex-M4 com FPU, 170 MHz, 128 KiB de flash, 32 KiB de SRAM.
- Relógio: HSE de 24 MHz → PLL (M = 6, N = 85, R = 2) → 170 MHz
  (`Src/main.c:202`). 24/6 × 85/2 = 170.
- **TIM6** é a base de tempo da HAL (`HAL_Delay`, timeouts da HAL). O
  **SysTick** fica para o FreeRTOS. O CubeMX pede isso porque o FreeRTOS usa o
  SysTick como tick, e a HAL não pode depender dele.
- **TIM2** é um contador livre de 32 bits a 1 MHz (prescaler 169 →
  170 MHz/170, `Src/main.c:288`). Ele dá timestamps em µs, mede jitter e R e
  serve de base para as run-time stats.
- **DWT->CYCCNT** conta ciclos de CPU (1 ciclo = 5,9 ns). Mede o C das
  tarefas e das ISRs (`Src/ecu_diag.c:28`).

### 2.2 Camada física CAN

- **CAN diferencial:** dois fios, CANH e CANL. **Recessivo** (bit 1): os dois
  em ~2,5 V, diferença ~0. **Dominante** (bit 0): CANH ~3,5 V e CANL ~1,5 V,
  diferença ~2 V. Se qualquer nó mandar dominante, o barramento fica
  dominante. É assim que a arbitragem funciona: ID menor vence.
- **Medido no E0 (osciloscópio):** dominante CANH 3,71 V / CANL 1,38 V
  (diferencial 2,34 V), recessivo 2,43/2,44 V, bit de 2,0 µs = 500 kbit/s
  (`ensaios/2026-11-29_e0_camada_fisica/osciloscopio.json`).
- **Terminação de 120 Ω em cada ponta.** Sem tudo ligado, CANH–CANL deve dar
  ~60 Ω (dois de 120 Ω em paralelo). Ela casa a impedância do par trançado e
  evita reflexão.
- **Transceiver SN65HVD251 (VP251), a 5 V, nos dois nós.** Ele converte TX/RX
  lógico (pino D/R) em CANH/CANL.
  - D (entrada TX) aceita 3,3 V direto (VIH ≥ 2 V, nível TTL).
  - R (saída RX) sai a 5 V → **divisor 1 kΩ/2 kΩ** → 3,33 V no pino de RX,
    porque nem o STM32 nem o ESP32-C3 aguentam 5 V com segurança.
  - Rs (pino 8) no GND = modo de alta velocidade.
- **Ligação:** PA12 = FDCAN1_TX → D; R → divisor → PA11 = FDCAN1_RX. GND comum.
  O diagrama está no `README.md`.

### 2.3 Bit timing do FDCAN (pergunta clássica)

- Clock do FDCAN = 170 MHz, prescaler 10 → time quantum (tq) = 1/17 MHz.
- Bit = 1 (sync) + TSEG1 27 + TSEG2 6 = **34 tq** → 17 MHz / 34 = **500 kbit/s**.
- Ponto de amostragem = (1 + 27)/34 = **82,4 %** (CAN automotivo usa ~75–87,5 %).
- SJW = 4 tq: quanto o controlador pode ressincronizar.
- Onde: `Src/main.c:248` (`NominalPrescaler`, `NominalTimeSeg1/2`, `NominalSyncJumpWidth`).

### 2.4 C3CAN (o adaptador do PC)

- É um projeto meu, separado: ESP32-C3 com USB nativo + controlador TWAI (o
  CAN do ESP) + transceiver. Fala **SLCAN/LAWICEL** (protocolo de texto pela
  serial), e o Linux transforma isso em interface **SocketCAN** `can0` com o
  `slcand`. Aí `candump`, `cansend` e `cangen` (can-utils) e o Python
  (`python-can`) usam `can0` como uma placa CAN qualquer.
- `tools/c3can_up.sh` sobe o `can0` a 500 kbit/s (`-s6`). Ele também para o
  serviço `esp-tin@`, que abre o adaptador a 250 kbit/s (uma regra udev minha
  de outro projeto). Isso já me fez perder tempo: ver Problemas.
- Ele entra só como ferramenta de bancada; o firmware dele não conta nos
  requisitos.
- Desde 29/11 o TWAI usa TX no GPIO7 e RX no GPIO10, porque o GPIO4/GPIO6
  queimaram.

### 2.5 VCP / LPUART1

- O ST-LINK da NUCLEO expõe uma porta serial virtual (VCP) pela USB, ligada à
  LPUART1 (PA2/PA3). No Linux ela aparece como `/dev/ttyACM*`.
- Uso **230 400 bit/s 8N1**, e cada byte leva 10 bits / 230 400 = **43,4 µs**.
  O CubeMX gera 115 200, e `HilUart_Start()` reabre no baud certo
  (`Src/hil_uart_driver.c:64`, `Inc/hil_uart_driver.h:14`).

### 2.6 B1, LED e pinos de trace

| Pino | Função | Onde |
|---|---|---|
| PC13 (B1) | evento esporádico de hardware → EXTI15_10 | `Src/stm32g4xx_it.c:196`, `Src/traction_ecu.c:1142` |
| PA5 (LD2) | apagado normal, pisca na intervenção, aceso em falha | `update_led`, `Src/traction_ecu.c:864` |
| PB10 TRACE_ISR | alto durante o callback de RX do FDCAN | `Src/can_driver.c:210` e `:248` |
| PB5 TRACE_CTRL | alto durante o job da tTractionCtrl | `Src/traction_ecu.c:491` e `:559` |
| PA8 TRACE_E2E | sobe na ISR quando chega HRW/EBC2, desce no fim do controle | `Src/can_driver.c:238`, `Src/traction_ecu.c:558` |

---

## 3. Protocolos

### 3.1 CAN (o que preciso saber)

- **Quadro de dados:** SOF, ID (11 bits padrão ou 29 bits estendido), RTR,
  DLC (0–8 bytes), dados, CRC-15, **ACK**, EOF. Bit stuffing: depois de 5 bits
  iguais entra um bit invertido. Um quadro estendido de 8 B tem ~130–160 bits,
  ~0,3 ms a 500 kbit/s.
- **ACK:** quem transmite manda o slot de ACK recessivo, e qualquer nó que
  recebeu certo põe dominante. Sem nenhum outro nó → **erro de ACK** → o
  transmissor retransmite sem parar e o contador de erro sobe.
- **Contadores de erro:** TEC (transmissão) e REC (recepção).
  - Error-active: TEC e REC < 128 (normal).
  - **Error-passive:** TEC ou REC ≥ 128 (o nó continua, mas sinaliza erro de
    forma "passiva").
  - **Bus-off:** TEC ≥ 256. O nó se desliga do barramento. Para voltar, o
    software tira o controlador do INIT, e o controlador precisa ver 128 ×
    11 bits recessivos.
- **Filtros de aceitação:** o hardware só entrega para a FIFO os IDs que
  passam no filtro. Descartar no hardware não custa CPU.

### 3.2 J1939 (a camada de aplicação sobre CAN)

- Usa ID de **29 bits**: prioridade (3 bits) | PGN (18 bits) | endereço de
  origem SA (8 bits).
- **PGN** (Parameter Group Number) identifica a mensagem. Se o byte PF
  (PDU Format) < 240 (PDU1), o byte seguinte é o **endereço de destino**. Se
  PF ≥ 240 (PDU2), ele faz parte do PGN (broadcast).
- Código: `J1939_BuildIdentifier` e `J1939_GetPgn` (`Src/j1939_codec.c:18` e `:37`).

| Mensagem | PGN | Período | Direção | Conteúdo usado | Decodificação |
|---|---|---|---|---|---|
| HRW (High Resolution Wheel Speed) | 65134 (0xFE6E) | 20 ms | planta → ECU | velocidades das rodas, 1/256 km/h | `J1939_DecodeHrw` `Src/j1939_codec.c:81` |
| EBC2 (Wheel Speed Information) | 65215 (0xFEBF) | 100 ms | planta → ECU | velocidade do eixo + relativas (reserva) | `J1939_DecodeEbc2` `:54` |
| EEC1 (Electronic Engine Controller 1) | 61444 (0xF004) | 20 ms | planta → ECU | demanda do motorista e torque (byte − 125 = %) | `J1939_DecodeEec1` `:109` |
| TSC1 (Torque/Speed Control 1) | 0 | 10 ms | ECU → planta | modo limite de torque (0xC3) + limite em % + 125 | `J1939_EncodeTsc1` `:127` |
| 0xFF20 (proprietária) | 65312 | 100 ms | ECU → planta | estado resumido do TC | `J1939_EncodeTractionStatus` `:151` |

- TSC1 vai com destino 0x00 (motor) e origem 0x21 (ECU de tração).
  `enable = false` → byte 0 = 0xC0 (override desabilitado). `enable = true` →
  0xC3 (limite de torque) e byte 3 = limite + 125.
- **Por que HRW e não só EBC2:** os campos relativos do EBC2 saturam em
  ±7,8 km/h, então ele não serve para slip alto. HRW é a fonte; EBC2 só
  alimenta o controle se o HRW estiver vencido (`Src/traction_ecu.c:408`).
- **Fora do escopo (Won't):** address claim e transport protocol.

### 3.3 Protocolo HIL (VCP)

- Quadro: `A5 5A | versão | tipo | tamanho | sequência | payload (0–64) | CRC-16`.
- **CRC-16/CCITT-FALSE:** polinômio 0x1021, início 0xFFFF. Cobre do byte de
  versão ao fim do payload. Ele detecta byte corrompido, e o parser descarta o
  quadro e ressincroniza no próximo `A5 5A`.
- Parser por máquina de estados, um byte por vez: `HilProtocol_ParseByte`
  (`Src/hil_protocol.c:42`). Erros de cabeçalho em `:73`, de CRC em `:118`.
- Mensagens (`Inc/hil_protocol.h`, `planta/PROTOCOLO_HIL.md`):

| Tipo | Direção | Conteúdo | Quando |
|---|---|---|---|
| 0x01 | PC → ECU | velocidades, demanda, torque, μ, flags, sequência | a cada 10 ms |
| 0x81 | ECU → PC | comando (limite, slip, flags) | a cada 10 ms (tHilCtrl) |
| 0x82 | ECU → PC | heap, perdas, timeouts, latência do B1, pilhas | rodízio de 1,2 s |
| 0x83 | ECU → PC | WCET, jitter, fim a fim, bus-off, TEC/REC, prazos perdidos | rodízio |
| 0x84 | ECU → PC | CPU por tarefa (run-time stats) | rodízio |
| 0x85 | ECU → PC | C máx/médio sem preempção, R máx, B1 bordas/aceitos | rodízio |
| 0x86 | ECU → PC | ativações, maior seção crítica do mutex, espera | rodízio |
| 0x89 | ECU → PC | C de cada ISR, contadores do parser, flags do build | rodízio |

0x87 e 0x88 ficaram reservadas para o extra do airbag (branch `extra-airbag`,
não entregue).

---

## 4. FreeRTOS: conceitos e como usei cada um

### 4.1 Configuração (`Inc/FreeRTOSConfig.h`)

| Macro | Valor | Por quê | Linha |
|---|---|---|---|
| `configUSE_PREEMPTION` | 1 | prioridade fixa preemptiva: a tarefa mais prioritária pronta roda na hora | 62 |
| `configUSE_TIME_SLICING` | 0 | não há tarefas de mesma prioridade; evita trocas a cada tick | 63 |
| `configTICK_RATE_HZ` | 1000 | tick de 1 ms, resolução para 5/10/20 ms | 69 |
| `configTOTAL_HEAP_SIZE` | 16384 | heap_4 de 16 KiB (tudo criado na inicialização) | 72 |
| `configUSE_MUTEXES` | 1 | `state_mutex` com herança de prioridade | 76 |
| `configUSE_MALLOC_FAILED_HOOK` | 1 | falha de alocação → estado seguro | 79 |
| `configTIMER_TASK_PRIORITY` | 2 | Tmr Svc soft (D = 20 ms) | 94 |
| `configLIBRARY_MAX_SYSCALL_INTERRUPT_PRIORITY` | 5 | ISRs com prioridade NVIC numérica ≥ 5 podem chamar `...FromISR` | 144 |
| `configCHECK_FOR_STACK_OVERFLOW` | 2 | confere o padrão no fim da pilha a cada troca de contexto | 169 |
| `configGENERATE_RUN_TIME_STATS` | 1 | CPU por tarefa com TIM2 a 1 MHz | 170 |
| `configUSE_TICK_HOOK` | 1 | carimba o instante de cada tick (R desde a liberação) | 183 |
| `traceTASK_SWITCHED_IN/OUT` | hooks | C sem preempção (DWT) | 186–187 |

### 4.2 Tarefa, prioridade, preempção

- **Tarefa:** função com laço infinito e pilha própria. Ela fica *bloqueada*
  esperando algo (tempo, fila, notificação) e não gasta CPU enquanto isso.
- **Preempção:** quando uma tarefa de prioridade maior fica pronta (tick,
  ISR), o escalonador troca na hora, pelo PendSV.
- No FreeRTOS, número **maior** = mais prioritário. Na NVIC do Cortex-M,
  número **menor** = mais prioritário (cuidado na hora de falar).
- As tarefas são criadas em `TractionEcu_Create` (`Src/traction_ecu.c:303`;
  `create_task` em `:338–346`). As prioridades são `PRIO_*` (`:71–79`).

### 4.3 `vTaskDelayUntil` × `vTaskDelay` (R2)

- `vTaskDelay(5)` espera 5 ms **a partir de agora**. Se o job demorou 1 ms,
  o período vira 6 ms, e o erro se acumula (deriva).
- `vTaskDelayUntil(&last, 5)` acorda no instante **absoluto** `last + 5`.
  Período exato, sem deriva. É o que o enunciado exige para periódicas.
- Usado em todas as periódicas: tEstimator `:455`, tTractionCtrl `:486`,
  tCanTx `:593`, tDiagnostics `:892`, tHilRx `:1013`, tHilCtrl `:1085`.
- **Jitter de liberação:** é o quanto o início real varia do período ideal.
  Medido em `EcuDiag_RecordRelease` (`Src/ecu_diag.c:142`, cálculo em `:169`).

### 4.4 Fila (queue)

- É uma cópia de dados FIFO entre produtor e consumidor, thread-safe. O
  consumidor bloqueia nela sem gastar CPU.
- **`can_rx_queue`, 32 × `EcuCanFrame`** (`Src/traction_ecu.c:20`, criada
  em `:308`): a ISR do FDCAN produz (`xQueueSendFromISR`) e a tCanRx consome
  (`xQueueReceive(..., portMAX_DELAY)`, `:390`).
  - **Por que 32:** HRW + EEC1 a 20 ms e EBC2 a 100 ms dão 110 quadros/s. O
    pior caso é uma rajada de 8 quadros em 20 ms com a tCanRx atrasada, ou um
    blackout pessimista de 50 ms / 2,5 ms + 2 = 22. Arredondei para 32
    (`analise/filas_e_memoria.md`).
  - **Contador de perdas:** `rx_queue_overruns` (`Src/can_driver.c:244`) e
    `rx_hardware_losses` (FIFO de HW). Os dois saem na 0x82. Ficaram em 0 no E5
    (1 000 quadros/s) e no E8.
- `hil_plant_queue` (4) e `hil_tx_queue` (8): quando lotam, descartam o mais
  antigo e contam a perda (`queue_hil_message`, `Src/traction_ecu.c:292`).

### 4.5 Mailbox (fila de 1 com `xQueueOverwrite`)

- `control_mailbox` e `hil_control_mailbox` (`:309–310`). A tTractionCtrl
  sobrescreve (`:556–557`), e a tCanTx/tHilCtrl só **espiam** (`xQueuePeek`).
- **Por quê:** o consumidor só quer o comando mais recente. O produtor nunca
  bloqueia, e um comando velho nunca fica na fila.

### 4.6 Mutex com herança de prioridade (R6)

- `state_mutex` (`:313`) protege `ecu.vehicle`, o estado do veículo
  compartilhado por tCanRx, tSafety, tEstimator, tTractionCtrl e tHilCtrl.
- Wrappers instrumentados: `state_lock` / `state_unlock` (`:261` / `:277`).
  Eles medem com o DWT quanto tempo esperou e quanto tempo segurou, com timeout
  de 1 ms (nunca bloqueia para sempre).
- **Inversão de prioridade:** a baixa (tHilCtrl, 4) segura o mutex, a alta
  (tTractionCtrl, 7) pede e bloqueia, e a média (tCanTx, 6) preempta a baixa.
  A alta acaba esperando a média, sem limite.
- **Herança:** enquanto a alta espera, a baixa herda a prioridade 7, a média
  não consegue preemptá-la, e o bloqueio fica limitado a **uma seção crítica**.
  Isso vira o termo **B** da RTA.
- **Por que mutex e não semáforo binário:** o semáforo binário não tem dono
  nem herança, então a inversão fica sem limite.
- As seções só copiam estruturas, e nada é transmitido com o mutex tomado. A
  maior seção medida foi 56,5 µs (tHilCtrl, E8).
- **Bloqueio "de passagem" (push-through):** a tHilRx não usa o mutex no
  caminho CAN, mas tem B = 56,5 µs na RTA. Se a tHilCtrl (4) herdar a
  prioridade 7, ela passa na frente da tHilRx (5). Por isso todo mundo acima
  do usuário de menor prioridade leva o B.

### 4.7 Event group

- `ecu.events` (`:314`), bits em `Inc/ecu_types.h:59–66`: CAN_ONLINE,
  HIL_ONLINE, TC_ACTIVE, SLIP_HOLD, MANUAL_INHIBIT, SENSOR_STALE, CAN_BUS_OFF
  e FATAL.
- **Por quê:** é o estado do sistema que várias tarefas leem
  (`xEventGroupGetBits`) sem precisar de fila. A ISR de bus-off liga um bit
  pela `xEventGroupSetBitsFromISR` (`Src/can_driver.c:283`).

### 4.8 Notificação de tarefa (R4)

- Cada tarefa tem um valor de 32 bits de notificação embutido no TCB. É mais
  leve e mais rápida que um semáforo, mas só tem **um receptor conhecido**.
- Usos:
  - B1 → tSafety: `xTaskNotifyFromISR(..., ECU_NOTIFY_BUTTON, eSetBits)`
    (`Src/traction_ecu.c:1150`).
  - Erro do FDCAN → tSafety: `ECU_NOTIFY_CAN_ERROR` (`Src/can_driver.c:289`).
    `eSetBits` serve para distinguir os dois eventos no mesmo valor.
  - TX do FDCAN completo → tCanTx: `vTaskNotifyGiveFromISR` (`Src/can_driver.c:259`).
  - TC da UART → tHilTx (`Src/hil_uart_driver.c:173`).
- A tSafety espera com `xTaskNotifyWait(..., 20 ms)` (`Src/traction_ecu.c:626`),
  ou seja, acorda pelo evento **ou** pelo timeout de supervisão de 20 ms.

### 4.9 Timer de software (R7)

- `tmSlipHold`, one-shot de 150 ms (`:315`). A tTractionCtrl faz
  `xTimerReset` toda vez que o slip ≥ 12 % (`:530`). Quando o timer vence, o
  callback `SlipHoldTimerCallback` (`:1136`) limpa `ECU_EVT_SLIP_HOLD`.
- **Função clara:** retenção mínima da intervenção, para o controle não ficar
  ligando e desligando (chattering).
- O callback roda na **tarefa Tmr Svc** (daemon, prioridade 2). Por isso ele
  entra na RTA como soft com D = 20 ms: atrasar só deixa a retenção um pouco
  mais longa, e mais retenção é o lado seguro.

### 4.10 ISR e FreeRTOS

- **Regra:** a ISR é curta. Ela carimba o tempo, copia o dado e acorda a
  tarefa. O trabalho pesado vai para a tarefa (trabalho adiado).
- Em ISR só se usa API `...FromISR`, que **nunca bloqueia**. Tomar um mutex
  em ISR é proibido, porque o mutex tem dono e herança, e a ISR não é tarefa.
- `portYIELD_FROM_ISR(higher_priority_woken)`: se a ISR acordou uma tarefa
  mais prioritária que a interrompida, a troca acontece logo na saída da ISR,
  e não só no próximo tick.
- **Prioridade NVIC:** as ISRs que chamam o kernel precisam ter prioridade
  numérica **≥ 5** (`configLIBRARY_MAX_SYSCALL_INTERRUPT_PRIORITY`). As seções
  críticas do kernel mascaram de 5 a 15. Uma ISR com prioridade 0–4 nunca
  seria mascarada e corromperia as listas do kernel.

| ISR | NVIC | Faz | Acorda | Linha |
|---|---:|---|---|---|
| EXTI15_10 (B1) | 5 | timestamp TIM2 + notificação | tSafety | `Src/stm32g4xx_it.c:196` → `Src/traction_ecu.c:1142` |
| FDCAN1_IT0 (RX) | 6 | esvazia a FIFO de HW (3), timestamp, PA8, fila | tCanRx | `Src/stm32g4xx_it.c:168` → `Src/can_driver.c:200` |
| FDCAN1_IT1 (erro) | 7 | lê PSR, marca bus-off, event group, notificação | tSafety | `Src/stm32g4xx_it.c:182` → `Src/can_driver.c:264` |
| LPUART1 | 7 | registradores: 1 byte → anel; próximo byte no TDR; TC → notificação | tHilTx | `Src/stm32g4xx_it.c:226` → `Src/hil_uart_driver.c:125` |
| TIM6 | 15 | tick da HAL | — | `Src/stm32g4xx_it.c:210` |

- **Por que B1 tem a maior prioridade (5):** é o evento de segurança, e a ISR
  dele é a mais curta (6 µs).

### 4.11 Memória (R8)

- **heap_4** com 16 KiB. Todas as tarefas, filas e objetos são criados uma
  vez na inicialização. O heap_4 junta blocos livres vizinhos (coalescência),
  mas aqui nem há free.
- **Heap livre mínimo medido: 5 000 B** (`xPortGetMinimumEverFreeHeapSize`, 0x82).
- **Pilhas:** 192 ou 256 palavras. O high-water mark é lido pela
  tDiagnostics (`uxTaskGetStackHighWaterMark`, `Src/traction_ecu.c:904`). O
  maior uso foi 55,2 % (tCanTx).
- **Hooks:** `vApplicationMallocFailedHook` e `vApplicationStackOverflowHook`
  (`Src/app_freertos.c:62` e `:77`) chamam `TractionEcu_Panic`
  (`Src/traction_ecu.c:1156`): desabilita IRQs, acende o LED e fica em laço.
  Sem IRQs, o FDCAN para de mandar TSC1, e a planta, depois de 100 ms sem
  TSC1, cai no modo sem limite. Na bancada, o "estado seguro" é parar de
  comandar.
- Buffers grandes da tDiagnostics são `static` (vão para o .bss), para não
  inflar a pilha de 256 palavras.

### 4.12 Gatekeeper

- Uma única tarefa é dona de um periférico. As outras mandam pedidos por fila
  ou mailbox.
  - **tCanTx** é a única que transmite no FDCAN.
  - **tHilTx** é a única que transmite na UART.
- Assim não precisa de mutex no periférico, e o tempo de espera do hardware
  (autossuspensão S) fica numa tarefa só.

### 4.13 tBootstrap

- É criada pelo CubeMX (`Src/main.c:368`). Ela roda depois que o escalonador
  sobe, chama `TractionEcu_Start` (inicia a UART e o FDCAN, que precisam do
  kernel rodando para notificar) e se apaga (`vTaskDelete(NULL)`). Não é uma
  tarefa nominal e não entra na RTA.
- Ordem no `main`: `MX_*_Init` → `osKernelInitialize` → `TractionEcu_Create`
  (`Src/main.c:137`) → `BSP_PB_Init` (B1 em EXTI) → `BSP_COM_Init` →
  `osKernelStart`.

---

## 5. As 9 tarefas, uma por uma

Todas estão em `Src/traction_ecu.c`. Cada job começa com `EcuDiag_Begin` e
termina com `EcuDiag_RecordExecution`, que medem C e R.

### tCanRx — prio 10, esporádica, Tmin = D = 2,5 ms (firm) — `:384`

1. Bloqueia na `can_rx_queue` (`:390`).
2. Usa como instante de liberação o timestamp que a ISR gravou (`:394`). Assim
   o R conta desde a chegada do quadro.
3. Tenta HRW, depois EBC2; se não for nenhum dos dois, tenta EEC1.
4. Sob o mutex: grava as velocidades, a idade (`last_wheel_tick`) e o
   timestamp para o fim a fim. EBC2 só entra se o HRW estiver vencido (`:410–413`).
5. **Por que prioridade máxima:** o menor prazo (DM). Se ela atrasa, a fila
   enche e os dados envelhecem.

### tSafety — prio 9, notificação ou timeout de 20 ms, D = 5 ms (hard) — `:619`

1. `xTaskNotifyWait(..., 20 ms)`.
2. B1: debounce de 100 ms (`:635`). Alterna `MANUAL_INHIBIT` e mede a
   latência ISR → aqui (`button_latency_us_max`).
3. Sob o mutex: dado de roda vencido (> 50 ms) → `SENSOR_STALE` (`:687`).
   Motor vencido (> 100 ms) e HIL vencido (> 100 ms) também são conferidos.
4. `CanDriver_ServiceBusOff(100 ms)` (`:683`): religa o FDCAN depois de
   100 ms fora do barramento.
5. **Por que acima do controle com o mesmo D:** ver §9.1 (desempate por
   consequência) e `docs/m3/arguicao.md`, pergunta 1.

### tEstimator — prio 8, periódica 5 ms (firm) — `:448`

- Filtro passa-baixa de 1ª ordem: `est += 0,35 × (raw − est)` (`:462`) nas
  duas velocidades. Copia demanda, torque, μ e flags. Tudo sob o mutex.
- **Por que acima do controle:** precedência. As duas liberam no mesmo tick,
  e o estimador roda primeiro, então o controle já usa o valor novo.

### tTractionCtrl — prio 7, periódica 5 ms (hard) — `:479`

1. PB5 alto (`:491`).
2. Sob o mutex: copia o estado estimado e a idade do dado de roda.
3. Monta a entrada (`:511–520`):
   - `data_valid` = roda válida **e** idade ≤ 50 ms;
   - `force_failsafe` = `MANUAL_INHIBIT` ou `CAN_BUS_OFF`;
   - `hold_intervention` = bit `SLIP_HOLD` (timer).
4. `TractionControl_Step` (`:522`, ver §6).
5. Slip ≥ 12 % → liga `SLIP_HOLD` e reinicia o timer (`:527–531`).
6. `xQueueOverwrite` nas duas mailboxes (`:556–557`). PA8 e PB5 baixos.
7. Mede o fim a fim (ISR → aqui, `:565`) e conta prazo perdido se o job
   passou de 5 ms (`:571–573`).
8. Só no build `TEST=overrun` (E9): prende a CPU por 120 ms a cada 2 s (`:541`).

### tCanTx — prio 6, periódica 10 ms (hard), gatekeeper do FDCAN — `:579`

- Espia a mailbox, codifica o TSC1 (`:601`) e envia com
  `CanDriver_Send(frame, 2 ms)`. A cada 10 jobs (100 ms) manda também o
  0xFF20.
- O comando inicial é limite 0 % com failsafe: até o controle rodar a
  primeira vez, a ECU manda o seguro.

### tHilRx — prio 5, periódica 10 ms (soft) — `:1001`

- Esvazia o anel de RX da UART (`HilUart_Read`, `:1020`), no máximo 512 B
  por job, passa byte a byte no parser e põe o estado da planta na
  `hil_plant_queue`.
- **Mudou no M3:** antes acordava a cada byte (ver Problemas).
- Mesmo tick da tHilCtrl e prioridade maior, então o quadro já está na fila
  quando a tHilCtrl roda.

### tHilCtrl — prio 4, periódica 10 ms (soft) — `:1077`

- Consome a `hil_plant_queue`. Grava μ, flags e `last_hil_tick` sob o mutex.
  Espia a `hil_control_mailbox` e enfileira a 0x81.

### tHilTx — prio 3, esporádica (fila HIL), D = 10 ms (soft), gatekeeper da UART — `:1116`

- `xQueueReceive(hil_tx_queue)` → codifica com CRC → `HilUart_Send(..., 20 ms)`.
  Ela espera o fim da transmissão por notificação. Essa espera é a
  **autossuspensão S**, o tempo de linha.

### Tmr Svc — prio 2 (daemon do FreeRTOS), soft, D = 20 ms

- Roda o callback do `tmSlipHold` e processa os comandos `xTimerReset`.

### tDiagnostics — prio 1, periódica 200 ms (soft) — `:882`

- Uma mensagem por job, em rodízio de 6 (`switch (slot)`, `:910`): 0x82, 0x83,
  0x84, 0x85, 0x86 e 0x89. Cada uma sai a cada 1,2 s.
- **Por que rodízio:** no M1 as três mensagens saíam juntas, e a 0x81 ficava
  atrás de ~190 B na linha (ver Problemas).
- Run-time stats por `vTaskGetInfo`, tarefa por tarefa (`build_runtime_payload`,
  `:944`; chamada em `:963`).

---

## 6. O controle de tração (`Src/traction_control.c`)

- **Slip:** `s = (v_roda_motriz − v_veículo) / max(v_veículo, 1 m/s)` (`:52`).
  O mínimo de 1 m/s evita divisão por zero na partida.
- **Fail-safe primeiro** (`:56`): dado inválido ou `force_failsafe` → limite
  0 %, zera o integrador e marca failsafe.
- **Histerese** (`:71–80`): entra com s ≥ 12 % e sai com s ≤ 8 %, mas só se o
  `SLIP_HOLD` (timer de 150 ms) já tiver caído. Duas faixas evitam ligar e
  desligar na fronteira.
- **Redução de torque (PI)** (`:86–101`): erro = s − 8 %.
  `redução = 8 % (base) + 220 × erro + integral`, com a integral
  `+= 80 × erro × dt`, tudo saturado em 0–100 %.
  `limite = demanda − redução`. Fora da intervenção, limite = demanda
  (o TSC1 sai com override desabilitado).
- Abaixo de 1 m/s o controle fica desligado.
- Testado no host: `tests/test_firmware.c` (`test_traction_control`).

### Caminhos de fail-safe (F4) e tempos

| Causa | Quem detecta | Efeito | Tempo |
|---|---|---|---|
| Roda sem dado > 50 ms | tTractionCtrl (`data_valid`) e tSafety (`SENSOR_STALE`) | limite 0 % | E3: 58–66 ms do último HRW ao TSC1 com 0 % (critério 50 + 20 + 10 = 80 ms) |
| Bus-off | ISR FDCAN_IT1 → event group + tSafety | limite 0 % até voltar a error-active; religa após 100 ms | E4: 3 eventos, 3 recuperações |
| B1 | ISR EXTI → tSafety | alterna a inibição manual (limite 0 %) | E8: 40 µs no máximo, D = 5 ms |
| malloc / estouro de pilha | hooks | `TractionEcu_Panic`: IRQs off, LED aceso, para de mandar TSC1 | — |

---

## 7. Drivers próprios (R9)

### 7.1 Driver CAN (`Inc/can_driver.h`, `Src/can_driver.c`)

O enunciado pede um driver com `.h`, timeout, **sem espera ocupada**, por
IRQ, e com teste. A API é `CanDriver_Init/Start/Send/GetStats/GetBusState/ServiceBusOff`.

- **Filtros** (`configure_pgn_filter`, `:23`; `CanDriver_Start`, `:51`): três
  filtros por máscara de PGN (EBC2, EEC1, HRW). Todo o resto é rejeitado no
  hardware (`HAL_FDCAN_ConfigGlobalFilter`, `:62`).
- **Linhas de interrupção** (`:73`): RX na IT0 (prioridade 6); erro e status
  na IT1 (prioridade 7, menos urgente).
- **Interrupções PEA/PED desligadas** (`:82`): sem outro nó dando ACK, cada
  retransmissão geraria uma IRQ (~250 µs). TEC/REC e o último código de erro
  são lidos sob demanda (`CanDriver_GetBusState`).
- **RX na ISR** (`HAL_FDCAN_RxFifo0Callback`, `:200`): PB10 alto, esvazia a
  FIFO, carimba o TIM2 (`:231`), sobe PA8 se for HRW/EBC2 e faz
  `xQueueSendFromISR` (`:241`). Se a fila estiver cheia, conta a perda.
- **TX** (`CanDriver_Send`, `:107`): se a FIFO de TX do hardware estiver cheia,
  bloqueia em `ulTaskNotifyTake` (`:123`) até a ISR de TX completo notificar
  (`:252`), com timeout. Não tem espera ocupada. Timeout → `tx_timeouts++`.
- **Bus-off** (`HAL_FDCAN_ErrorStatusCallback`, `:264`): marca bus-off, liga
  o bit no event group e notifica a tSafety. A tSafety chama
  `CanDriver_ServiceBusOff` (`:171`): depois de 100 ms, limpa
  `CCCR.INIT` (`:195`). O controlador faz a sequência de 128 × 11 bits
  recessivos, e quando o `PSR.BO` cai, conta a recuperação e limpa o bit.
- **Teste:** `firmware/can_smoke_test` + `tools/can_smoke_check.py` (camada
  física, 4/4), E4 (bus-off), E5 (rajada) e os testes de host do J1939.

### 7.2 Driver UART do HIL (`Src/hil_uart_driver.c`)

- A HAL só **configura** a LPUART. A ISR atende direto nos registradores
  (`HilUart_IrqHandler`, `:125`):
  - **RXNE** → lê RDR → grava no **anel** → avança `rx_head`;
  - **TXE** → próximo byte no TDR; no último, troca para a interrupção de TC;
  - **TC** → notifica a tHilTx.
- **Anel SPSC sem trava, 512 B** (single producer, single consumer):
  - A ISR é a única que escreve `rx_head`; a tarefa é a única que escreve
    `rx_tail` (`HilUart_Read`, `:44`).
  - Escritas de 16 bits são atômicas no Cortex-M4.
  - `__DMB()` (barreira de memória) garante que o byte foi gravado antes de o
    índice andar (`:150`), e que foi lido antes de liberar o espaço (`:54`).
  - Anel cheio → byte descartado e contado (`rx_dropped_bytes`, `:145`).
  - Tamanho potência de 2 → o índice dá a volta com `& (N−1)`.
- **Por que 512 B:** 23 040 B/s × 20 ms (pior intervalo entre leituras =
  T + R da tHilRx) = 461 B.
- **TX** (`HilUart_Send`, `:88`): copia o quadro, liga TXEIE dentro de uma
  seção crítica (o CR1 também é escrito pela ISR) e espera a notificação com
  timeout.

---

## 8. Instrumentação: como medi C, R, J, B, CPU (R10)

Tudo em `Src/ecu_diag.c`. A ideia é a placa se medir sozinha e mandar o
resultado pela VCP.

### 8.1 C da tarefa sem preempção

- Os hooks `traceTASK_SWITCHED_IN/OUT` (`Inc/FreeRTOSConfig.h:186`) chamam
  `EcuDiag_TaskSwitchedIn/Out` (`:60`, `:66`) a cada troca de contexto.
- Cada tarefa tem uma *tag* (índice + 1, `vTaskSetApplicationTaskTag`, `:50`).
  Ao sair, soma `CYCCNT − instante_de_entrada` ao total dela.
- C do job = total no fim − total no começo (`EcuDiag_Begin` `:90`,
  `EcuDiag_RecordExecution` `:113`). Só conta o tempo em que **essa** tarefa
  estava na CPU; a preempção por outras tarefas fica de fora.
- **Atenção:** ISRs que caem dentro do job **continuam contando**, porque o
  hook só vê troca de tarefa. Isso explica máximos isolados bem acima da média.
- Também existe o `wcet_cycles` "parede" (fim − começo, com preempção). É ele
  que bate com a largura do PB5 no osciloscópio (126 × 124 µs).

### 8.2 R desde a liberação real

- **Periódicas:** `vApplicationTickHook` (`Src/app_freertos.c:91`) chama
  `EcuDiag_OnTick` (`:75`), que guarda o TIM2 de cada tick.
  `EcuDiag_RecordRelease` (`:142`) usa o instante do tick que liberou a
  tarefa. R = fim do job − esse instante.
- **tCanRx:** liberação = timestamp da ISR do FDCAN. **tSafety (B1):**
  timestamp da ISR EXTI.
- **Jitter de liberação:** |intervalo entre inícios − período| (`:169`).

### 8.3 B (bloqueio)

- `state_lock/unlock` medem espera e posse (§4.6). B de uma tarefa = maior
  posse por uma tarefa de prioridade **menor** (com herança, no máximo uma
  seção). Sai na 0x86.
- Até o M2 também entrava o trecho com o escalonador suspenso (ver Problemas).

### 8.4 C das ISRs (exclusivo), desde o M3

- Cada handler em `stm32g4xx_it.c` chama `EcuDiag_IsrEnter` na entrada e
  `EcuDiag_IsrExit` na saída (`:216`, `:227`).
- **Tempo exclusivo:** uma ISR de prioridade maior pode interromper outra. O
  contador global `isr_nested_total` cresce com o tempo de cada ISR que
  termina. Na saída, o tempo próprio = decorrido − o que cresceu desde a
  entrada. Sem isso, a FDCAN dentro da LPUART seria contada duas vezes.
- Os dois reads da entrada são feitos com IRQ desligada (PRIMASK) por poucos
  ciclos, senão uma ISR que terminasse entre eles seria cobrada da atual.
- Saem na 0x89: C máx e contagem por ISR.

### 8.5 CPU (run-time stats)

- `configGENERATE_RUN_TIME_STATS` com o TIM2 a 1 MHz
  (`vConfigureTimerForRunTimeStats`, `Src/ecu_diag.c:274`). O kernel soma o
  tempo de CPU de cada tarefa. A tDiagnostics lê com `vTaskGetInfo` e calcula
  ‰ na janela.
- CPU total no E8: média 6,0 %, máxima 6,8 % (-O0).

### 8.6 Osciloscópio (conferência externa)

- Hantek 6074BE USB, script `tools/osc_medir.py`: PB10, PB5 e PA8 por
  centenas de quadros, com máximo, média, p99 e n.
- Resultados (E8 de 150 s, `ensaios/2026-11-29_e8_osciloscopio`):

| Sinal | Osciloscópio máx | Placa máx | Por que difere |
|---|---:|---:|---|
| PB10 ISR FDCAN | 13,4 µs | 17,0 µs (DWT) | o DWT mede o handler inteiro (despacho da HAL); o PB10, só o callback. A RTA usa o maior |
| PB5 job do controle | 124,0 µs | 126 µs | os dois incluem preempção (início → fim) |
| PB5 jitter do período | 84,0 µs | 84 µs | bate |
| PA8 fim a fim | 5,00 ms | 5,07 ms | limitado pela espera da próxima liberação de 5 ms |

---

## 9. Escalonabilidade (R11): DM, RTA e números

### 9.1 Deadline Monotonic

- Prioridade fixa por **prazo**: menor D → maior prioridade. É ótima entre as
  prioridades fixas quando D ≤ T (quando D = T, vira Rate Monotonic).
- Ordem: 2,5 ms (tCanRx) → 5 ms (tSafety, tEstimator, tTractionCtrl) → 10 ms
  (tCanTx, tHilRx, tHilCtrl, tHilTx) → 20 ms (Tmr Svc) → 200 ms (tDiagnostics).
- Desempates (`analise/tarefas.md`):
  - **tSafety > tEstimator > tTractionCtrl** (D = 5): segurança primeiro;
    estimador antes do controle por precedência.
  - **tCanTx > HIL** (D = 10): TSC1 é hard, HIL é soft.

### 9.2 RTA: a fórmula

```text
R_i = C_i + B_i + S_i + Σ_{j ∈ hp(i)} ⌈ (R_i + J_j) / T_j ⌉ · C_j
```

- **C_i:** tempo de execução no pior caso = C máx medido × **1,2** (margem,
  porque WCET medido é estimativa por baixo).
- **B_i:** bloqueio por tarefa de prioridade menor = maior seção crítica do
  mutex de uma tarefa mais baixa (56,5 µs).
- **S_i:** autossuspensão da própria tarefa: tCanTx 4 ms (2 envios × timeout
  de 2 ms se a FIFO lotar), tHilTx 4,34 ms (tempo de linha de 1 diagnóstico +
  a 0x81 a 230 400 bit/s).
- **hp(i):** tarefas **e ISRs** de prioridade maior. As ISRs ficam acima de
  qualquer tarefa.
- **J_j = S_j:** uma tarefa que se autossuspende pode terminar tarde e liberar
  o próximo job colado. Modelar o S dela como jitter de liberação cobre isso
  (Chen et al., 2019).
- Itera de R⁰ = C + B + S até repetir. Se R ≤ D, a tarefa é escalonável.
- Código: `rta()` em `analise/rta.py:136`. Com os dados medidos:
  `rta_measured` em `analise/medicoes.py:255`.

### 9.3 Exemplo resolvido: tTractionCtrl no E8 (saber fazer no quadro)

- C = 1,2 × 69,5 = 84 µs; B = 56,5 µs; S = 0.
- Acima dela: tCanRx (44 / 2 500), tSafety (48 / 20 000), tEstimator
  (48 / 5 000) e as ISRs. A que mais pesa é a LPUART1 RX: C = 6,9 µs a cada
  **43,4 µs** (linha saturada, pessimista). Só ela já é 16 % de CPU.
- Iterações (µs): 140,5 → 1 131,4 → 1 299,8 → 1 320,5 → 1 327,4 → **1 327,4**.
- R analítico = 1,33 ms ≤ D = 5 ms. R medido = 0,161 ms. ✔

### 9.4 Tabela do E8 (`ensaios/2026-11-29_e8_carga/medicoes.md`)

| Tarefa | T | D | C (×1,2) | B | S | R analítico | R medido |
|---|---:|---:|---:|---:|---:|---:|---:|
| tCanRx | 2 500 | 2 500 | 44 | 56,5 | 0 | 1 113 | 71 |
| tSafety | 20 000 | 5 000 | 48 | 56,5 | 0 | 1 168 | 98 |
| tEstimator | 5 000 | 5 000 | 48 | 56,5 | 0 | 1 230 | 107 |
| tTractionCtrl | 5 000 | 5 000 | 84 | 56,5 | 0 | 1 327 | 161 |
| tCanTx | 10 000 | 10 000 | 60 | 56,5 | 4 000 | 6 545 | 199 |
| tHilRx | 10 000 | 10 000 | 198 | 56,5 | 0 | 1 634 | 316 |
| tHilCtrl | 10 000 | 10 000 | 79 | 0 | 0 | 1 663 | 427 |
| tHilTx | 10 000 | 10 000 | 182 | 0 | 4 340 | 7 587 | 3 315 |
| Tmr Svc | 5 000 | 20 000 | 20 | 0 | 0 | 1 900 | — |
| tDiagnostics | 200 000 | 200 000 | 653 | 0 | 0 | 2 765 | 971 |

(µs) Utilização com margem e ISRs: **31 %**, sendo 20 % só das ISRs
(LPUART saturada). Em -O2: 17,4 %.

- **tHilCtrl e abaixo têm B = 0:** a tHilCtrl é a usuária do mutex de menor
  prioridade, então ninguém abaixo dela pode bloqueá-la.

### 9.5 Por que o R medido é muito menor que o analítico (discrepâncias)

1. A RTA soma o pior caso de tudo ao mesmo tempo: instante crítico, todas as
   ISRs juntas, B inteiro, margem de 20 % e a UART saturada (na bancada a VCP
   leva ~36 B a cada 10 ms, não 230 B).
2. A tHilTx tem o R medido mais próximo do analítico (3,3 × 7,6 ms), porque o
   S dela (tempo de linha) acontece de verdade a cada diagnóstico.
3. O C do DWT inclui ISRs dentro do job → máximos isolados.
4. No M2 o B era 0,9 ms (escalonador suspenso). Com `vTaskGetInfo` caiu para
   a seção do mutex, e o R analítico de todas caiu ~0,8 ms.

### 9.6 Latência fim a fim (analítica × medida)

- Analítico HRW → TSC1 no barramento ≈ 20,3 ms: ISR + R tCanRx + espera da
  liberação do estimador (≤ 5 ms) + R controle + espera da tCanTx (≤ 10 ms) +
  R tCanTx + transmissão (0,32 ms) (`chain()`, `analise/rta.py`).
- Medido ISR → fim do controle: 5,07 ms (TIM2) e 5,00 ms (PA8). Na planta, o
  maior intervalo entre TSC1 foi 14,6 ms.

### 9.7 Planilha oficial

- `docs/Projeto_SE2_Planilha_RTA.xlsx` (do professor) é preenchida por
  `analise/planilha_oficial.py` com os mesmos C, T, D, B, recalculada no
  LibreOffice e salva em PDF (`ensaios/2026-11-29_e8_carga/planilha_rta_oficial.*`).
- Ela tem 15 linhas e não tem S nem J. As ISRs vão agrupadas em 5 linhas, e o
  S das gatekeepers entra no B da própria tarefa. O resultado é o mesmo R.
- `tests/test_rta.py` prova que o script reproduz exemplos de livro e que a
  planilha `.fods` dá os mesmos R.

---

## 10. Planta virtual e executor de ensaios

- `planta/backend/dynamics.py`: veículo de 4 rodas, slip, transferência de
  carga, arrasto, pneu com modelo térmico. Perfis (`PROFILES`) e cenários
  (`SCENARIOS`: launch, wet_exit, split_mu...). Parâmetros com fonte em
  `planta/PARAMETROS.md`.
- **Evento esporádico:** placa de baixo μ (`inject_slip`, flag
  `FLAG_LOW_MU_EVENT`).
- **Falha física:** pneu > 140 °C → μ × 0,70 até esfriar a 110 °C
  (`FLAG_TYRE_OVERHEAT`).
- **Degradação por prazo perdido** (`planta/backend/engine.py`): TSC1 com
  intervalo > 15 ms conta como atrasado (`TSC1_LATE_S`); sem TSC1 por
  > 100 ms, a planta aplica a demanda sem limite (`TSC1_TIMEOUT_S`,
  `FLAG_ECU_TIMEOUT`) → patina → superaquece.
- Roda a 100 Hz no PC, **sem garantia de tempo real**. Por isso os prazos são
  medidos na placa, e a planta só conta atrasos. O instante de chegada do TSC1
  vem do carimbo do kernel (`SO_TIMESTAMPNS`), não da hora em que o Python leu.
- `planta/run_dashboard.py`: painel web (`http://127.0.0.1:8765`).
- `planta/run_ensaio.py`: executor sem interface. Cria
  `ensaios/<data>_<nome>/` com `plant.csv` (100 Hz), `ecu.jsonl` (mensagens
  da ECU), `summary.json` e `meta.json` (commit + argumentos). Opções:
  `--cangen`, `--mute-can-every` (E3), `--garbage-every` (E6), `--reset-ecu`.
- `analise/medicoes.py <pasta>` gera `medicoes.md/json`, gráficos e `rta_m3.fods`.

---

## 11. Os ensaios (o que provar e o que deu)

| # | Objetivo | Como | Critério | Resultado (pasta `ensaios/2026-11-29_*`) |
|---|---|---|---|---|
| E0 | camada física | osciloscópio em CANH/CANL; teste de fumaça 4/4 | níveis ISO 11898-2 | dominante 2,34 V, bit 2,0 µs |
| E1 | operação sem slip | launch, acelerador 40 % | TC inativo, sem atraso | 0 prazos perdidos |
| E2 | degrau de baixo μ | wet_exit, gelo a cada 6 s | entra ≥ 12 %, sai ≤ 8 %, retenção ≥ 150 ms | 16 intervenções, menor 420 ms |
| E3 | sensor mudo (RT5) | planta para HRW/EEC1/EBC2 por 0,5 s a cada 5 s | TSC1 0 % em ≤ 80 ms | 58–66 ms (11 vezes) |
| E4 | bus-off | curto CANH–CANL ~1 s, 3 vezes | eventos = recuperações, torque 0 % | 3 = 3, TEC/REC voltam a 0 |
| E5 | rajada CAN (R5) | cangen 1 000 quadros/s | 0 perdas | 0 perdas, R tCanRx 71 µs |
| E6 | lixo na VCP | 64 B aleatórios + CRC errado + cabeçalho inválido a cada 2 s | parser ressincroniza | 29 CRC + 29 cabeçalho rejeitados, 5 967 quadros bons |
| E7 | B1 (M2) | 10 acionamentos | latência ≤ 5 ms | 19 µs (M2); 40 µs no E8 do M3 |
| E8 | carga máxima | split μ + gelo a cada 5 s + 500 quadros/s + B1 × 10, 300 s | 0 prazos perdidos, RTA fecha | ✔ (§9) |
| E8 -O2 | otimização | mesma carga, 120 s | — | CPU 3,5 %, C controle 40,9 µs |
| E9 | prazo perdido proposital | `make firmware-overrun` | planta degrada | 26 prazos perdidos, TSC1 de 131 ms, 1 superaquecimento |

- **Superaquecimentos no E8 (4):** não são de prazo perdido. Nos 2 s antes de
  cada um não houve timeout e a maior idade do comando foi 9,1 ms. O evento de
  baixo μ impõe ≥ 32 % de slip por 1,8 s, independentemente do torque. Acima
  de ~150 km/h o aquecimento supera o resfriamento. É a falha física sendo
  exercitada de propósito.
- **1 erro de CRC no PC em todo ensaio:** a planta abre a VCP com a ECU já
  transmitindo, e o primeiro quadro chega cortado (nos primeiros 0,03 s).

---

## 12. -O0 × -O2

- Entregue em **-O0** (padrão do Makefile/Debug). A RTA vale para o build
  entregue.
- -O2: variáveis em registrador, inline, menos load/store. .text de ~59 KiB
  para ~38 KiB. C da tTractionCtrl de 69,5 para 40,9 µs, ISR FDCAN de 17,0
  para 9,7 µs, CPU de 6,8 % para 3,5 %, utilização da RTA de 31 % para 17,4 %.
- **Não muda:** tempo de linha da UART, tempo do quadro CAN, períodos, tick.
  Por isso o R não cai na mesma proporção, principalmente o da tHilTx.
- **Cuidado:** variável compartilhada com ISR precisa ser `volatile`
  (ex.: `button_isr_timestamp_us`, `rx_head`). Se trocar para -O2, tem que
  medir de novo.
- `make firmware-O2`. A 0x89 marca o build otimizado (`__OPTIMIZE__`,
  `Src/traction_ecu.c:845`).

---

## 13. Problemas que tive e o que precisou ser refeito

Em ordem cronológica. O registro oficial (com evidência) está em
`docs/mudancas.md`.

### Antes do M1 (outubro)

1. **Painel React (`simulador/`) dependia de Node.** Reescrevi a planta em
   Python com painel web estático (`planta/`), sem Node nem internet.
2. **Kit HIL do professor não encontrado.** Fiz um protocolo HIL próprio
   (quadro com SOF, CRC-16, tipos 0x01/0x81...).
3. **PlantUML bloqueado para download.** Os diagramas são gerados por Python
   puro em SVG (`modelo/diagramas.py`, `make m1`).
4. **Tempestade de IRQ sem ACK.** Com as interrupções de erro de protocolo
   por quadro ligadas e sem outro nó no barramento, cada retransmissão gerava
   uma IRQ (~250 µs). **Refeito:** PEA/PED desligadas; o erro é lido sob
   demanda (`Src/can_driver.c:82`).

### M1 (16/11) e a devolutiva

5. **tHilTx com R = 24,4 ms > D = 10 ms na RTA.** A 0x81 esperava as três
   mensagens de diagnóstico na linha a 115 200. **Refeito:** VCP para
   230 400 (`HIL_UART_BAUD`) e diagnóstico em rodízio a cada 200 ms (uma
   mensagem por job). S caiu de 8,7 para 4,3 ms. Não aumentei o D para 15 ms
   porque isso só esconderia o problema (o D vem do período do comando).
6. **Tmr Svc com D = 5 ms e prioridade 2 violava o DM.** **Refeito:** soft
   com D = 20 ms, justificado pelo efeito (só prolonga a retenção, o lado
   seguro).
7. **C orçados, não medidos.** **Refeito no M2:** C, R, B, jitter e CPU
   medidos na placa (DWT + hooks + TIM2), mensagens 0x85/0x86.
8. **Ambiguidade dos transceivers (M0/M1).** Ver o item 9.

### M2 (20–24/11)

9. **CAN não funcionava.** O SN65HVD230 do lado da NUCLEO recebia, mas com
   D = 0 V o barramento ficava em CANH = CANL = 1,08 V: o driver de CANH
   estava morto. O MCP2551 a 5 V ligado direto ao ESP32-C3 expôs o GPIO a 5 V.
   **Diagnóstico:** parei a NUCLEO pelo SWD e forcei o PA12 em nível baixo
   pelos registradores (barramento preso em dominante) para medir no
   multímetro. **Refeito:** SN65HVD251 a 5 V nos dois nós, com o divisor
   1k/2k no RX; RX do ESP do GPIO5 para o GPIO6. Teste de fumaça 4/4.
10. **C3CAN abria a 250 kbit/s.** Uma regra udev minha (`esp-tin@`) pegava o
   adaptador a cada replug. **Refeito:** `tools/c3can_up.sh` para o serviço e
   sobe o `can0` a 500k.
11. **Plano B:** variante `WHEEL_SRC=hil` (rodas pela VCP), caso o CAN não
    funcionasse a tempo. Mesmas tarefas e objetos.
12. M2 entregue com nota **95** (medições 15/20). A devolutiva pediu: T real
    da tHilRx, C das ISRs medido, osciloscópio, carga completa no E8 e
    explicação de superaquecimento, CRC e idade do comando.

### M3 (25–29/11)

13. **tHilRx acordava a cada byte** (~3 400 vezes/s, 1 025 904 ativações em
    300 s) enquanto a RTA dizia T = 10 ms. **Refeito:** periódica de 10 ms com
    `vTaskDelayUntil`, esvaziando o buffer. CPU dela de ~6,6 % para ~1 %, e o
    T ficou exato. Custo: até 10 ms para ler um quadro da planta (soft).
14. **ISR da UART pela HAL levava até ~27 µs por byte** (medido quando
    passei a medir as ISRs). Com uma IRQ a cada 43,4 µs, a RTA não fechava.
    **Refeito:** a ISR passou a tratar os registradores direto, e o stream
    buffer foi trocado por um anel SPSC sem chamada ao kernel. Caiu para ~5 µs.
15. **ISR aninhada contada duas vezes** (FDCAN dentro da LPUART), e havia uma
    corrida entre os dois reads do `IsrEnter`: uma FDCAN entre as duas
    leituras era cobrada da LPUART (22,9 = 5,9 + 17,0 µs). **Refeito:** tempo exclusivo
    com `isr_nested_total`, com os dois reads sob PRIMASK.
16. **B de 0,6–0,9 ms do escalonador suspenso.** `uxTaskGetSystemState`
    (run-time stats na tDiagnostics) chama `vTaskSuspendAll`. Com o
    escalonador suspenso, nenhuma tarefa de cima roda, então é bloqueio por
    tarefa de prioridade menor. **Refeito:** `vTaskGetInfo` por tarefa, que só
    copia campos do TCB. B caiu para ~56 µs.
17. **O cangen do M2 não chegava na ECU.** O ID 0x18FFAA00 era rejeitado pelo
    filtro de hardware: os 500 quadros/s estavam no barramento, mas a ECU não
    os via. **Refeito:** cangen com o PGN do EBC2, origem 0xFE e dados 0xFF
    (não disponível). Passa pelo filtro, gera ISR, ocupa a fila e a tCanRx, e
    o decodificador descarta.
18. **E5 com `cangen -g 0` saturava o próprio C3CAN** e atrasava o tráfego da
    planta. **Refeito:** 1 000 quadros/s (`-g 1`).
19. **C3CAN morto de novo em 29/11.** A ECU transmitia sem ACK (TEC = 128) e
    o ESP não recebia nada. Com o osciloscópio, o barramento estava perfeito
    (E0). Com o D do VP251 do ESP no GND, a NUCLEO passou a ver o barramento,
    então o transceiver estava bom. Sobrou o ESP32-C3: GPIO4/GPIO6
    danificados. **Refeito:** firmware do C3CAN com TX no GPIO7 e RX no GPIO10;
    fumaça 4/4.
20. **Osciloscópio Hantek com base de tempo errada** em buffers de 32k/64k.
    **Refeito:** buffer de 16k e uma passada separada (25 MSa/s) para a ISR.
21. **`age_ms` do resumo era instantâneo,** não máximo (17,3 × 10,7 ms no M2).
    **Refeito:** `age_at_end_ms` e `age_max_ms`.
22. **Chegada do TSC1 medida pela hora do Python.** **Refeito:** carimbo do
    kernel (`SO_TIMESTAMPNS`).
23. **Planilha oficial encontrada.** Antes eu só tinha o `rta.py` + `.fods`.
    **Refeito:** `analise/planilha_oficial.py` lança tudo na planilha do
    professor.

**Lição (está no relatório, "o que faria diferente"):** medir as ISRs desde
o M1. Duas decisões só apareceram quando o C delas foi medido: a HAL por byte
na UART e o escalonador suspenso pelas run-time stats.

---

## 14. Requisitos R1–R11 em uma linha cada

| R | O que pede | Como atendi | Onde |
|---|---|---|---|
| R1 | ≥ 4 tarefas, DM | 6 de aplicação + 3 HIL, DM com desempates justificados | `Src/traction_ecu.c:71–79`, `:338–346`, `analise/tarefas.md` |
| R2 | `vTaskDelayUntil` + jitter medido | todas as periódicas; jitter pelo TIM2 e PB5 | `:455`, `:486`, `:593`...; `Src/ecu_diag.c:142` |
| R3 | ISR de hardware esporádica, curta, FromISR | B1 → EXTI → `xTaskNotifyFromISR` → tSafety | `Src/traction_ecu.c:1142`, `:619` |
| R4 | semáforo, event group ou notificação | notificações + event group | §4.7, §4.8 |
| R5 | fila/stream dimensionada + perdas | fila CAN 32, anel 512 B, filas HIL; contadores | §4.4, §7.2 |
| R6 | mutex com herança ou gatekeeper; B na RTA | `state_mutex` + 2 gatekeepers; B medido | `:261`, `:277`; 0x86 |
| R7 | timer de software com função clara | `tmSlipHold` 150 ms | `:315`, `:530`, `:1136` |
| R8 | heap justificado + margem de pilha | heap_4 16 KiB, HWM, hooks | `Inc/FreeRTOSConfig.h:72`, `:169`; `Src/app_freertos.c:62` |
| R9 | driver próprio com timeout, sem espera ocupada, IRQ, teste | `can_driver` (+ `hil_uart_driver`) | §7 |
| R10 | WCET medido, run-time stats, hooks | DWT + trace hooks, 0x85/0x89, run-time stats, osciloscópio | `Src/ecu_diag.c` |
| R11 | RTA com bloqueio × R medido | `rta.py`, `medicoes.py`, planilha oficial | §9 |

Rastreabilidade completa: `docs/rastreabilidade.md` (requisito → diagrama →
código → ensaio → medição).

---

## 15. Limitações (falar antes que ele pergunte)

- WCET medido não é garantido: cobre só os caminhos exercitados. Por isso
  uso 20 % de margem, ensaio longo e ramos de falha exercitados. Uma análise
  estática (aiT) daria um limite seguro.
- RX da UART modelado com a linha saturada → interferência inflada.
- A planta impõe o slip durante o evento de baixo μ; mede a reação da ECU,
  não a física fina do pneu.
- A planta roda no PC sem tempo real; por isso os prazos são medidos na placa.
- J1939 parcial: sem address claim nem transport protocol, e não confiro o
  endereço de origem dos PGNs recebidos.
- Não usei DMA na UART: com DMA, a IRQ por byte sairia da RTA.
- F9 (SystemView) não foi feito; foi substituído por trace hooks + DWT +
  osciloscópio.
- O extra do airbag (GY-521, branch `extra-airbag`) não foi gravado nem
  medido na placa e não faz parte da entrega.

---

## 16. Perguntas prováveis com resposta curta

(As longas estão em `docs/m3/arguicao.md`.)

- **Por que RTOS e não superloop?** Tenho prazos diferentes (2,5/5/10/20/200 ms),
  eventos esporádicos (B1, bus-off) e trabalho longo de baixa prioridade
  (diagnóstico de 0,5 ms). Num superloop, o diagnóstico atrasaria o controle.
  Com preempção, o controle roda em até 1,3 ms no pior caso, e o E9 mostra o
  que acontece quando um prazo é perdido.
- **O que acontece se a tTractionCtrl perder o prazo?** O comando fica velho.
  Se perder vários, a tCanTx também atrasa; > 15 ms conta como atraso na
  planta, > 100 ms a planta libera o torque → patina → pneu > 140 °C (E9).
- **Como você calculou o R?** Fórmula do §9.2, iterando; C medido × 1,2; B
  medido; ISRs como interferência. Exemplo no §9.3.
- **Como mediu?** §8. R = fim do job − instante do tick que liberou (hook de
  tick + TIM2).
- **Por que fila e não processar na ISR?** ISR curta e não preemptível pelas
  tarefas; decodificar J1939 e tomar o mutex só pode na tarefa.
- **Por que notificação no B1?** Um receptor só; mais rápida; `eSetBits`
  separa B1 de erro CAN.
- **Por que mailbox?** Só o comando mais recente importa, e o produtor nunca
  bloqueia.
- **Por que `volatile`?** Variáveis escritas na ISR e lidas na tarefa; sem
  `volatile`, o compilador (em -O2) pode guardar o valor num registrador.
- **Por que 230 400?** S da tHilTx de 8,7 para 4,3 ms; R ≤ D.
- **Por que 512 B no anel?** 23 040 B/s × 20 ms = 461 B.
- **Por que 32 na fila CAN?** 110 quadros/s; rajada de 8 em 20 ms; blackout de
  50 ms → 22; arredondei para 32; 0 perdas a 1 000 quadros/s.
- **O que é o bus-off e como você recupera?** TEC ≥ 256; o FDCAN entra em
  INIT; espero 100 ms (não ficar "tagarelando" com defeito), limpo o INIT, ele
  vê 128 × 11 recessivos e volta. Torque 0 % o tempo todo.
- **Por que o estimador acima do controle?** Precedência no mesmo tick.
- **Por que HRW e não EBC2?** O EBC2 satura em ±7,8 km/h relativos.
- **Onde fica o trabalho adiado da ISR?** Na tCanRx (J1939 + mutex).
- **Por que o R medido é tão menor?** §9.5.
- **E a CPU?** 6,8 % máx em -O0, mas a utilização da RTA (31 %) é maior
  porque supõe a UART saturada e margem de 20 %.
- **Herança de prioridade na prática:** tHilCtrl (4) com o mutex,
  tTractionCtrl (7) pede → tHilCtrl vira 7 → tCanTx (6) não entra → bloqueio
  ≤ 56,5 µs.

---

## 17. Glossário rápido

| Termo | Significado |
|---|---|
| C | tempo de execução no pior caso (WCET) |
| T | período (ou intervalo mínimo entre ativações, Tmin) |
| D | prazo relativo |
| R | tempo de resposta: da liberação ao fim do job |
| B | bloqueio por tarefa de prioridade menor (recurso compartilhado) |
| J | jitter de liberação |
| S | autossuspensão (a tarefa espera o hardware no meio do job) |
| DM / RM | Deadline / Rate Monotonic |
| hard / firm / soft | perder o prazo é falha / o resultado perde valor / só degrada |
| DWT | Data Watchpoint and Trace: contador de ciclos do Cortex-M |
| HWM | high-water mark: o mínimo de pilha livre que já sobrou |
| SPSC | single producer, single consumer |
| PGN | Parameter Group Number (J1939) |
| SLCAN | protocolo serial de texto para adaptadores CAN |
| SocketCAN | interface CAN do Linux (`can0`) |
| HIL | hardware-in-the-loop: firmware real com planta simulada |
| TEC / REC | contadores de erro de TX / RX do CAN |
