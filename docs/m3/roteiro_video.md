# Roteiro do vídeo do M3 (alvo: 4 min 30 s, máximo 5 min)

O enunciado pede o **sistema em funcionamento** e **evidência temporal**
(osciloscópio, trace ou saída do executor HIL). Grave a tela do PC (OBS ou o
gravador do Ubuntu, `Ctrl+Alt+Shift+R`) e, quando indicado, a bancada pelo
celular. Fale em primeira pessoa, com números. Ensaie uma vez antes de gravar.

## Preparação (antes de gravar, não entra no vídeo)

```bash
cd ~/Documents/EEL/8/Embedded2/projeto
make firmware flash                 # firmware normal (-O0)
./tools/c3can_up.sh                 # can0 a 500 kbit/s
make -C firmware/traction_ecu TEST=overrun   # deixa o build do E9 pronto (não grava ainda)
```

Deixe abertos:
- **Terminal A:** `cd planta && python3 run_dashboard.py --can-interface can0 --serial-port /dev/serial/by-id/usb-STMicroelectronics_*-if02`
  (o painel abre em http://127.0.0.1:8765);
- **Terminal B:** `candump -tz can0 | grep -E "08FE6E0B|0CF00400|0C000021"` (HRW, EEC1 e TSC1);
- o PDF `docs/M3_Relatorio_Final.pdf` aberto nas páginas 4 e 5 (Tabela IV da RTA, Tabela VI e Fig. 3 do osciloscópio);
- `ensaios/2026-11-29_e8_carga/medicoes.md` aberto no editor.

## Cenas

| # | Tempo | Mostrar | Falar (resumo) |
|---|---|---|---|
| 1 | 0:00–0:25 | **Celular:** a bancada. Aponte a NUCLEO, os dois SN65HVD251, o par CANH/CANL com os 120 Ω e o C3CAN | "Esta é a ECU de controle de tração na NUCLEO-G431RB com FreeRTOS. A planta veicular roda no PC e fala com a NUCLEO pelo barramento CAN real, a 500 kbit/s, pelo meu adaptador C3CAN. A VCP só leva o diagnóstico." |
| 2 | 0:25–1:15 | **Tela:** painel, cenário *Split μ*, piloto automático ligado. Aperte **espaço** 2–3 vezes (placa de baixo μ). Mostre o gráfico *Slip × limite de torque* e o terminal B | "Quando o slip passa de 12 %, a ECU corta o torque pelo TSC1 e solta abaixo de 8 %, com retenção mínima de 150 ms do timer one-shot. No candump, o HRW e o EEC1 chegam a cada 20 ms e o TSC1 sai a cada 10 ms." |
| 3 | 1:15–1:45 | **Tela:** painel *Prazo do TSC1* e *ECU · temporização* | "A planta mede o prazo do TSC1: nenhum comando atrasado. A ECU manda pela VCP o C de cada tarefa medido pelo DWT, o tempo de resposta, o jitter, as pilhas e a CPU." |
| 4 | 1:45–2:10 | **Celular + tela:** aperte o **B1**. O LED e o painel mostram a inibição (limite 0 %). Aperte de novo para soltar | "O B1 é o evento esporádico de hardware. A ISR só carimba o tempo e notifica a tSafety; o torque vai a 0 % em cerca de 40 µs, contra um prazo de 5 ms." |
| 5 | 2:10–2:35 | **Celular:** encoste o jumper **CANH–CANL** por 1 s. **Tela:** o painel acusa a ECU sem resposta e depois volta | "Num curto do barramento a ECU entra em bus-off, fica fora por 100 ms, religa e volta a error-active. Enquanto isso o torque fica em 0 %." |
| 6 | 2:35–3:20 | **Tela:** feche o painel (Ctrl+C no terminal A), rode o E9 (comandos abaixo) e mostre a saída do executor | "Agora um prazo perdido de propósito: a tarefa de controle prende a CPU por 120 ms a cada 2 s. A planta passa a receber o TSC1 atrasado, depois nenhum; libera o torque, a roda patina e o pneu superaquece. É por isso que o sistema precisa de RTOS e de prazos garantidos." |
| 7 | 3:20–4:15 | **Tela:** PDF, Tabela IV (RTA) e Tabela VI + Fig. 3 (osciloscópio); depois `medicoes.md` do E8 | "No ensaio de carga de 300 s, com 500 quadros por segundo extras e o B1, nenhum prazo foi perdido. O C de cada tarefa e de cada ISR é medido pelo DWT; a RTA usa 20 % de margem e o bloqueio do mutex, e todas as tarefas têm R medido menor que o analítico, menor que o prazo. No osciloscópio, o job do controle deu 124 µs contra 126 µs do DWT, e o jitter 84 µs nos dois." |
| 8 | 4:15–4:30 | **Tela:** GitHub, tag `final`, README | "Tudo está no repositório: firmware, planta, ensaios com os dados brutos e o relatório gerado por `make m3`." |

### Comandos da cena 6 (E9)

```bash
make -C firmware/traction_ecu TEST=overrun flash
cd planta && python3 run_ensaio.py --name video_e9 --scenario split_mu --slip-every 5 \
    --duration 30 --can-interface can0 --serial-port auto --reset-ecu \
    --out /tmp/video_e9
# a saída mostra "cmd atrasados" subindo e, no fim, timeouts > 0
cd .. && make firmware flash          # VOLTE ao firmware normal logo depois
```

O E9 só mostra efeito a partir de 10 s de uptime. Corte a espera na edição,
ou fale sobre o mecanismo enquanto ele roda.

## Depois de gravar

1. Suba no YouTube como **não listado** e me passe o link.
2. Eu coloco o link em `docs/m3/config.json` (`"video"`) e no README, rodo
   `make m3`, faço o commit e movo a tag `final` para esse commit.
