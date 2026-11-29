# Arguição do M3: respostas preparadas

As quatro primeiras são as perguntas que o professor listou na devolutiva do
M2. Os números exatos estão em `ensaios/<E8>/medicoes.md` e no relatório.

## 1. Por que a tSafety fica acima da tTractionCtrl?

- As duas têm D = 5 ms, então o Deadline Monotonic empata. O desempate é
  meu e foi feito pela **consequência**: a tSafety aplica o fail-safe (B1,
  bus-off, dado vencido → torque 0 %). Atrasá-la significa torque indevido
  com o motorista pedindo inibição ou com a rede caída, que é o pior caso.
  Atrasar o controle 1 tick só deixa o slip crescer um pouco.
- O custo para o controle é pequeno: a tSafety tem C ≈ 60 µs e só roda num
  evento (B1/erro) ou no timeout de 20 ms. Na RTA, ela soma ⌈5/20⌉ · C ≈
  70 µs ao R da tTractionCtrl. Com ela abaixo, o R da própria tSafety
  incluiria o estimador e o controle (~200 µs a mais) a cada liberação.
- O estimador fica acima do controle por precedência: no mesmo tick o
  estimador filtra primeiro e o controle já usa o valor novo.
- Se perguntarem "e se fosse ao contrário?": o sistema continuaria
  escalonável (a folga é grande), mas a latência do fail-safe passaria a
  depender do C do controle, e o argumento de projeto é que segurança não
  espera controle.

## 2. Por que o escalonador suspenso entra em B?

- Até o M2, a tDiagnostics (prioridade 1) chamava `uxTaskGetSystemState` para as
  run-time stats. Essa função suspende o escalonador (`vTaskSuspendAll`) enquanto
  percorre as listas de tarefas. Nesse intervalo **nenhuma troca de contexto
  acontece**: se o tick libera a tTractionCtrl no meio, ela fica pronta mas não
  roda até o `xTaskResumeAll`.
- Para a tarefa de alta prioridade, isso é exatamente um bloqueio por uma
  tarefa de **prioridade menor**: o tempo que ela espera não vem de quem está
  acima, e sim de quem está abaixo. Por isso entra no B, e não no somatório de
  interferência. As ISRs continuam rodando; só não conseguem fazer uma tarefa
  rodar até o resume (o PendSV fica pendente).
- B = maior seção crítica do `state_mutex` de uma tarefa de prioridade menor
  (com herança, no máximo uma) **+** maior trecho com o escalonador suspenso. Eram
  0,6–0,9 ms em -O0, o termo dominante de todas as tarefas.
- **No M3 eu tirei esse termo:** as run-time stats usam `vTaskGetInfo` tarefa
  por tarefa, com o estado informado e sem varrer a pilha. Assim a função só
  copia campos do TCB e não suspende nada. O B caiu para a seção crítica do
  mutex (~50 µs), e a 0x85 mostra 0 µs de escalonador suspenso. O custo é que
  os contadores de cada tarefa são lidos alguns µs um depois do outro, o que é
  desprezível numa janela de 1,2 s.

## 3. O que muda em -O2?

- O compilador mantém variáveis em registradores, faz inline de funções
  curtas (HAL, `state_lock`), elimina loads/stores redundantes e otimiza
  laços. O código fica menor (o .text foi de ~59 KiB para ~38 KiB) e o C cai
  (tabela de -O0 × -O2 no relatório; E8 refeito em -O2).
- O que **não** muda: o tempo de linha da UART (S da tHilTx), os períodos, o
  tempo de transmissão no CAN, o tick. Então R não cai na mesma proporção que
  C, principalmente na tHilTx, dominada por S.
- Cuidados: a RTA que vale é a do build entregue (-O0). Para entregar em -O2
  eu teria que medir de novo, porque o WCET medido depende do código gerado.
  Variáveis compartilhadas com ISR precisam ser `volatile`, senão o -O2 pode
  guardar o valor num registrador (ex.: `button_isr_timestamp_us`,
  `button_edges` são `volatile`). O depurador mostra variáveis "optimized out".
- O build otimizado é `make firmware-O2` (pasta `build_O2`), e a 0x89 informa
  na flag do build que o firmware é otimizado, então o ensaio registra isso.

## 4. Como medir o C da ISR no osciloscópio?

- O firmware sobe **PB10 (TRACE_ISR)** no começo do callback de RX do FDCAN e
  desce no fim (`HAL_FDCAN_RxFifo0Callback`, `can_driver.c`). A largura do
  pulso em nível alto é o tempo da ISR (a parte da aplicação, sem a entrada e
  saída do NVIC e sem o despacho da HAL).
- No osciloscópio: ponta em PB10, GND na NUCLEO, disparo por borda de subida
  em PB10 (ou por largura de pulso "maior que X" para pegar o pior caso),
  medição de largura positiva com estatística (máx, média, n) e persistência.
  Usei o Hantek 6074BE com `tools/osc_medir.py`: 3 canais a 5 MSa/s (resolução
  0,2 µs), milhares de quadros, máximo e p99 de cada canal.
- O DWT mede o handler inteiro (`FDCAN1_IT0_IRQHandler`, entrada → saída,
  com o `HAL_FDCAN_IRQHandler`), por isso dá um número maior que o PB10. Os dois
  juntos mostram o custo do despacho da HAL. Na RTA uso o maior (DWT × 1,2).
- Limitações: o GPIO em si custa alguns ciclos; a latência de entrada do
  Cortex-M4 (12 ciclos de empilhamento) e a saída não aparecem no pulso; uma
  ISR de prioridade maior (EXTI do B1) que preempte a do FDCAN alarga o pulso.
- Também: PB5 (TRACE_CTRL) mede o job da tTractionCtrl e o jitter do período
  (subida a subida, 5 ms); PA8 (TRACE_E2E) sobe na ISR quando chega um HRW e
  desce no fim do controle → latência fim a fim.

## Outras prováveis

**O que acontece se a tTractionCtrl perder o prazo?** O limite de torque fica
velho por um período. Se perder vários, a tCanTx (abaixo dela) também atrasa e
a planta deixa de receber TSC1: acima de 15 ms conta atraso, acima de 100 ms a
planta libera o torque sem limite → patina → o pneu passa de 140 °C e perde
30 % de atrito. O E9 (`make firmware-overrun`) faz isso de propósito: 120 ms
de CPU presa a cada 2 s.

**Por que mutex e não semáforo binário no estado do veículo?** O mutex tem
dono e herança de prioridade: se a tHilCtrl (4) estiver com o mutex e a
tTractionCtrl (7) pedir, a tHilCtrl herda a prioridade 7 e não pode ser
preemptada pela tCanTx (6), o que limita o bloqueio a uma seção crítica.
Um semáforo binário não tem herança → inversão de prioridade sem limite.

**Por que notificação e não semáforo no B1?** Há um único receptor conhecido
(tSafety), a notificação é mais rápida e não precisa de objeto do kernel; uso
`eSetBits` para distinguir B1 de erro do CAN no mesmo valor de 32 bits.

**Por que trocar o stream buffer por um anel na UART do HIL?** Com a tHilRx
periódica ninguém precisa ser acordado por byte; o `xStreamBufferSendFromISR`
era a maior parte da ISR (8 µs). O anel SPSC (a ISR só escreve o índice de
cabeça, a tarefa só o de cauda, escritas de 16 bits atômicas e `__DMB` entre
dado e índice) não precisa de seção crítica nem de chamada ao kernel; a ISR
caiu para ~5 µs, e na RTA a LPUART (a cada 43,4 µs com a linha saturada) pesa
bem menos.

**Por que a tHilRx virou periódica?** Acordava por byte (~3 400 vezes/s), e o
T = 10 ms da RTA era falso. Periódica a 10 ms, o T é exato, a CPU dela caiu
de ~6,6 % para ~1 % e o anel de 512 B cobre o pior intervalo entre leituras
(T + R ≤ 20 ms = 461 B a 230 400 bit/s). Custo: até 10 ms de atraso para ler um
quadro da planta, aceitável porque ela é soft e as rodas vêm pelo CAN.

**De onde vem o J = S na RTA?** Uma tarefa que se autossuspende (a tCanTx
esperando o TX do FDCAN, a tHilTx esperando a UART) pode terminar o job mais
tarde e liberar a próxima execução "colada" na anterior, impondo duas execuções
seguidas às tarefas de baixo. Modelar o S dela como jitter de liberação cobre
esse caso (Chen et al., 2019).

**Por que a fila CAN tem 32 posições?** HRW + EEC1 a 20 ms e EBC2 a 100 ms dão
110 quadros/s; o pior caso é uma rajada de 8 quadros em 20 ms enquanto a tCanRx
está bloqueada (R ≤ 2,5 ms). 32 cobre quatro rajadas; o contador de perdas
ficou em 0 mesmo com 500 quadros/s extras e no E5.

**Como você sabe que o C medido é o pior caso?** Não sei: um WCET medido é
uma estimativa por baixo, só cobre os caminhos exercitados. Mitigo com um
ensaio de carga máxima longo (dezenas de milhares de amostras por tarefa),
com os ramos de falha exercitados (E3–E6), e com 20 % de margem na RTA. Uma
análise estática (aiT, por exemplo) daria um limite seguro.

**Onde fica o trabalho adiado da ISR do FDCAN?** A ISR só copia o quadro da
FIFO de hardware para a fila com timestamp; a decodificação J1939 e o acesso
ao estado do veículo (com mutex, que não pode ser tomado em ISR) ficam na
tCanRx.
