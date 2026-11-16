# Planta virtual — Vortex TCS Lab

Planta veicular de quatro rodas a 100 Hz e painel de engenharia no
navegador. Só precisa de Python 3.10+ (o `pyserial` é opcional, para a VCP).
Não usa Node, build nem internet.

```bash
cd planta
python3 run_dashboard.py                      # ECU virtual, abre http://127.0.0.1:8765
python3 run_dashboard.py --can-interface can0 # NUCLEO pela rede CAN (C3CAN)
python3 run_dashboard.py --can-interface can0 \
    --serial-port /dev/serial/by-id/usb-STMicroelectronics_*-if02 \
    --csv ../ensaios/split_mu_01.csv          # + VCP (diagnóstico) + CSV a 100 Hz
python3 -m pip install -r requirements.txt    # só se for usar --serial-port
```

Para criar `can0` a partir do C3CAN: `../tools/c3can_up.sh`.

## O painel

- **Pista animada** vista de cima: o asfalto muda com o μ de cada lado
  (seco, molhado com reflexos e chuva, gelo), as rodas giram com a velocidade
  real de cada roda, o pneu muda de cor com a temperatura da banda, sai
  fumaça/spray e ficam marcas de borracha quando há patinação, a pista curva
  conforme a taxa de guinada, aparecem pulsos ciano quando o controle de
  tração atua e chamas no escapamento quando o TSC1 corta torque.
- **Barramento CAN animado**: cada HRW/EEC1/EBC2 vai da planta para a ECU e
  cada TSC1 volta, com a taxa real de cada mensagem.
- **Prazo do TSC1**: intervalo entre comandos (T = 10 ms, atraso > 15 ms,
  timeout > 100 ms) visto pela planta.
- **ECU · temporização**: tempo de execução, jitter, CPU e pilha por tarefa,
  latência fim a fim e prazos perdidos, medidos na NUCLEO (mensagens 0x82–0x84).
- **Piloto automático**: volta de 3 km com retas, frenagens e curvas lentas;
  as saídas de curva com acelerador cheio exigem o controle de tração. Mexer
  em acelerador/freio/volante (ou ↑ ↓ ← →) assume o controle; espaço injeta a
  placa de gelo (evento esporádico).

## Modelo

`backend/dynamics.py` — dinâmica longitudinal com transferência de carga,
limite de aderência por roda, slip, arrasto, resistência ao rolamento,
downforce, esterço, suspensão e modelo térmico do pneu. Parâmetros e fontes em
`PARAMETROS.md`.

- **Evento esporádico (flag)**: placa de baixo μ (0,20) nas rodas motrizes.
- **Falha física**: banda de rodagem acima de 140 °C perde 30 % de μ até
  esfriar a 110 °C.
- **Degradação por prazo perdido**: sem TSC1 por mais de 100 ms a planta
  aplica a demanda do motorista sem limite → patinação → superaquecimento.
- O limite TSC1 é um **teto** de torque (modo de limite do J1939), não um
  fator que multiplica o pedal.

## Mensagens CAN (vistas pela ECU)

| Dir. | PGN | Nome | Período | Uso |
|---|---:|---|---:|---|
| RX | 65134 / `0xFE6E` | HRW | 20 ms | velocidades FL/FR/RL/RR, 1/256 km/h — fonte principal |
| RX | 65215 / `0xFEBF` | EBC2 | 100 ms | fallback quando o HRW vence |
| RX | 61444 / `0xF004` | EEC1 | 20 ms | demanda, torque e rpm |
| TX | 0 / `0x0000` | TSC1 | 10 ms | limite de torque |
| TX | 65312 / `0xFF20` | TC status | 100 ms | estado resumido da ECU |

Protocolo da VCP: `PROTOCOLO_HIL.md`.

## API local

`GET /api/state`, `GET /api/stream` (Server-Sent Events, 30 Hz),
`POST /api/control` com `action` (`start`, `pause`, `reset`, `inject_slip`),
`throttle_pct`, `brake_pct`, `steering_deg`, `profile`, `scenario`,
`autopilot`.

## Testes

```bash
python3 -m unittest discover -s backend/tests -t . -v
```
