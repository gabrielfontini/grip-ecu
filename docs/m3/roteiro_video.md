# Roteiro do vídeo do M3 (3–5 min)

O enunciado pede o sistema em funcionamento e **evidência temporal**
(osciloscópio, trace ou saída do executor HIL). Grave a tela do PC e a
bancada (celular). Fale em primeira pessoa e mostre números, não só telas.

| Tempo | Mostrar | Falar (resumo) |
|---|---|---|
| 0:00–0:25 | bancada: NUCLEO, dois VP251, C3CAN, osciloscópio nos pinos | "ECU de controle de tração em FreeRTOS. A planta roda no PC e fala com a NUCLEO pelo CAN real a 500 kbit/s; a VCP só leva o diagnóstico." |
| 0:25–1:15 | painel web com o cenário split-μ e eventos de baixo μ; `candump can0` num terminal | "O slip passa de 12 %, a ECU corta o torque pelo TSC1 e solta abaixo de 8 % com retenção mínima de 150 ms. No candump, HRW e EEC1 chegando a 20 ms e o TSC1 saindo a 10 ms." |
| 1:15–2:00 | osciloscópio (GUI do Hantek): PB5 com persistência, PB10, PA8 | "PB5 é a tarefa de controle: período de 5 ms, jitter de poucos µs, job de dezenas de µs. PB10 é a ISR do FDCAN, alguns µs. PA8 vai da chegada do HRW ao fim do controle." |
| 2:00–2:35 | apertar o B1; LED e painel mostram a inibição; terminal com a latência | "B1 é o evento esporádico de hardware: a ISR só notifica a tSafety; o torque vai a 0 % em microssegundos, bem abaixo dos 5 ms." |
| 2:35–3:10 | E3 (planta muda o CAN) e E4 (curto CANH–CANL) no painel | "Sem dados de roda por mais de 50 ms, o limite vai a 0 %. No bus-off a ECU sai do barramento, religa depois de 100 ms e volta a error-active." |
| 3:10–3:50 | E9: firmware com prazo perdido proposital; contador de TSC1 atrasados e pneu superaquecendo | "Se o controle perde o prazo, a planta para de receber TSC1, libera o torque, a roda patina e o pneu passa de 140 °C. É por isso que o sistema precisa de RTOS." |
| 3:50–4:40 | `medicoes.md` do E8 e a tabela da RTA no relatório | "C de cada tarefa e ISR medido pelo DWT, B medido (mutex + escalonador suspenso), RTA com 20 % de margem: todas com R medido ≤ R analítico ≤ D. Mesmo resultado na planilha oficial." |
| 4:40–5:00 | README e tag `final` no GitHub | "Tudo reproduzível com make m3 a partir dos ensaios." |

Dicas: grave o E8/E3/E4 com o executor rodando (`run_ensaio.py` imprime o
estado a cada 5 s) e corte. Para o E9, regrave o firmware normal logo depois
(`make firmware flash`). Suba como não listado no YouTube e coloque o link em
`docs/m3/config.json` ("video") e no README; rode `make m3` de novo.
