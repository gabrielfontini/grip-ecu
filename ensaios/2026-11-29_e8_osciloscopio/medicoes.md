# Medições — 2026-11-29_e8_osciloscopio

Firmware `m2-23-g84220e7-dirty` · ligação `can` · cenário `split_mu` · 150.0 s · otimização -O0 (Makefile)

| Tarefa | Prio | n | C máx [µs] | C médio [µs] | R máx [µs] | J [µs] | seção crítica máx [µs] | pilha usada | CPU média [%] |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| tCanRx | 10 | 82714 | 36,2 | 6,9 | 67 | 0 | 9,7 | 92/192 pal. (47,9 %) | 1,43 |
| tEstimator | 8 | 30200 | 39,7 | 9,8 | 106 | 74 | 52,9 | 86/192 pal. (44,8 %) | 0,40 |
| tTractionCtrl | 7 | 30200 | 71,4 | 36,0 | 161 | 84 | 51,7 | 115/256 pal. (44,9 %) | 0,94 |
| tCanTx | 6 | 15100 | 43,9 | 14,6 | 173 | 81 | 0,0 | 106/192 pal. (55,2 %) | 0,20 |
| tSafety | 9 | 7550 | 31,2 | 11,4 | 59 | 0 | 46,3 | 56/192 pal. (29,2 %) | 0,10 |
| tDiagnostics | 1 | 754 | 543,3 | 133,9 | 927 | 122 | 0,0 | 120/256 pal. (46,9 %) | 0,00 |
| tHilRx | 5 | 15100 | 167,0 | 83,2 | 296 | 92 | 0,0 | 120/256 pal. (46,9 %) | 0,90 |
| tHilCtrl | 4 | 15100 | 56,6 | 34,4 | 344 | 188 | 50,9 | 98/192 pal. (51,0 %) | 0,40 |
| tHilTx | 3 | 15853 | 143,7 | 57,1 | 3311 | 0 | 0,0 | 90/192 pal. (46,9 %) | 0,80 |

## Sistema

- CPU total média [%]: **6,1**
- CPU total máx. [%]: **6,4**
- heap livre mínimo [B] (de 16 384): **5000**
- fim a fim ISR → fim do controle, máx [µs]: **5073**
- prazos de 5 ms perdidos (controle): **0**
- maior trecho com scheduler suspenso [µs]: **0,0**
- timeouts do state_mutex: **0**
- perdas na fila CAN RX: **0**
- mensagens HIL descartadas: **0**
- B1: ISR → tSafety, máx [µs]: **0**

## ISRs (DWT, mensagem 0x89)

| ISR | n | C máx [µs] |
|---|---:|---:|
| FDCAN1_IT0 | 99461 | 17,0 |
| FDCAN1_IT1 | 0 | 0,0 |
| EXTI15_10 (B1) | 0 | 0,0 |
| LPUART1 | 1024433 | 5,4 |
| TIM6 | 151201 | 4,6 |

- tHilRx: até 72 B por ativação; parser da ECU com 14966 quadros válidos, 0 erros de CRC e 0 de cabeçalho
- comandos da ECU vistos pela planta: 15012, atrasados > 15 ms: 1, maior intervalo 15,3 ms, timeouts > 100 ms: 0
- quadros ECU→PC descartados pelo parser do PC: CRC 0, comprimento 0

## Malha fechada

40 intervenções; menor duração 180,0 ms (retenção mínima 150 ms); maior idade do comando 13,9 ms (amostrada a 100 Hz logo após a planta ler o CAN).

## Superaquecimentos do pneu (2 s antes de cada um)

| t [s] | v [km/h] | pneu [°C] | timeout da ECU antes | maior idade do comando [ms] | baixo μ antes | TC ativo [%] | slip máx [%] |
|---:|---:|---:|---|---:|---|---:|---:|
| 45,42 | 203,0 | 140,0 | não | 4,9 | sim | 98,5 | 59,2 |
| 73,97 | 154,1 | 140,0 | não | 4,0 | não | 98,5 | 35,5 |

## RTA com C medido × 1,20 e B medido

| Tarefa | T | D | C | B | S | R analítico | R medido | ok |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| tCanRx | 2500 | 2500 | 44 | 52,9 | 0 | 981 | 67 | sim |
| tSafety | 20000 | 5000 | 38 | 52,9 | 0 | 1035 | 59 | sim |
| tEstimator | 5000 | 5000 | 48 | 51,7 | 0 | 1095 | 106 | sim |
| tTractionCtrl | 5000 | 5000 | 86 | 50,9 | 0 | 1193 | 161 | sim |
| tCanTx | 10000 | 10000 | 53 | 50,9 | 4000 | 6351 | 173 | sim |
| tHilRx | 10000 | 10000 | 201 | 50,9 | 0 | 1492 | 296 | sim |
| tHilCtrl | 10000 | 10000 | 68 | 0,0 | 0 | 1510 | 344 | sim |
| tHilTx | 10000 | 10000 | 173 | 0,0 | 4340 | 7281 | 3311 | sim |
| Tmr Svc | 5000 | 20000 | 20 | 0,0 | 0 | 1735 | — | sim |
| tDiagnostics | 200000 | 200000 | 652 | 0,0 | 0 | 2591 | 927 | sim |

Utilização (C com margem, ISRs incluídas): 29.6 %

## Osciloscópio (osciloscopio.json)

- instrumento: Hantek 6074BE (USB), tools/osc_medir.py
- taxa_amostragem_MSa_s: 1.25
- resolucao_us: 0.8
- taxa_isr_MSa_s: 25.0
- resolucao_isr_us: 0.04
- quadros: 900
- quadros_isr: 800
- duracao_s: 82.4
- janela_ms: 13.107
- canais: {'PB10 ISR FDCAN RX': {'n': 869, 'max_us': 13.4, 'mean_us': 13.31, 'min_us': 12.52, 'p99_us': 13.4}, 'PB5 tTractionCtrl': {'n': 2700, 'max_us': 124.0, 'mean_us': 36.32, 'min_us': 23.2, 'p99_us': 96.81}, 'PA8 fim a fim (ISR→controle)': {'n': 1924, 'max_us': 5004.8, 'mean_us': 3841.77, 'min_us': 1326.4, 'p99_us': 4982.4}}
- PB5 período: {'n': 1800, 'mean_us': 5000.23, 'min_us': 4916.0, 'max_us': 5072.8, 'jitter_max_us': 84.0}
