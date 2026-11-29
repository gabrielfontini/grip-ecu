# Medições — 2026-11-29_e6_lixo_vcp

Firmware `m2-22-g7e0306c-dirty` · ligação `can` · cenário `wet_exit` · 60.0 s · otimização -O0 (Makefile)

| Tarefa | Prio | n | C máx [µs] | C médio [µs] | R máx [µs] | J [µs] | seção crítica máx [µs] | pilha usada | CPU média [%] |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| tCanRx | 10 | 6543 | 24,2 | 15,8 | 46 | 0 | 7,2 | 82/192 pal. (42,7 %) | 0,34 |
| tEstimator | 8 | 12200 | 12,8 | 9,6 | 42 | 32 | 3,9 | 70/192 pal. (36,5 %) | 0,40 |
| tTractionCtrl | 7 | 12200 | 41,5 | 34,8 | 96 | 31 | 3,7 | 95/256 pal. (37,1 %) | 0,92 |
| tCanTx | 6 | 6100 | 23,8 | 14,5 | 135 | 36 | 0,0 | 84/192 pal. (43,8 %) | 0,20 |
| tSafety | 9 | 3050 | 14,3 | 11,3 | 16 | 0 | 1,1 | 51/192 pal. (26,6 %) | 0,10 |
| tDiagnostics | 1 | 304 | 543,3 | 139,1 | 867 | 122 | 0,0 | 120/256 pal. (46,9 %) | 0,00 |
| tHilRx | 5 | 6100 | 213,3 | 81,4 | 331 | 47 | 0,0 | 114/256 pal. (44,5 %) | 0,90 |
| tHilCtrl | 4 | 6100 | 37,1 | 34,3 | 378 | 153 | 0,9 | 94/192 pal. (49,0 %) | 0,40 |
| tHilTx | 3 | 6403 | 129,3 | 56,9 | 3256 | 0 | 0,0 | 90/192 pal. (46,9 %) | 0,80 |

## Sistema

- CPU total média [%]: **4,9**
- CPU total máx. [%]: **5,1**
- heap livre mínimo [B] (de 16 384): **5000**
- fim a fim ISR → fim do controle, máx [µs]: **4378**
- prazos de 5 ms perdidos (controle): **0**
- maior trecho com scheduler suspenso [µs]: **0,0**
- timeouts do state_mutex: **0**
- perdas na fila CAN RX: **0**
- mensagens HIL descartadas: **0**
- B1: ISR → tSafety, máx [µs]: **0**

## ISRs (DWT, mensagem 0x89)

| ISR | n | C máx [µs] |
|---|---:|---:|
| FDCAN1_IT0 | 13295 | 17,0 |
| FDCAN1_IT1 | 0 | 0,0 |
| EXTI15_10 (B1) | 0 | 0,0 |
| LPUART1 | 413787 | 5,4 |
| TIM6 | 61201 | 4,6 |

- tHilRx: até 142 B por ativação; parser da ECU com 5967 quadros válidos, 29 erros de CRC e 29 de cabeçalho
- comandos da ECU vistos pela planta: 6004, atrasados > 15 ms: 0, maior intervalo 12,2 ms, timeouts > 100 ms: 0
- quadros ECU→PC descartados pelo parser do PC: CRC 0, comprimento 0
- falha injetada: {'test': 'E6 HIL garbage', 't_s': 2.027, 'ok': True, 'bytes_total': 106}
- falha injetada: {'test': 'E6 HIL garbage', 't_s': 4.03, 'ok': True, 'bytes_total': 212}
- falha injetada: {'test': 'E6 HIL garbage', 't_s': 6.034, 'ok': True, 'bytes_total': 318}
- falha injetada: {'test': 'E6 HIL garbage', 't_s': 8.037, 'ok': True, 'bytes_total': 424}
- falha injetada: {'test': 'E6 HIL garbage', 't_s': 10.041, 'ok': True, 'bytes_total': 530}
- falha injetada: {'test': 'E6 HIL garbage', 't_s': 12.046, 'ok': True, 'bytes_total': 636}
- falha injetada: {'test': 'E6 HIL garbage', 't_s': 14.05, 'ok': True, 'bytes_total': 742}
- falha injetada: {'test': 'E6 HIL garbage', 't_s': 16.054, 'ok': True, 'bytes_total': 848}
- falha injetada: {'test': 'E6 HIL garbage', 't_s': 18.058, 'ok': True, 'bytes_total': 954}
- falha injetada: {'test': 'E6 HIL garbage', 't_s': 20.061, 'ok': True, 'bytes_total': 1060}
- falha injetada: {'test': 'E6 HIL garbage', 't_s': 22.066, 'ok': True, 'bytes_total': 1166}
- falha injetada: {'test': 'E6 HIL garbage', 't_s': 24.07, 'ok': True, 'bytes_total': 1272}
- falha injetada: {'test': 'E6 HIL garbage', 't_s': 26.076, 'ok': True, 'bytes_total': 1378}
- falha injetada: {'test': 'E6 HIL garbage', 't_s': 28.079, 'ok': True, 'bytes_total': 1484}
- falha injetada: {'test': 'E6 HIL garbage', 't_s': 30.084, 'ok': True, 'bytes_total': 1590}
- falha injetada: {'test': 'E6 HIL garbage', 't_s': 32.088, 'ok': True, 'bytes_total': 1696}
- falha injetada: {'test': 'E6 HIL garbage', 't_s': 34.092, 'ok': True, 'bytes_total': 1802}
- falha injetada: {'test': 'E6 HIL garbage', 't_s': 36.097, 'ok': True, 'bytes_total': 1908}
- falha injetada: {'test': 'E6 HIL garbage', 't_s': 38.101, 'ok': True, 'bytes_total': 2014}
- falha injetada: {'test': 'E6 HIL garbage', 't_s': 40.106, 'ok': True, 'bytes_total': 2120}
- falha injetada: {'test': 'E6 HIL garbage', 't_s': 42.111, 'ok': True, 'bytes_total': 2226}
- falha injetada: {'test': 'E6 HIL garbage', 't_s': 44.116, 'ok': True, 'bytes_total': 2332}
- falha injetada: {'test': 'E6 HIL garbage', 't_s': 46.12, 'ok': True, 'bytes_total': 2438}
- falha injetada: {'test': 'E6 HIL garbage', 't_s': 48.125, 'ok': True, 'bytes_total': 2544}
- falha injetada: {'test': 'E6 HIL garbage', 't_s': 50.027, 'ok': True, 'bytes_total': 2650}
- falha injetada: {'test': 'E6 HIL garbage', 't_s': 52.031, 'ok': True, 'bytes_total': 2756}
- falha injetada: {'test': 'E6 HIL garbage', 't_s': 54.036, 'ok': True, 'bytes_total': 2862}
- falha injetada: {'test': 'E6 HIL garbage', 't_s': 56.04, 'ok': True, 'bytes_total': 2968}
- falha injetada: {'test': 'E6 HIL garbage', 't_s': 58.043, 'ok': True, 'bytes_total': 3074}

## Malha fechada

16 intervenções; menor duração 420,0 ms (retenção mínima 150 ms); maior idade do comando 11,2 ms (amostrada a 100 Hz logo após a planta ler o CAN).

## RTA com C medido × 1,20 e B medido

| Tarefa | T | D | C | B | S | R analítico | R medido | ok |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| tCanRx | 2500 | 2500 | 30 | 3,9 | 0 | 905 | 46 | sim |
| tSafety | 20000 | 5000 | 18 | 3,9 | 0 | 929 | 16 | sim |
| tEstimator | 5000 | 5000 | 16 | 3,7 | 0 | 945 | 42 | sim |
| tTractionCtrl | 5000 | 5000 | 50 | 0,9 | 0 | 1015 | 96 | sim |
| tCanTx | 10000 | 10000 | 29 | 0,9 | 4000 | 6027 | 135 | sim |
| tHilRx | 10000 | 10000 | 256 | 0,9 | 0 | 1352 | 331 | sim |
| tHilCtrl | 10000 | 10000 | 45 | 0,0 | 0 | 1403 | 378 | sim |
| tHilTx | 10000 | 10000 | 156 | 0,0 | 4340 | 7011 | 3256 | sim |
| Tmr Svc | 5000 | 20000 | 20 | 0,0 | 0 | 1605 | — | sim |
| tDiagnostics | 200000 | 200000 | 652 | 0,0 | 0 | 2383 | 867 | sim |

Utilização (C com margem, ISRs incluídas): 27.5 %
