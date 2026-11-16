> **M1 (16/11/2026):** a RTA preliminar oficial agora é gerada por `analise/rta.py`
> (inclui ISRs, bloqueio B, auto-suspensão S e jitter) e está em
> `analise/planilha_rta_m1.xlsx` / `.fods` e na seção 5 de
> `docs/M1_Modelagem_e_Analise.pdf`. A tabela abaixo é a versão inicial (sem
> ISRs nem auto-suspensão) e fica só como histórico.

# Análise de tempo de resposta (preliminar)

Os valores de C abaixo são **orçamentos** para orientar o primeiro ensaio,
não medições. Substitua-os pelos máximos medidos (método, nº de amostras e
otimização do compilador) antes da entrega.

Prioridade fixa, preemptiva, com bloqueio:

```text
R_i(n+1) = C_i + B_i + Σ_{h ∈ hp(i)} ⌈R_i(n) / T_h⌉ · C_h
```

| Tarefa | T/Tmin [µs] | D [µs] | C orçado [µs] | B [µs] | R analítico [µs] |
|---|---:|---:|---:|---:|---:|
| tCanRx | 2 500 | 2 500 | 150 | 50 | 200 |
| tSafety | 20 000 | 5 000 | 80 | 50 | 280 |
| tEstimator | 5 000 | 5 000 | 120 | 50 | 400 |
| tTractionCtrl | 5 000 | 5 000 | 180 | 50 | 580 |
| tCanTx | 10 000 | 10 000 | 180 | 50 | 760 |
| tHilRx | 10 000 | 10 000 | 120 | 50 | 880 |
| tHilCtrl | 10 000 | 10 000 | 120 | 50 | 1 000 |
| tHilTx | 10 000 | 10 000 | 100 | 50 | 1 100 |
| tDiagnostics | 1 000 000 | 1 000 000 | 600 | 0 | 1 650 |

**Bloqueio B.** 50 µs cobre a maior seção sob `state_mutex` e a seção com o
scheduler suspenso de `uxTaskGetSystemState` em tDiagnostics (que também
bloqueia tarefas de prioridade mais alta). Substitua pelo maior valor medido
(DWT em volta da seção crítica). As esperas de conclusão de UART/FDCAN são
auto-suspensões e não entram como CPU.

**Interferência das ISRs.** Some a FDCAN IT0 (PB10 no analisador) e a
LPUART1 (até 11 520 bytes/s) como tarefas de prioridade máxima com o C medido.

## Medições disponíveis sem instrumento externo

A ECU envia pela VCP, a cada 1 s (ver `planta/PROTOCOLO_HIL.md`):

| Mensagem | Campo | Significado para a RTA |
|---|---|---|
| 0x83 | `wcet_us[i]` | maior tempo entre o início do trabalho (após acordar) e o fim, por DWT. Inclui preempção → é um **R medido a partir da ativação**; para a tarefa de maior prioridade é o próprio C |
| 0x83 | `release_jitter_us[i]` | maior desvio do intervalo entre ativações em relação a T (TIM2) |
| 0x83 | `e2e_latency_us_max` | ISR do HRW/EBC2 → fim do controle (cadeia completa) |
| 0x83 | `control_deadline_misses` | ativações do controle que terminaram depois de 5 ms |
| 0x84 | CPU por tarefa (‰) | U_i medido pelas run-time stats; C médio ≈ U_i · T_i |
| 0x82 | `button_latency_us_max` | B1 (EXTI) → tSafety tratou o evento |

Critério de aceitação: `jitter + wcet_us ≤ R analítico ≤ D` para todas as
tarefas, nenhum `control_deadline_misses`, e o C de pelo menos duas tarefas
confirmado com o analisador lógico (PB5 = tTractionCtrl, PB10 = ISR FDCAN).

Utilização prevista com os C orçados: 17,7 %. A carga real aparece
no painel ("CPU total") assim que a VCP estiver conectada.
