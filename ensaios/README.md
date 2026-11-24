# Ensaios de bancada

Guarde aqui logs CAN, CSV da planta, capturas do analisador lógico e fotos.
Cada evidência deve registrar: versão/commit do firmware, cenário, carga,
duração, taxas CAN/HIL e o critério objetivo de aprovação.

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
