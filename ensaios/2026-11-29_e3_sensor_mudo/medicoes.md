# Medições — 2026-11-29_e3_sensor_mudo

Firmware `m2-22-g7e0306c-dirty` · ligação `can` · cenário `launch` · 60.0 s · otimização -O0 (Makefile)

| Tarefa | Prio | n | C máx [µs] | C médio [µs] | R máx [µs] | J [µs] | seção crítica máx [µs] | pilha usada | CPU média [%] |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| tCanRx | 10 | 5948 | 24,6 | 15,8 | 45 | 0 | 7,8 | 82/192 pal. (42,7 %) | 0,31 |
| tEstimator | 8 | 12200 | 12,8 | 9,6 | 40 | 31 | 3,9 | 70/192 pal. (36,5 %) | 0,40 |
| tTractionCtrl | 7 | 12200 | 41,6 | 26,5 | 90 | 30 | 3,6 | 95/256 pal. (37,1 %) | 0,71 |
| tCanTx | 6 | 6100 | 23,8 | 14,0 | 127 | 36 | 0,0 | 84/192 pal. (43,8 %) | 0,20 |
| tSafety | 9 | 3050 | 12,9 | 11,5 | 15 | 0 | 1,1 | 51/192 pal. (26,6 %) | 0,10 |
| tDiagnostics | 1 | 304 | 543,3 | 136,1 | 835 | 122 | 0,0 | 120/256 pal. (46,9 %) | 0,00 |
| tHilRx | 5 | 6100 | 86,9 | 80,5 | 226 | 47 | 0,0 | 108/256 pal. (42,2 %) | 0,89 |
| tHilCtrl | 4 | 6100 | 37,1 | 35,5 | 271 | 102 | 0,9 | 94/192 pal. (49,0 %) | 0,40 |
| tHilTx | 3 | 6403 | 151,3 | 56,8 | 3317 | 0 | 0,0 | 90/192 pal. (46,9 %) | 0,80 |

## Sistema

- CPU total média [%]: **4,4**
- CPU total máx. [%]: **4,7**
- heap livre mínimo [B] (de 16 384): **5000**
- fim a fim ISR → fim do controle, máx [µs]: **4214**
- prazos de 5 ms perdidos (controle): **0**
- maior trecho com scheduler suspenso [µs]: **0,0**
- timeouts do state_mutex: **0**
- perdas na fila CAN RX: **0**
- mensagens HIL descartadas: **0**
- B1: ISR → tSafety, máx [µs]: **0**

## ISRs (DWT, mensagem 0x89)

| ISR | n | C máx [µs] |
|---|---:|---:|
| FDCAN1_IT0 | 12700 | 17,0 |
| FDCAN1_IT1 | 0 | 0,0 |
| EXTI15_10 (B1) | 0 | 0,0 |
| LPUART1 | 410880 | 5,3 |
| TIM6 | 61201 | 4,6 |

- tHilRx: até 36 B por ativação; parser da ECU com 5967 quadros válidos, 0 erros de CRC e 0 de cabeçalho
- comandos da ECU vistos pela planta: 6011, atrasados > 15 ms: 0, maior intervalo 12,3 ms, timeouts > 100 ms: 0
- quadros ECU→PC descartados pelo parser do PC: CRC 0, comprimento 0
- falha injetada: {'test': 'E3 sensor loss', 't_s': 5.034, 'duration_s': 0.5, 'zero_limit_after_ms': 58.2, 'zero_limit_after_mute_ms': 50.3}
- falha injetada: {'test': 'E3 sensor loss', 't_s': 10.042, 'duration_s': 0.5, 'zero_limit_after_ms': 58.5, 'zero_limit_after_mute_ms': 52.4}
- falha injetada: {'test': 'E3 sensor loss', 't_s': 15.05, 'duration_s': 0.5, 'zero_limit_after_ms': 58.5, 'zero_limit_after_mute_ms': 54.4}
- falha injetada: {'test': 'E3 sensor loss', 't_s': 20.058, 'duration_s': 0.5, 'zero_limit_after_ms': 66.2, 'zero_limit_after_mute_ms': 46.2}
- falha injetada: {'test': 'E3 sensor loss', 't_s': 25.067, 'duration_s': 0.5, 'zero_limit_after_ms': 58.9, 'zero_limit_after_mute_ms': 57.9}
- falha injetada: {'test': 'E3 sensor loss', 't_s': 30.074, 'duration_s': 0.5, 'zero_limit_after_ms': 59.0, 'zero_limit_after_mute_ms': 41.5}
- falha injetada: {'test': 'E3 sensor loss', 't_s': 35.081, 'duration_s': 0.5, 'zero_limit_after_ms': 59.5, 'zero_limit_after_mute_ms': 54.1}
- falha injetada: {'test': 'E3 sensor loss', 't_s': 40.089, 'duration_s': 0.5, 'zero_limit_after_ms': 59.7, 'zero_limit_after_mute_ms': 56.5}
- falha injetada: {'test': 'E3 sensor loss', 't_s': 45.097, 'duration_s': 0.5, 'zero_limit_after_ms': 59.9, 'zero_limit_after_mute_ms': 58.7}
- falha injetada: {'test': 'E3 sensor loss', 't_s': 50.105, 'duration_s': 0.5, 'zero_limit_after_ms': 60.4, 'zero_limit_after_mute_ms': 41.9}
- falha injetada: {'test': 'E3 sensor loss', 't_s': 55.114, 'duration_s': 0.5, 'zero_limit_after_ms': 63.1, 'zero_limit_after_mute_ms': 43.1}

## Malha fechada

14 intervenções; menor duração 170,0 ms (retenção mínima 150 ms); maior idade do comando 11,7 ms (amostrada a 100 Hz logo após a planta ler o CAN).

## RTA com C medido × 1,20 e B medido

| Tarefa | T | D | C | B | S | R analítico | R medido | ok |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| tCanRx | 2500 | 2500 | 30 | 3,9 | 0 | 890 | 45 | sim |
| tSafety | 20000 | 5000 | 16 | 3,9 | 0 | 906 | 15 | sim |
| tEstimator | 5000 | 5000 | 16 | 3,6 | 0 | 929 | 40 | sim |
| tTractionCtrl | 5000 | 5000 | 50 | 0,9 | 0 | 982 | 90 | sim |
| tCanTx | 10000 | 10000 | 29 | 0,9 | 4000 | 5982 | 127 | sim |
| tHilRx | 10000 | 10000 | 105 | 0,9 | 0 | 1152 | 226 | sim |
| tHilCtrl | 10000 | 10000 | 45 | 0,0 | 0 | 1202 | 271 | sim |
| tHilTx | 10000 | 10000 | 182 | 0,0 | 4340 | 6814 | 3317 | sim |
| Tmr Svc | 5000 | 20000 | 20 | 0,0 | 0 | 1442 | — | sim |
| tDiagnostics | 200000 | 200000 | 652 | 0,0 | 0 | 2213 | 835 | sim |

Utilização (C com margem, ISRs incluídas): 26.0 %
