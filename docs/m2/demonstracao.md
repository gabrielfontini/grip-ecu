# M2 — roteiro da demonstração (aula ou vídeo de 1–2 min)

O enunciado pede, para o M2, "uma cadeia completa funcionando com o FreeRTOS
e os objetos do núcleo que ela exige", com medições reais. A rubrica avalia:
cadeia fim a fim (40 %), objetos do núcleo (25 %), medições (20 %) e
repositório (15 %). A demonstração deve mostrar as três primeiras coisas
funcionando.

## Antes de começar (2 min)

```bash
make flash                      # ECU (traction_ecu) gravada
./tools/c3can_up.sh             # can0 a 500 kbit/s (para o esp-tin@ de 250k)
```

Confira se as duas placas aparecem em `ls /dev/serial/by-id/`.

## Roteiro (cerca de 90 s)

| # | Mostrar | Comando / ação | O que falar |
|---|---|---|---|
| 1 | A bancada (10 s) | câmera na mesa | NUCLEO-G431RB com FreeRTOS, SN65HVD251 dos dois lados, par trançado com 120 Ω em cada ponta, C3CAN ligado ao PC |
| 2 | O barramento (15 s) | `candump -tz can0` | a planta manda HRW/EEC1 a cada 20 ms; a ECU responde com o TSC1 (`0C000021`) a cada 10 ms |
| 3 | A malha fechada (30 s) | `cd planta && python3 run_dashboard.py --can-interface can0 --serial-port /dev/serial/by-id/usb-STMicroelectronics_*-if02` → navegador em `http://127.0.0.1:8765`, cenário *Wet exit* e o botão "Placa de gelo" | o slip passa de 12 %, a ECU corta o torque e segura por ≥ 150 ms (timer one-shot), solta abaixo de 8 % |
| 4 | O evento de hardware (15 s) | apertar o **B1** | ISR EXTI → `xTaskNotifyFromISR` → tSafety: o limite vai a 0 % na hora (latência medida: 19 µs) |
| 5 | As medições (20 s) | painel "ECU · temporização" e "Prazo do TSC1" (vêm da VCP) e `docs/M2_Integracao_e_Medicoes.pdf` §3 | C medido por DWT, R desde a liberação, jitter, pilhas, CPU ≈ 11 %; RTA com C medido: R medido ≤ R analítico ≤ D |

## Perguntas prováveis (arguição)

- **Por que fila na ISR do CAN e não processar na ISR?** A ISR só carimba o
  instante e enfileira (C ≈ 12 µs). A decodificação J1939 roda na tCanRx,
  onde é preemptível e entra na RTA.
- **Por que mailbox (`xQueueOverwrite`) entre o controle e a tCanTx?** O
  consumidor só precisa do comando mais recente, e o produtor nunca bloqueia.
- **Mutex ou semáforo no estado do veículo?** Mutex, por causa da herança de
  prioridade. O B medido (maior seção de uma tarefa de prioridade menor + o
  scheduler suspenso) entra na RTA.
- **Por que 230 400 bit/s na VCP?** A 115 200, a 0x81 podia esperar uma
  mensagem de diagnóstico inteira na linha (S = 8,7 ms), e a tHilTx não fechava
  com D = 10 ms. A 230 400, S cai para 4,3 ms (`docs/mudancas.md`).
- **Como o C é medido sem contar a preempção?** Os hooks
  `traceTASK_SWITCHED_IN/OUT` param o relógio DWT da tarefa enquanto outra
  tarefa roda (`ecu_diag.c`). A interferência de ISRs dentro do job ainda
  conta, então o valor é pessimista.
- **Por que o fim a fim na placa (5,0 ms) passa de 5 ms?** Ele inclui a
  espera até a próxima liberação do tEstimator, que pode chegar a um período
  inteiro. O limite analítico é 7,97 ms: C da ISR + R da tCanRx + T do
  tEstimator + R da tTractionCtrl.

## Gravando o vídeo

- Grave a tela (OBS ou o gravador do GNOME, `Ctrl+Shift+Alt+R`) e, se der, a
  bancada com o celular.
- Suba como **não listado** no YouTube ou no Google Drive (com o link aberto
  para o professor). Coloque o link em `docs/m2/config.json` (`"video"`) e no
  campo de texto do Moodle. Não versione o arquivo de vídeo no git: o GitHub
  recusa arquivos acima de 100 MB, e vídeo incha o histórico.
