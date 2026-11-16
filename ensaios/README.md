# Ensaios de bancada

Guarde aqui logs CAN, CSV da planta, capturas do analisador lógico e fotos.
Cada evidência deve registrar: versão/commit do firmware, cenário, carga,
duração, taxas CAN/HIL e o critério objetivo de aprovação.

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
