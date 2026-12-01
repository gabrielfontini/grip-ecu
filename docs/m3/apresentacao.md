# Roteiro da apresentação final (demonstração + arguição)

Guia para eu seguir na frente do professor: o que abrir, o que mostrar, o que
falar e **onde está cada coisa no código**. A apresentação segue a linha do
tempo do projeto (M0 → M3), com os problemas de cada fase. A explicação
detalhada de cada conceito está em `docs/m3/estudo.md`. As respostas longas
estão em `docs/m3/arguicao.md`.

O que o professor avalia na arguição (enunciado, seção 8): por que um objeto
foi escolhido, o que acontece se um prazo for perdido, como um tempo de
resposta foi calculado e medido, e o que um trecho de código faz. Isso define o
fator F (1,0 / 0,8 / 0,5 / 0), que multiplica a nota toda.

---

## 0. Preparação (15 min antes)

### Bancada

- [ ] NUCLEO e C3CAN no USB do mesmo PC (GND comum).
- [ ] Par CANH/CANL com os 120 Ω nas duas pontas. Com tudo desligado,
      CANH–CANL ≈ 60 Ω.
- [ ] Jumper solto à mão para o curto CANH–CANL (bus-off).
- [ ] Osciloscópio opcional: PB10 (D6), PB5 (D4), PA8 (D7), GND da NUCLEO.

### Terminal

```bash
cd ~/Documents/EEL/8/Embedded2/projeto
ls /dev/serial/by-id/                    # tem que aparecer *Espressif* e *STMicroelectronics*
make firmware flash                      # firmware normal (-O0)
./tools/c3can_down.sh; ./tools/c3can_up.sh   # can0 a 500 kbit/s
python3 tools/can_smoke_check.py         # só se tiver gravado o can_smoke_test; senão pule
candump -tz can0 | head                  # tem que ver 0C000021 (TSC1) saindo da ECU
```

Para o C3CAN funcionar, o `slcand` precisa estar a 500k: se o `candump` não
mostrar nada, veja a seção 6 (se der problema).

### Janelas abertas (nessa ordem, cada uma num desktop/aba)

1. **Terminal A — painel:**
   `cd planta && python3 run_dashboard.py --can-interface can0 --serial-port /dev/serial/by-id/usb-STMicroelectronics_*-if02`
   → navegador em `http://127.0.0.1:8765`.
2. **Terminal B — barramento:**
   `candump -tz can0 | grep -E "08FE6E|0CF004|0C000021"` (HRW, EEC1, TSC1).
3. **VS Code** com estes arquivos em abas:
   `firmware/traction_ecu/Core/Src/traction_ecu.c`, `Src/can_driver.c`,
   `Src/ecu_diag.c`, `Src/hil_uart_driver.c`, `Src/traction_control.c`,
   `Inc/FreeRTOSConfig.h`, `analise/tarefas.md`, `docs/mudancas.md`,
   `ensaios/2026-11-29_e8_carga/medicoes.md`.
4. **PDF** `docs/M3_Relatorio_Final.pdf` (Tabela IV = RTA, Tabela V =
   ensaios, Tabela VI + Fig. 3 = osciloscópio).
5. **Navegador** com o GitHub na tag `final` e o vídeo
   (https://www.youtube.com/watch?v=EkHBO0_eMU0) como plano C.

---

## 1. Linha do tempo (o fio da apresentação)

| Quando | Marco | O que foi feito | Problema e o que precisou ser refeito | Evidência |
|---|---|---|---|---|
| até 13/10 | **M0 — proposta** | tema (controle de tração por CAN/J1939), RT1–RT5, MoSCoW, materiais | proposta citava USBtin, SN65HVD230 e analisador lógico "a confirmar" → depois virou C3CAN, SN65HVD251 e osciloscópio + DWT | `docs/propostagf.pdf` |
| 16/10 | reorganização | layout do enunciado (firmware/, modelo/, analise/...); planta reescrita em Python | painel React dependia de Node → `planta/` sem Node; Kit HIL do professor não encontrado → protocolo HIL próprio com CRC-16 | `planta/`, `planta/PROTOCOLO_HIL.md` |
| out–nov | bancada inicial | driver CAN, tarefas, controle | sem outro nó dando ACK, as IRQs de erro por quadro (PEA/PED) disparavam a cada retransmissão → desligadas, erro lido sob demanda | `Src/can_driver.c:82` |
| 16/11 | **M1 — modelo e RTA** | SysML/UML, 9 tarefas por DM, RTA preliminar com C orçado, plano de ensaios | PlantUML bloqueado → diagramas em Python/SVG. **Devolutiva:** tHilTx R = 24,4 ms > D = 10 ms; Tmr Svc violava o DM; C orçados; transceivers ambíguos | tag `m1`, `docs/M1_Modelagem_e_Analise.pdf` |
| 20–24/11 | **M2 — cadeia fim a fim** | CAN real ECU ↔ planta; medição de C/R/B na placa (0x85/0x86); executor de ensaios; E1, E2, E7, E8 | **CAN não funcionava:** driver de CANH do SN65HVD230 morto, MCP2551 a 5 V no ESP → VP251 nos dois nós + divisor. C3CAN abria a 250k (udev). VCP 115 200 → 230 400 + diagnóstico em rodízio (resolve a tHilTx). Tmr Svc soft D = 20 ms. Plano B `WHEEL_SRC=hil` | tag `m2`, `docs/M2_Integracao_e_Medicoes.pdf`, nota 95 |
| 25–29/11 | **M3 — entrega final** | respostas à devolutiva do M2; ISRs medidas (0x89); E0, E3–E6, E9, E8 em -O2, osciloscópio; planilha oficial; relatório; vídeo | tHilRx acordava por byte (T falso) → periódica; ISR da UART pela HAL 27 µs → registradores + anel SPSC (5 µs); ISR aninhada contada duas vezes → tempo exclusivo; B de 0,9 ms do escalonador suspenso → `vTaskGetInfo` (56 µs); cangen rejeitado pelo filtro → PGN do EBC2; **C3CAN morreu de novo** (GPIO4/6) → GPIO7/10; Hantek com base de tempo errada → buffer 16k | tag `final`, `docs/M3_Relatorio_Final.pdf`, `ensaios/2026-11-29_*` |

Frase de transição: "Cada marco respondeu à devolutiva do anterior, e tudo
isso está registrado em `docs/mudancas.md`, com o problema, as opções, a
decisão e a evidência."

---

## 2. Roteiro guiado (~12 min; corte os blocos marcados "se der tempo")

### Bloco 1 — Abertura (30 s)

**Mostrar:** a bancada.
**Falar:** o pitch de 1 minuto (`docs/m3/estudo.md`, §0).

### Bloco 2 — Hardware e o primeiro problema grande (1 min 30 s)

**Mostrar:** NUCLEO → VP251 → par trançado com 120 Ω → VP251 → C3CAN → USB.
Abrir o diagrama no `README.md` ("Ligação com o C3CAN").

**Falar:**
- "Os dois nós usam o SN65HVD251 a 5 V. O TX entra direto com 3,3 V, e o RX
  passa por um divisor 1k/2k, porque nem o STM32 nem o ESP aguentam 5 V."
- **Problema M2:** "O CAN não funcionava. Parei a NUCLEO pelo SWD e forcei o
  PA12 em nível baixo nos registradores para prender o barramento em dominante
  e medir no multímetro: CANH = CANL = 1,08 V, então o driver do SN65HVD230
  estava morto. Troquei os dois lados para o VP251."
- **Problema M3:** "No dia 29 parou de novo. No osciloscópio (E0) o
  barramento estava perfeito: dominante 2,34 V diferencial, bit de 2 µs.
  Isolei o transceiver do ESP e sobrou o ESP32-C3: o GPIO4/6 tinha queimado
  com a exposição a 5 V de antes. Mudei o firmware do adaptador para o
  GPIO7/10."
- Bit timing, se ele perguntar: 170 MHz / 10 = 17 MHz; 1 + 27 + 6 = 34 tq →
  500 kbit/s; amostragem em 82,4 % (`Src/main.c:248`).

### Bloco 3 — Demonstração ao vivo (3 min)

| Passo | Ação | O que aparece | O que falar |
|---|---|---|---|
| 3.1 | Terminal B (`candump`) | `08FE6E..` (HRW) e `0CF004..` (EEC1) a cada 20 ms; `0C000021` (TSC1) a cada 10 ms | "A planta manda as rodas e o motor em J1939; a ECU responde com o TSC1, PGN 0, destino motor (0x00), origem 0x21." |
| 3.2 | Painel: cenário **Split μ** (ou *Wet exit*), piloto automático ligado, apertar **espaço** (placa de baixo μ) 2–3 vezes | gráfico slip × limite de torque; faixas de intervenção | "Slip passa de 12 %, a ECU corta o torque; solta abaixo de 8 %, mas não antes de 150 ms: é o timer one-shot `tmSlipHold`." |
| 3.3 | Painel: *Prazo do TSC1* e *ECU · temporização* | TSC1 atrasados = 0; C/R/jitter/CPU por tarefa | "Esses números vêm da placa pela VCP: o C de cada tarefa pelo DWT, sem preempção, e o R desde o tick que liberou." |
| 3.4 | Apertar o **B1** e depois apertar de novo | LED aceso / limite 0 %; depois volta | "ISR EXTI só carimba o tempo e notifica a tSafety. Latência máxima medida: 40 µs, contra um prazo de 5 ms." |
| 3.5 | Encostar o jumper **CANH–CANL** por ~1 s | painel acusa ECU sem resposta, depois volta | "Bus-off: TEC passa de 255, a ECU sai do barramento, espera 100 ms, religa e volta a error-active. Torque em 0 % o tempo todo (E4: 3 eventos, 3 recuperações)." |
| 3.6 *(se der tempo)* | Fechar o painel (Ctrl+C) e rodar o E9 (comandos abaixo) | "cmd atrasados" sobe; timeouts > 0 | "Prazo perdido de propósito: a tarefa de controle prende a CPU 120 ms a cada 2 s. A planta perde o TSC1, libera o torque, patina, e o pneu passa de 140 °C." |

Comandos do E9 (e **voltar** ao firmware normal depois):

```bash
make -C firmware/traction_ecu TEST=overrun flash
cd planta && python3 run_ensaio.py --name demo_e9 --scenario split_mu --slip-every 5 \
    --duration 30 --can-interface can0 --serial-port auto --reset-ecu --out /tmp/demo_e9
cd .. && make firmware flash
```

O E9 só começa a perder prazo depois de 10 s de uptime.

### Bloco 4 — Percorrer a cadeia no código (3 min)

Abrir na ordem, falando "um quadro HRW entra aqui e sai como TSC1 ali":

| # | Arquivo:linha | O que mostrar | Falar |
|---:|---|---|---|
| 1 | `firmware/traction_ecu/Core/Src/stm32g4xx_it.c:168` | `FDCAN1_IT0_IRQHandler` com `EcuDiag_IsrEnter/Exit` | "Cada handler é medido pelo DWT, tempo exclusivo." |
| 2 | `firmware/traction_ecu/Core/Src/can_driver.c:200` | `HAL_FDCAN_RxFifo0Callback`: PB10, timestamp TIM2 (`:231`), PA8, `xQueueSendFromISR` (`:241`), contador de perda (`:244`) | "A ISR só copia e enfileira. Nada de J1939 nem mutex aqui." |
| 3 | `firmware/traction_ecu/Core/Src/traction_ecu.c:384` | `CanRxTask`: `xQueueReceive` bloqueante, decodifica, `state_lock` | "Trabalho adiado. Prioridade 10 porque tem o menor prazo, 2,5 ms." |
| 4 | `firmware/traction_ecu/Core/Src/traction_ecu.c:261` | `state_lock/unlock` | "Mutex com herança, instrumentado: mede espera e posse. A maior posse vira o B da RTA." |
| 5 | `firmware/traction_ecu/Core/Src/traction_ecu.c:448` | `EstimatorTask`: `vTaskDelayUntil` (`:455`) + filtro (`:462`) | "`DelayUntil`, não `Delay`: período absoluto, sem deriva." |
| 6 | `firmware/traction_ecu/Core/Src/traction_ecu.c:479` | `ControlTask`: PB5 (`:491`), `data_valid` / `force_failsafe` (`:515–518`), `TractionControl_Step` (`:522`), `xTimerReset` (`:530`), `xQueueOverwrite` (`:556`), prazo perdido (`:571`) | "Aqui está o fail-safe: dado vencido > 50 ms, B1 ou bus-off → 0 %." |
| 7 | `firmware/traction_ecu/Core/Src/traction_control.c:37` | slip (`:52`), histerese (`:71–80`), PI (`:93–101`) | "12 % entra, 8 % sai; redução = 8 + 220·erro + integral." |
| 8 | `firmware/traction_ecu/Core/Src/traction_ecu.c:579` | `CanTxTask`: `xQueuePeek` + `J1939_EncodeTsc1` (`:601`) + `CanDriver_Send` | "Gatekeeper: só ela toca no TX do FDCAN." |
| 9 | `firmware/traction_ecu/Core/Src/can_driver.c:107` | `CanDriver_Send`: `ulTaskNotifyTake` com timeout (`:123`) | "Sem espera ocupada: se a FIFO estiver cheia, a tarefa dorme até a ISR de TX completo notificar." |

### Bloco 5 — Objetos do núcleo e por quê (1 min 30 s)

Abrir `analise/tarefas.md` (tabela de tarefas e de objetos) e falar a tabela:

| Objeto | Onde é criado | Por que esse e não outro |
|---|---|---|
| fila CAN de 32 | `Src/traction_ecu.c:308` | desacopla a ISR curta da decodificação; 110 quadros/s, rajada de 8 em 20 ms → 32 com folga; 0 perdas a 1 000/s |
| `state_mutex` | `:313` | herança de prioridade limita a inversão a uma seção crítica; o semáforo binário não tem herança |
| mailboxes (`xQueueOverwrite`) | `:309–310` | o consumidor só precisa do comando mais recente; o produtor nunca bloqueia |
| event group `ecu.events` | `:314` | estado do sistema lido por várias tarefas; setado também da ISR |
| notificações | `:1150`, `Src/can_driver.c:259/289` | receptor único conhecido; mais leve; `eSetBits` separa B1 de erro CAN |
| timer `tmSlipHold` | `:315` | retenção mínima de 150 ms sem precisar de uma tarefa a mais |
| anel SPSC 512 B (UART) | `Src/hil_uart_driver.c:125` / `:44` | a tHilRx periódica não precisa ser acordada por byte; a ISR não chama o kernel; 461 B no pior caso |

### Bloco 6 — Medição e RTA (2 min) — o critério de 20 %

1. **Como meço** (`firmware/traction_ecu/Core/Src/ecu_diag.c`):
   - C sem preempção: hooks `traceTASK_SWITCHED_IN/OUT`
     (`Inc/FreeRTOSConfig.h:186`) → `EcuDiag_TaskSwitchedIn/Out` (`:60`/`:66`).
   - R desde a liberação: hook de tick (`Src/app_freertos.c:91`) →
     `EcuDiag_OnTick` (`:75`) → `EcuDiag_RecordRelease` (`:142`).
   - ISRs: `EcuDiag_IsrEnter/Exit` (`:216`/`:227`), tempo exclusivo.
2. **Mostrar** `ensaios/2026-11-29_e8_carga/medicoes.md`: tabela de tarefas
   (n, C, R, J, seção crítica, pilha, CPU) e a RTA no fim.
3. **Fórmula** (escrever se tiver quadro):
   `R = C + B + S + Σ ⌈(R + Jj)/Tj⌉·Cj`, com C = 1,2 × C máx do DWT,
   B = 56,5 µs, ISRs incluídas e J = S das gatekeepers.
4. **Exemplo:** tTractionCtrl, C = 84, B = 56,5 → 140,5 → 1 131 → 1 300 →
   1 321 → **1 327 µs** ≤ 5 000. R medido: **161 µs**.
5. **Osciloscópio** (PDF, Tabela VI / Fig. 3): PB5 124 × 126 µs (DWT), jitter
   84 × 84 µs, ISR 13,4 (callback) × 17,0 µs (handler inteiro).
6. **Discrepância:** "R medido ≪ analítico porque a RTA soma o pior caso de
   tudo ao mesmo tempo: UART saturada (a ISR por byte sozinha come 16 %),
   margem de 20 % e B inteiro."

### Bloco 7 — Ensaios de falha (1 min)

Mostrar `ls ensaios/` e a Tabela V do PDF. Uma frase por ensaio:

- **E3** sensor mudo: TSC1 com 0 % em 58–66 ms (critério 50 + 20 + 10 = 80 ms).
- **E4** bus-off: 3 eventos, 3 recuperações.
- **E5** 1 000 quadros/s: 0 perdas.
- **E6** lixo na VCP: 29 CRC + 29 cabeçalho rejeitados, parser ressincroniza.
- **E8** 300 s de carga: 0 prazos perdidos, 30 002 TSC1 e 0 atrasados.
- **E9** prazo perdido: 26 perdidos, TSC1 de 131 ms, pneu superaquece.
- **E8 -O2:** CPU de 6,8 % para 3,5 %, C do controle de 69,5 para 40,9 µs.

### Bloco 8 — O que mudou do M2 para o M3 (1 min) — mostra que respondi a devolutiva

Abrir `docs/mudancas.md`, seção "M2 → M3", e passar pelos itens 1, 2, 2b e 4:

1. tHilRx periódica (o T da RTA era falso). Código: `Src/traction_ecu.c:1001`.
2. ISRs medidas (0x89). Código: `Src/stm32g4xx_it.c` + `Src/ecu_diag.c:216`.
3. UART pelos registradores + anel (27 → 5 µs). Código: `Src/hil_uart_driver.c:125`.
4. B sem o escalonador suspenso (0,9 ms → 56 µs). Código:
   `Src/traction_ecu.c:944` (comentário explica) e `:963` (`vTaskGetInfo`).
5. cangen agora passa pelo filtro, e o B1 foi apertado durante o E8.

### Bloco 9 — Fechamento (30 s)

"Todos os Must foram demonstrados na placa, R1–R11, com R medido ≤ R
analítico ≤ D. Os dois Should e um Could também. A matriz completa
requisito → modelo → código → ensaio está em `docs/rastreabilidade.md`. O que
eu faria diferente: medir as ISRs desde o M1, porque as duas maiores
correções só apareceram quando medi."

---

## 3. Mapa do código: "onde é feito X?"

Prefixo omitido nos caminhos do firmware: `firmware/traction_ecu/Core/`.

### Tarefas e objetos

| Pergunta | Arquivo:linha |
|---|---|
| Onde as tarefas são criadas? Que prioridade cada uma tem? | `Src/traction_ecu.c:303` (`TractionEcu_Create`), `:338–346`; prioridades `:71–79` |
| Onde as filas, mutex, event group e timer são criados? | `Src/traction_ecu.c:308–318` |
| Tamanho da fila CAN | `Src/traction_ecu.c:20` |
| Períodos e timeouts (5, 10, 20, 50, 100, 150 ms) | `Src/traction_ecu.c:24–69` |
| Onde o `main` inicia o kernel | `Src/main.c:114` (`osKernelInitialize`), `:137`, `:165` (`osKernelStart`) |
| tBootstrap (inicia UART/CAN depois do kernel) | `Src/main.c:368` → `Src/traction_ecu.c:362` (`TractionEcu_Start`) |
| tCanRx | `Src/traction_ecu.c:384` |
| tEstimator | `Src/traction_ecu.c:448` |
| tTractionCtrl | `Src/traction_ecu.c:479` |
| tCanTx | `Src/traction_ecu.c:579` |
| tSafety | `Src/traction_ecu.c:619` |
| tDiagnostics | `Src/traction_ecu.c:882` |
| tHilRx | `Src/traction_ecu.c:1001` |
| tHilCtrl | `Src/traction_ecu.c:1077` |
| tHilTx | `Src/traction_ecu.c:1116` |
| `vTaskDelayUntil` | `Src/traction_ecu.c:455`, `:486`, `:593`, `:892`, `:1013`, `:1085` |
| Mutex (tomar/soltar, instrumentado) | `Src/traction_ecu.c:261` / `:277` |
| Mailbox (`xQueueOverwrite`) | `Src/traction_ecu.c:556–557`; leitura `xQueuePeek` em `:597` |
| Event group: bits | `Inc/ecu_types.h:59–66` |
| Notificação do B1 (ISR) | `Src/traction_ecu.c:1142` (`BSP_PB_Callback`), `:1150` |
| Espera da notificação na tSafety | `Src/traction_ecu.c:626` |
| Debounce do B1 | `Src/traction_ecu.c:635` |
| Timer de software: reset e callback | `Src/traction_ecu.c:530` / `:1136` |
| Descarta o mais antigo e conta a perda (fila HIL) | `Src/traction_ecu.c:292` |
| Fail-safe: dado vencido / B1 / bus-off na entrada do controle | `Src/traction_ecu.c:515–518` |
| Sensor vencido (`SENSOR_STALE`) | `Src/traction_ecu.c:657–691` |
| Panic (estado fatal) | `Src/traction_ecu.c:1156` |
| Falha proposital do E9 | `Src/traction_ecu.c:541` (macro `ECU_TEST_OVERRUN`, `:57`) |
| LED de estado | `Src/traction_ecu.c:864` |

### Controle e J1939

| Pergunta | Arquivo:linha |
|---|---|
| Cálculo do slip | `Src/traction_control.c:52` |
| Limiares 12 % / 8 % e ganhos | `Src/traction_control.c:28–33` |
| Histerese (entra/sai) | `Src/traction_control.c:71–80` |
| PI da redução de torque | `Src/traction_control.c:86–101` |
| Fail-safe no controlador | `Src/traction_control.c:56` |
| Filtro do estimador (α = 0,35) | `Src/traction_ecu.c:462` |
| Montar/ler ID J1939 (PGN, SA) | `Src/j1939_codec.c:18` / `:37` |
| Decodificar HRW / EBC2 / EEC1 | `Src/j1939_codec.c:81` / `:54` / `:109` |
| Codificar TSC1 | `Src/j1939_codec.c:127` |
| PGNs | `Inc/j1939_codec.h:6–10` |
| EBC2 só como reserva do HRW | `Src/traction_ecu.c:408–413` |

### Drivers e ISRs

| Pergunta | Arquivo:linha |
|---|---|
| API do driver CAN (.h) | `Inc/can_driver.h` |
| Filtros de hardware | `Src/can_driver.c:23`, `:51–68` |
| Por que PEA/PED desligadas | `Src/can_driver.c:82` |
| ISR de RX do CAN | `Src/can_driver.c:200` |
| Envio sem espera ocupada (notificação + timeout) | `Src/can_driver.c:107`, `:123` |
| ISR de TX completo (notifica a tCanTx) | `Src/can_driver.c:252` |
| ISR de bus-off | `Src/can_driver.c:264` |
| Recuperação do bus-off (100 ms) | `Src/can_driver.c:171`, `:195` |
| Bit timing do CAN | `Src/main.c:248–251` |
| Handlers das ISRs (com medição) | `Src/stm32g4xx_it.c:168` (FDCAN IT0), `:182` (IT1), `:196` (EXTI B1), `:210` (TIM6), `:226` (LPUART1) |
| Prioridades NVIC do FDCAN | `Src/stm32g4xx_hal_msp.c:127–129` |
| ISR da UART pelos registradores | `Src/hil_uart_driver.c:125` |
| Anel SPSC (escrita na ISR / leitura na tarefa) | `Src/hil_uart_driver.c:137–152` / `:44` |
| Barreira de memória `__DMB` | `Src/hil_uart_driver.c:54`, `:150` |
| Baud 230 400 e tamanho do anel | `Inc/hil_uart_driver.h:14`, `:18`; reabertura em `Src/hil_uart_driver.c:64` |
| Envio pela UART com timeout | `Src/hil_uart_driver.c:88` |
| Parser HIL e CRC-16 | `Src/hil_protocol.c:42`, `:21` |

### Medição e configuração

| Pergunta | Arquivo:linha |
|---|---|
| Configuração do FreeRTOS | `Inc/FreeRTOSConfig.h:62–94` (preempção, tick, heap, mutex), `:144` (MAX_SYSCALL), `:169–187` (pilha, run-time stats, hooks) |
| Liga o DWT | `Src/ecu_diag.c:28` |
| C sem preempção (hooks de troca) | `Inc/FreeRTOSConfig.h:186–187` → `Src/ecu_diag.c:60`, `:66` |
| Início/fim do job (C e R) | `Src/ecu_diag.c:90` / `:113` |
| Hook de tick (instante da liberação) | `Src/app_freertos.c:91` → `Src/ecu_diag.c:75` |
| Jitter de liberação | `Src/ecu_diag.c:142`, `:169` |
| C exclusivo das ISRs | `Src/ecu_diag.c:216` / `:227` |
| Run-time stats (TIM2 1 MHz) | `Src/ecu_diag.c:274`; leitura por `vTaskGetInfo` em `Src/traction_ecu.c:944`, `:963` |
| High-water mark das pilhas | `Src/traction_ecu.c:904` |
| Hooks de malloc e de estouro de pilha | `Src/app_freertos.c:62`, `:77` |
| Pinos de trace PB10 / PB5 / PA8 | `Src/can_driver.c:210` e `:238`; `Src/traction_ecu.c:491` e `:558` |
| Fim a fim e prazo perdido | `Src/traction_ecu.c:565`, `:573` |
| Rodízio das mensagens de diagnóstico | `Src/traction_ecu.c:910` |
| Flag do build (-O2, overrun) na 0x89 | `Src/traction_ecu.c:845–853` |

### Fora do firmware

| Pergunta | Onde |
|---|---|
| RTA (fórmula, iteração) | `analise/rta.py:136` (`rta`), `:154` (`chain`, fim a fim) |
| RTA com os dados medidos | `analise/medicoes.py:255` (`rta_measured`) |
| Planilha RTA oficial | `analise/planilha_oficial.py`; resultado em `ensaios/2026-11-29_e8_carga/planilha_rta_oficial.pdf` |
| Teste de equivalência da RTA | `tests/test_rta.py` |
| Testes do firmware no host | `tests/test_firmware.c` (J1939, controle, HIL) |
| Tabela de tarefas, DM e desempates | `analise/tarefas.md` |
| Dimensionamento de filas e memória | `analise/filas_e_memoria.md` |
| Modelo dinâmico da planta | `planta/backend/dynamics.py` (pneu > 140 °C: `TYRE_OVERHEAT_C`) |
| Planta conta TSC1 atrasado (> 15 ms) e timeout (> 100 ms) | `planta/backend/engine.py:26–27` |
| Executor de ensaios (cangen, sensor mudo, lixo) | `planta/run_ensaio.py:91–105`, `:140–160` |
| Osciloscópio | `tools/osc_medir.py` |
| Diagramas SysML/UML | `modelo/svg/01_req.svg` … `08_sd_evento_B1.svg` (fonte `modelo/diagramas.py`) |
| Rastreabilidade | `docs/rastreabilidade.md` |
| Problemas e mudanças | `docs/mudancas.md` |

---

## 4. Diagramas para mostrar se ele pedir o modelo

| Diagrama | Arquivo | Mostra |
|---|---|---|
| Requisitos | `modelo/svg/01_req.svg` | RT1–RT5 e F1–F9 |
| BDD | `modelo/svg/02_bdd.svg` | blocos: firmware, drivers, planta |
| IBD | `modelo/svg/03_ibd.svg` | fluxos CAN e VCP (é a Fig. 1 do relatório) |
| Máquina de estados do controle | `modelo/svg/04_stm_tTractionCtrl.svg` | inativo / ativo / retenção / fail-safe |
| Máquina de estados da tSafety | `modelo/svg/05_stm_tSafety.svg` | B1, bus-off, dado vencido |
| Máquina de estados da tHilRx | `modelo/svg/06_stm_tHilRx.svg` | periódica (M3) |
| Sequência da cadeia | `modelo/svg/07_sd_cadeia_principal.svg` | ISR → fila → tCanRx → ... → TSC1 |
| Sequência do B1 | `modelo/svg/08_sd_evento_B1.svg` | EXTI → notificação → tSafety |

---

## 5. Números na ponta da língua

| O quê | Valor | Fonte |
|---|---|---|
| Prazos perdidos no E8 (300 s, carga máxima) | 0 em 60 200 jobs do controle | `ensaios/2026-11-29_e8_carga/medicoes.md` |
| TSC1 recebidos / atrasados | 30 002 / 0; maior intervalo 14,6 ms | idem |
| R da tTractionCtrl: medido × analítico × D | 0,161 × 1,327 × 5 ms | idem |
| C máx da tTractionCtrl (-O0 / -O2) | 69,5 / 40,9 µs | E8 / E8_O2 |
| Maior seção crítica (B) | 56,5 µs | 0x86 |
| ISR FDCAN (DWT / osciloscópio) | 17,0 / 13,4 µs | 0x89 / PB10 |
| ISR LPUART (antes / depois do M3) | ~27 / 5,7 µs | `docs/mudancas.md` |
| B1 → tSafety | 40 µs máx (D = 5 ms) | 0x82 |
| CPU (-O0 / -O2) | 6,8 % / 3,5 % | 0x84 |
| Utilização da RTA (com margem e ISRs) | 31 % (ISRs 20 %) | `medicoes.md` |
| Heap livre mínimo | 5 000 de 16 384 B | 0x82 |
| Maior uso de pilha | 55,2 % (tCanTx) | 0x82 |
| Fim a fim ISR → fim do controle | 5,07 ms (TIM2), 5,00 ms (PA8) | 0x83 / osciloscópio |
| Jitter do período de 5 ms | 84 µs | PB5 e TIM2 |
| E3: perda de sensor → 0 % | 58–66 ms (≤ 80 ms) | E3 |
| Barramento | 500 kbit/s, bit 2,0 µs, dominante 2,34 V | E0 |
| Nota do M2 | 95 (medições 15/20) | devolutiva |

---

## 6. Se der problema na demonstração

| Sintoma | O que fazer |
|---|---|
| `candump` não mostra nada | `./tools/c3can_down.sh && ./tools/c3can_up.sh`. Depois de replug, um `slcand` velho pode ter ficado, e o udev `esp-tin@` reabre o ESP a 250k. O `c3can_up.sh` para esse serviço. |
| Aparece só o TSC1, sem HRW | a planta não está rodando ou não abriu o `can0`; reinicie o Terminal A |
| ECU transmite sem ACK (TEC sobe) | conferir o GND comum, os 120 Ω (≈ 60 Ω entre CANH e CANL) e o 5 V dos dois VP251 |
| VCP não abre | `ls /dev/serial/by-id/`: use o `*STMicroelectronics*-if02`; feche outro programa com a porta aberta |
| Ficou o firmware do E9 gravado | `make firmware flash` |
| Nada funciona | mostrar o vídeo (https://www.youtube.com/watch?v=EkHBO0_eMU0) e os ensaios gravados (`ensaios/2026-11-29_*`), que têm os dados brutos. Plano B sem CAN: `make firmware-hil flash-hil` e `run_dashboard.py --actuator hil --serial-port …` |

---

## 7. Perguntas difíceis: resposta de uma linha + onde apontar

| Pergunta | Resposta curta | Apontar |
|---|---|---|
| Por que a tSafety acima do controle? | mesmo D; desempate pela consequência: o fail-safe não espera o controle; custo para o controle de ~70 µs | `analise/tarefas.md`, `docs/m3/arguicao.md` §1 |
| Por que o escalonador suspenso era B? | bloqueio vindo de uma tarefa de prioridade menor (tDiagnostics); tirei com `vTaskGetInfo` | `Src/traction_ecu.c:937–963` |
| O que muda em -O2? | C cai (~40 %), tempo de linha e períodos não; RTA vale para o build entregue; `volatile` | E8_O2, `docs/m3/arguicao.md` §3 |
| Como mede a ISR no osciloscópio? | PB10 alto no callback; largura positiva com estatística; o DWT mede o handler inteiro | `Src/can_driver.c:210`, `tools/osc_medir.py` |
| E se perder o prazo? | TSC1 velho → atrasado → > 100 ms a planta solta o torque → patina → pneu > 140 °C | E9 |
| Por que mutex e não semáforo? | herança de prioridade | `Src/traction_ecu.c:313` |
| Por que fila de 32? | 110 quadros/s, rajada de 8 em 20 ms, blackout de 50 ms → 22 → 32; 0 perdas a 1 000/s | `analise/filas_e_memoria.md` |
| WCET medido é seguro? | não; margem de 20 %, ensaio longo, ramos de falha exercitados; análise estática daria limite seguro | relatório, "Limitações" |
| O que é J = S? | gatekeeper que se suspende pode liberar o próximo job colado; modelado como jitter (Chen et al., 2019) | `analise/rta.py` |
| Onde fica o trabalho adiado? | tCanRx (J1939 + mutex) | `Src/traction_ecu.c:384` |
| Por que a tHilRx é periódica? | por byte o T era falso (3 400/s); periódica tem T exato e CPU menor | `Src/traction_ecu.c:29–34` (comentário) |
| E o airbag? | extra numa branch separada, não gravado nem medido; não faz parte da entrega | branch `extra-airbag` |
