# Ensaios de bancada

Guarde aqui logs CAN, CSV da planta, capturas do analisador lógico e fotos.
Cada evidência deve registrar: versão/commit do firmware, cenário, carga,
duração, taxas CAN/HIL e o critério objetivo de aprovação.

## M3 — roteiro de bancada (entrega final)

Mesmo executor (`planta/run_ensaio.py`), firmware do M3 (tHilRx periódica,
ISRs medidas pela 0x89). Todos pelo caminho CAN, com reset da ECU antes de
cada ensaio. O `cangen` usa o PGN do EBC2 (0xFEBF) com origem 0xFE e dados
"não disponível" (0xFF…): o quadro **passa pelo filtro do FDCAN**, gera ISR,
ocupa a fila e a tCanRx, e é descartado no decodificador. No M2 o `cangen`
usava 0x18FFAA00, rejeitado pelo filtro de hardware; por isso a ECU via só os
110 quadros/s nominais.

```bash
make firmware flash && ./tools/c3can_up.sh && python3 tools/can_smoke_check.py
cd planta
CARGA="-g 2 -e -I 18FEBFFE -L 8 -D FFFFFFFFFFFFFFFF"      # 500 quadros/s extras

# E1 e E2 — sem slip e degrau de baixo μ (60 s cada)
python3 run_ensaio.py --name e1_launch --scenario launch --throttle 40 --duration 60 \
    --can-interface can0 --serial-port auto --reset-ecu
python3 run_ensaio.py --name e2_baixo_mu --scenario wet_exit --slip-every 6 --duration 60 \
    --can-interface can0 --serial-port auto --reset-ecu

# E8 — carga combinada: split μ + baixo μ a cada 5 s + cangen 500/s desde 30 s
#      + B1 apertado ~10 vezes; osciloscópio em paralelo (outro terminal)
python3 run_ensaio.py --name e8_carga --scenario split_mu --slip-every 5 --duration 300 \
    --cangen "$CARGA" --cangen-from 30 --can-interface can0 --serial-port auto --reset-ecu
~/Documents/Projects/hantek/.venv/bin/python ../tools/osc_medir.py \
    ../ensaios/<data>_e8_carga --frames 3000 --probe 10

# E3 — sensor mudo: a planta para HRW/EEC1/EBC2 por 0,5 s a cada 5 s
python3 run_ensaio.py --name e3_sensor_mudo --scenario launch --throttle 40 --duration 60 \
    --mute-can-every 5 --mute-can-for 0.5 --can-interface can0 --serial-port auto --reset-ecu
# E4 — bus-off: encostar CANH em CANL por ~1 s, 3 vezes, durante o ensaio
python3 run_ensaio.py --name e4_bus_off --scenario launch --throttle 40 --duration 60 \
    --can-interface can0 --serial-port auto --reset-ecu
# E5 — rajada: cangen a 1 000 quadros/s (-g 1); com -g 0 o próprio C3CAN satura e atrasa o tráfego da planta
python3 run_ensaio.py --name e5_rajada_can --scenario wet_exit --slip-every 6 --duration 60 \
    --cangen "-g 1 -e -I 18FEBFFE -L 8 -D FFFFFFFFFFFFFFFF -p 10" --cangen-from 15 \
    --can-interface can0 --serial-port auto --reset-ecu
# E6 — lixo na VCP: 64 B aleatórios + quadro com CRC errado + cabeçalho inválido a cada 2 s
python3 run_ensaio.py --name e6_lixo_vcp --scenario wet_exit --slip-every 6 --duration 60 \
    --garbage-every 2 --can-interface can0 --serial-port auto --reset-ecu

# E9 — prazo perdido proposital (tTractionCtrl prende a CPU 120 ms a cada 2 s)
cd .. && make -C firmware/traction_ecu TEST=overrun flash && cd planta
python3 run_ensaio.py --name e9_prazo_perdido --scenario split_mu --slip-every 5 --duration 60 \
    --can-interface can0 --serial-port auto --reset-ecu

# E8 em -O2 (mesma carga, 120 s) + osciloscópio
cd .. && make -C firmware/traction_ecu OPT=-O2 flash && cd planta
python3 run_ensaio.py --name e8_carga_O2 --scenario split_mu --slip-every 5 --duration 120 \
    --cangen "$CARGA" --cangen-from 10 --can-interface can0 --serial-port auto --reset-ecu

# volta ao firmware normal e gera tudo
cd .. && make firmware flash
python3 analise/medicoes.py ensaios/<data>_*
python3 analise/planilha_oficial.py ensaios/<data>_e8_carga
make m3
```

Critérios: E3 — TSC1 com limite 0 % em ≤ 50 + 20 + 10 ms depois do último
HRW; E4 — `bus_off_events` = `bus_off_recoveries`, TEC/REC voltam a 0, torque
0 % durante o bus-off; E5 — `can_rx_losses` = 0 (ou explicado pela taxa);
E6 — `hil_rx_crc_errors` e `hil_rx_header_errors` sobem e a planta continua
sendo lida (`hil_rx_frames_ok` cresce, sem timeout da 0x81); E9 — prazos de 5 ms
perdidos > 0, TSC1 atrasados e timeouts na planta, flag `FLAG_ECU_TIMEOUT`.

## M2 — roteiro de bancada

Cada ensaio vira uma pasta `ensaios/<data>_<nome>/` gerada por
`planta/run_ensaio.py`: `plant.csv` (100 Hz), `ecu.jsonl` (mensagens
0x82–0x86 da ECU), `summary.json` (visão da planta) e `meta.json` (commit e
argumentos). `analise/medicoes.py <pasta>` gera as tabelas e `make m2` gera o PDF.

```bash
# 0. camada física (SN65HVD251 nos dois nós, ver README): 4/4 OK
make smoke-test flash-smoke && ./tools/c3can_up.sh && python3 tools/can_smoke_check.py

# 1. firmware da ECU — CAN (padrão) ou plano B pela VCP
make firmware flash            # ou: make firmware-hil flash-hil
./tools/c3can_up.sh            # só no caminho CAN
cd planta
LINK="--can-interface can0"    # plano B: LINK="--actuator hil"

# 2. E1 — sem slip (60 s)
python3 run_ensaio.py --name e1_launch --scenario launch --throttle 40 --duration 60 \
    $LINK --serial-port auto --reset-ecu

# 3. E2 — malha fechada com degrau de baixo μ (vai para "ensaio_malha")
python3 run_ensaio.py --name e2_baixo_mu --scenario wet_exit --slip-every 6 --duration 60 \
    $LINK --serial-port auto --reset-ecu
#    no caminho CAN, em outro terminal durante o ensaio:
#    candump -L can0 > ../ensaios/<data>_e2_baixo_mu/candump.log   (10 s bastam)

# 4. E8 — carga combinada (vai para "ensaio_principal"): split μ + piloto
#    automático + eventos de baixo μ + B1 apertado ~10 vezes + rajada cangen
cangen can0 -g 2 -I 18FFAA00 -L 8 -e &           # só no caminho CAN
python3 run_ensaio.py --name e8_carga --scenario split_mu --slip-every 5 --duration 300 \
    $LINK --serial-port auto --reset-ecu
kill %1

# 5. tabelas e PDF
python3 ../analise/medicoes.py ../ensaios/<data>_e8_carga
#    edite docs/m2/config.json (ensaio_principal, ensaio_malha) e:
cd .. && make m2
```

Sempre resete a placa antes do ensaio (`--reset-ecu` ou o botão RESET): a
ECU acumula os máximos desde o boot. Aperte o B1 durante o E8 para medir a
latência do evento esporádico e o bounce (bordas × acionamentos aceitos).

### Osciloscópio (durante o E8)

| Sinal | Pino NUCLEO | O que mede |
|---|---|---|
| PB10 `TRACE_ISR` | D6 (CN9) | duração da ISR FDCAN RX → C da ISR na RTA (só no caminho CAN) |
| PB5 `TRACE_CTRL` | D4 (CN9) | tTractionCtrl do início ao fim; período de 5 ms → jitter |
| PA8 `TRACE_E2E` | D7 (CN9) | chegada do dado de roda (ISR FDCAN ou 0x01 na tHilRx) → fim do controle |

Use as estatísticas do osciloscópio (largura +, máximo, nº de amostras) e
persistência para o jitter (dispare na borda de subida de PB5 e meça o
espalhamento da borda seguinte). Salve as telas como `osc_<sinal>.png` na
pasta do ensaio e anote os números em `osciloscopio.json`, por exemplo:

```json
{"PB5 largura máx (tTractionCtrl)": "38,4 µs (n = 1000)",
 "PB5 jitter do período": "± 3 µs",
 "PA8 largura máx (fim a fim)": "1,92 ms (n = 1000)",
 "PB10 largura máx (ISR FDCAN)": "6,1 µs (n = 1000)"}
```

Fotos da bancada com nome `foto_*.jpg` entram no PDF do M2.

## Como gerar as evidências

```bash
# log CAN bruto (formato candump, reproduzível com canplayer)
candump -L can0 > ensaios/<data>_<cenario>.log

# CSV a 100 Hz da planta: velocidades, slip, limite TSC1, idade do TSC1,
# flags da planta, temperatura dos pneus
cd planta && python3 run_dashboard.py --can-interface can0 \
    --serial-port /dev/serial/by-id/usb-STMicroelectronics_*-if02 \
    --csv ../ensaios/<data>_<cenario>.csv

# carga extra no barramento para o pior caso da fila CAN
cangen can0 -g 2 -I 18FFAA00 -L 8 -e      # 500 frames/s de ID estendido não filtrado
```

## Roteiro mínimo

| # | Ensaio | Como provocar | Critério |
|---:|---|---|---|
| 0 | camada física CAN | `firmware/can_smoke_test` + `tools/can_smoke_check.py` | 4/4 OK, TEC = REC = 0 |
| 1 | operação sem slip | cenário *Launch*, acelerador 40 % | TC inativo, TSC1 com override desabilitado |
| 2 | degrau de baixo μ | espaço / "Placa de gelo" | entra ≥ 12 %, sai ≤ 8 %, retenção ≥ 150 ms |
| 3 | perda de HRW/EBC2 > 50 ms | `tools/c3can_down.sh` com a VCP conectada | flag `SENSOR_STALE` e limite 0 % na mensagem 0x81 em ≤ 50 ms + 20 ms |
| 4 | bus-off | curto momentâneo CANH–CANL | torque 0 %, religa após 100 ms, `bus_off_recoveries` incrementa |
| 5 | rajada na fila CAN | `cangen` acima | `can_rx_losses` = 0 (ou explicado) |
| 6 | CRC HIL inválido | injetar bytes na VCP | parser ressincroniza, `crc_errors` sobe e volta a receber |
| 7 | B1 | apertar B1 várias vezes | latência ≤ 5 ms (D da tSafety), inibição alterna |
| 8 | carga combinada máxima | *Split μ* + piloto automático + `cangen` | WCET, jitter, heap, pilhas e CPU registrados; sem prazo perdido |
| 9 | prazo perdido proposital | aumentar `CONTROL_PERIOD_MS` ou travar a CPU num ramo de teste | planta conta TSC1 atrasados e o pneu superaquece |
