# ECU de controle de tração — NUCLEO-G431RB + FreeRTOS

Firmware de uma ECU de controle de tração em uma NUCLEO-G431RB com
FreeRTOS/CMSIS-RTOS v2. A planta virtual (Python) roda no PC, publica as
velocidades das rodas e do motor por CAN/J1939 através do adaptador **C3CAN**
(ESP32-C3, SLCAN/SocketCAN) e recebe da ECU o limite de torque TSC1. Um canal
HIL de supervisão pela VCP do ST-LINK (LPUART1) traz diagnóstico, WCET,
jitter, pilhas e uso de CPU medidos na placa.

| Pasta | Conteúdo |
|---|---|
| `firmware/traction_ecu/` | projeto STM32CubeIDE completo da ECU (inclui o `.ioc`) |
| `firmware/can_smoke_test/` | cópia do projeto que só testa o hardware CAN (heartbeat a cada 5 s + eco) |
| `planta/` | planta virtual Python, painel web, protocolo HIL e parâmetros com fontes |
| `modelo/` | diagramas SysML/UML |
| `analise/` | tarefas, RTA, dimensionamento de filas e memória |
| `ensaios/` | um diretório por ensaio: CSV da planta, mensagens da ECU, `candump`, medições |
| `docs/` | rastreabilidade, `mudancas.md`, proposta M0 (`propostagf.pdf`), M1, M2 e relatório final (`M3_Relatorio_Final.pdf`), modelos e planilha RTA do professor |
| `tests/` | testes de host (controlador, J1939, protocolo HIL) |
| `tools/` | scripts do PC: subir o C3CAN, conferir o teste de fumaça, medir no osciloscópio |

`simulador/` é o painel React antigo, substituído por `planta/` (ver
`simulador/README.md`).

## Hardware e pinagem

| Função | Pino NUCLEO | Observação |
|---|---:|---|
| FDCAN1 RX | PA11 (CN10-14) | saída RX/CRX do transceiver |
| FDCAN1 TX | PA12 (CN10-12) | entrada TX/CTX do transceiver |
| VCP RX/TX | PA2/PA3 | LPUART1 ligada ao ST-LINK VCP |
| Botão B1 | PC13 | evento esporádico real (EXTI → notificação) |
| LED LD2 | PA5 | normal / intervenção / falha |
| TRACE_ISR | PB10 | duração da ISR FDCAN |
| TRACE_CTRL | PB5 | duração da tarefa de controle |
| TRACE_E2E | PA8 | chegada HRW/EBC2 na ISR → fim do controle |

### Ligação com o C3CAN (montagem validada no M2)

Os dois nós usam o mesmo transceiver, o **SN65HVD251 (VP251)**, alimentado em
**5 V**. A entrada D aceita os 3,3 V do MCU direto (nível TTL, VIH ≥ 2 V); a saída
R vai a 5 V e passa por um divisor 1 kΩ/2 kΩ (5 V × 2/3 = 3,33 V) antes do pino
de RX, porque nem o ESP32-C3 nem a NUCLEO devem receber 5 V.

```text
 NUCLEO-G431RB         SN65HVD251 (5 V)                               SN65HVD251 (5 V)      C3CAN (ESP32-C3)
 PA12 FDCAN1_TX ─────► 1 D                                            D 1 ◄───── GPIO7 TWAI_TX
 PA11 FDCAN1_RX ◄─┬─1k─ 4 R      7 CANH ────── par trançado ────── CANH 7      R 4 ─1k─┬─► GPIO10 TWAI_RX
                  2k              6 CANL ──────────────────────────── CANL 6              2k
                  ┴ GND           8 Rs ─ GND                     GND ─ Rs 8               ┴ GND
 5V (CN6) ─────────── 3 VCC + 100 nF            120 Ω       120 Ω            VCC 3 ─── 5V da placa do ESP
 GND ──────────────── 2 GND ─────────────────── GND comum ──────────────── GND 2 ─── GND      USB ─► PC
```

- C3CAN: TX no **GPIO7** e RX no **GPIO10** desde 29/11 (os GPIO4/GPIO6 do
  ESP32-C3 pararam de funcionar; ver `docs/mudancas.md`).
- Terminação de 120 Ω nas **duas** pontas: com tudo desligado, CANH–CANL ≈ 60 Ω.
- Rs (pino 8) no GND = modo de alta velocidade; acima de ~0,75·VCC o chip entra
  em standby e para de transmitir.
- GND comum entre a NUCLEO, os transceivers e o C3CAN (as duas placas no mesmo PC).
- Bitrate 500 kbit/s nos dois lados (`-s6` no C3CAN, `./tools/c3can_up.sh`).
- O C3CAN e a VCP da NUCLEO aparecem ambos como `/dev/ttyACM*`; use os nomes
  estáveis de `/dev/serial/by-id/` (`*Espressif*` = C3CAN,
  `*STMicroelectronics*` = NUCLEO).
- Histórico: a proposta citava SN65HVD230 (3,3 V) na NUCLEO e o C3CAN usava um
  MCP2551. Na bancada do M2 o SN65HVD230 do lado da NUCLEO estava com o driver de
  CANH sem saída (recebia, mas não transmitia) e o MCP2551 a 5 V ligado direto ao
  ESP32-C3 era um risco ao GPIO; os dois lados passaram para o SN65HVD251 com o
  divisor acima. Diagnóstico em `docs/mudancas.md`.

## Passo 1 — validar o circuito CAN (teste de fumaça)

```bash
make smoke-test flash-smoke          # ou importe firmware/can_smoke_test no CubeIDE
./tools/c3can_up.sh                  # cria can0 a 500 kbit/s a partir do C3CAN
candump -tz can0                     # em outro terminal: deve aparecer a cada 5 s
#   can0  123       [8]  00 00 00 01 00 05 CA FE
#   can0  18FF5021  [8]  00 00 00 01 00 05 CA FE
cansend can0 321#DEADBEEF            # a NUCLEO devolve 322#DEADBEEF
python3 tools/can_smoke_check.py     # faz tudo isso sozinho e diz OK/FALHA
```

A VCP da NUCLEO com o `can_smoke_test` (115200 8N1, ex.: `picocom -b 115200 /dev/serial/by-id/usb-STM*`)
mostra cada envio com **ACK ok** ou **SEM ACK**, os contadores TEC/REC, o
último código de erro (ACK, STUFF, FORM, BIT0/1, CRC) e uma dica quando
ninguém confirma o frame. B1 envia um heartbeat na hora. Detalhes em
`firmware/can_smoke_test/README.md`.

## Passo 2 — ECU de controle de tração + planta

```bash
make firmware flash                  # grava firmware/traction_ecu
./tools/c3can_up.sh
cd planta
python3 run_dashboard.py --can-interface can0 \
    --serial-port /dev/serial/by-id/usb-STMicroelectronics_*-if02 \
    --csv ../ensaios/wet_exit.csv
```

Sem hardware, `python3 run_dashboard.py` roda com uma ECU virtual que usa os
mesmos limiares (12 % / 8 %).

**Plano B sem barramento CAN:** `make firmware-hil flash-hil` grava a variante em
que as velocidades chegam no quadro de planta 0x01 pela VCP e o comando volta na
0x81; rode a planta com `--actuator hil --serial-port …` (sem `--can-interface`).
Tarefas, objetos do núcleo e medições são os mesmos; só a entrada e a saída mudam. O painel abre em `http://127.0.0.1:8765` e não
precisa de Node nem de internet. Veja `planta/README.md`.

## Configuração do CubeMX

- HSE 24 MHz; PLL M=6, N=85, R=2 → SYSCLK/HCLK/APB a 170 MHz.
- Timebase HAL em TIM6; SysTick fica com o FreeRTOS.
- FreeRTOS CMSIS_V2, preemptivo, tick 1 kHz, time slicing desabilitado.
- `heap_4` 16 KiB; hooks de malloc e estouro de pilha (método 2).
- FDCAN1 clássico 500 kbit/s: kernel PCLK1 170 MHz, prescaler 10,
  TSEG1 27, TSEG2 6, SJW 4 (34 tq, ponto de amostragem 82,4 %).
- FDCAN1 IT0 (RX) prioridade 6; IT1 (warning/passive/bus-off) prioridade 7;
  EXTI B1 5; LPUART1 7. Todas ≥ `configLIBRARY_MAX_SYSCALL_INTERRUPT_PRIORITY` (5).
- LPUART1/VCP por interrupção: o CubeMX abre a 115200 e `HilUart_Start()` reabre a
  **230400 8N1** (`HIL_UART_BAUD`, ver `docs/mudancas.md`). O `can_smoke_test` fica em 115200.
- TIM2 livre a 1 MHz: timestamps, jitter e run-time stats.

## Fluxo funcional

```text
planta Python ─SocketCAN─► C3CAN ─CAN 500k/J1939─► FDCAN1 ISR ─► fila CAN (32)
   ▲                                                   │
   │                                     tCanRx: HRW (EBC2 só como fallback), EEC1
   │                                                   ▼
   │                         tEstimator 5 ms ─► tTractionCtrl 5 ms ─► mailbox
   │                                                   │
   └───────────── TSC1 10 ms ◄── tCanTx (gatekeeper) ◄─┘

planta ◄─VCP/LPUART1 230400─► tHilRx / tHilCtrl / tHilTx  (CRC-16, 0x01, 0x81–0x86)
B1/PC13 EXTI ─► xTaskNotifyFromISR ─► tSafety (inibição manual, bus-off, dados vencidos)
```

- RX: HRW (PGN 65134, 20 ms) é a fonte principal; EBC2 (PGN 65215, 100 ms)
  só alimenta o controle se o HRW estiver vencido (seus campos relativos
  saturam em ±7,8 km/h); EEC1 (PGN 61444, 20 ms) traz demanda e torque.
- TX: TSC1 (PGN 0, destino 0x00, origem 0x21) a cada 10 ms; PGN proprietário
  0xFF20 com estado resumido a cada 100 ms.
- Controle: entra com slip ≥ 12 %, sai com ≤ 8 %, retenção mínima de 150 ms
  por timer one-shot. Dados de roda vencidos (> 50 ms), bus-off ou inibição
  manual → limite de torque 0 %.
- Bus-off: a ECU fica fora do barramento por 100 ms e então religa o FDCAN
  (sequência de 128 × 11 bits recessivos); o torque fica em 0 % até voltar a
  error-active.
- Subconjunto J1939 de bancada: sem address claim nem transport protocol.

## Compilação e testes

Com `arm-none-eabi-gcc` no `PATH` (STM32CubeIDE ou STM32CubeCLT):

```bash
make firmware      # firmware/traction_ecu/build/traction_ecu.elf
make smoke-test    # firmware/can_smoke_test/build/can_smoke_test.elf
make flash         # grava via STM32_Programmer_CLI (ST-LINK)
make test          # testes C de host + testes da planta
make m2            # PDF do M2 a partir dos ensaios de docs/m2/config.json
```

Os Makefiles de linha de comando (`firmware/stm32g431.mk`) não dependem da
pasta `Debug/` gerada pelo CubeIDE, então funcionam a partir de um clone
limpo. No CubeIDE: *File → Import → Existing Projects into Workspace* e
selecione `firmware/traction_ecu` (e, se quiser, `firmware/can_smoke_test`).

## Código de terceiros

- STM32CubeG4 HAL, CMSIS e BSP NUCLEO — STMicroelectronics, licença BSD-3/Apache-2.0
  (arquivos `LICENSE` em `Drivers/`).
- FreeRTOS V10.3.1 + CMSIS-RTOS v2 — Amazon/ARM, licença MIT/Apache-2.0
  (`Middlewares/Third_Party/FreeRTOS`).
- Firmware do C3CAN — projeto próprio separado (ESP-IDF), usado apenas como
  ferramenta de bancada.

## Entrega final (M3)

Vídeo do M3 (demonstração final): https://www.youtube.com/watch?v=EkHBO0_eMU0

- Relatório: `docs/M3_Relatorio_Final.pdf` (modelo de artigo do professor),
  gerado por `make m3` a partir dos ensaios de `docs/m3/config.json`
  (`pip install -r docs/m3/requirements.txt`: python-docx, cairosvg, openpyxl;
  LibreOffice para o PDF).
- Ensaios E1–E9 do M3: roteiro em `ensaios/README.md`.
- RTA na planilha oficial: `python3 analise/planilha_oficial.py ensaios/<E8>`.
- Osciloscópio (Hantek 6074BE, CH1 PB10, CH2 PB5, CH3 PA8):
  `~/Documents/Projects/hantek/.venv/bin/python tools/osc_medir.py ensaios/<E8>`.
- Variantes: `make firmware-O2` (comparação de C) e `make firmware-overrun`
  (E9, prazo perdido proposital; nunca use nos outros ensaios).
- Mudanças do M2 para o M3: `docs/mudancas.md`; matriz completa:
  `docs/rastreabilidade.md`.

## Ensaios e medições (M2)

Vídeo do M2 (cadeia CAN em malha fechada, B1 e medições): https://youtu.be/QzAn1EuN1Sk

```bash
cd planta
python3 run_ensaio.py --name e8_carga --scenario split_mu --slip-every 5 \
    --duration 300 --can-interface can0 --serial-port auto --reset-ecu
python3 ../analise/medicoes.py ../ensaios/<data>_e8_carga   # tabelas + RTA medida
cd .. && make m2                                             # docs/M2_Integracao_e_Medicoes.pdf
```

A ECU mede na placa, e manda pela VCP, o C de cada tarefa sem preempção (DWT +
hooks de troca de contexto), o R desde a liberação, o jitter, o bloqueio no
mutex, as pilhas, o heap e a CPU por tarefa (mensagens 0x82–0x86, ver
`planta/PROTOCOLO_HIL.md`). Roteiro completo, inclusive o osciloscópio, em
`ensaios/README.md`.
