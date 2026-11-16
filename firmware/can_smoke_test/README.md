# can_smoke_test — teste do circuito CAN com o C3CAN

Cópia do projeto `traction_ecu` (mesmo `.ioc`, clock, FDCAN1 a 500 kbit/s,
PA11/PA12, LPUART1) em que a aplicação foi trocada por um teste de bancada.
Serve para provar, antes de rodar a ECU, que **transceiver, fiação,
terminação, C3CAN, SocketCAN e can-utils** estão funcionando.

## O que o firmware faz

| Ação | Detalhe |
|---|---|
| Heartbeat a cada 5 s | ID padrão `0x123` **e** ID estendido `0x18FF5021` (o mesmo formato 29 bits do J1939 usado pela ECU) |
| Dados do heartbeat | bytes 0–3 contador (big-endian), 4–5 uptime em s, 6–7 `CA FE` |
| Eco | todo frame recebido volta com **ID + 1** e os mesmos dados |
| Botão B1 | envia um heartbeat extra na hora |
| LED LD2 | alterna a cada frame confirmado (ACK) ou recebido |
| VCP 115200 8N1 | log de cada TX (ACK ok / SEM ACK), RX, TEC/REC, estado e último erro |
| Bus-off | detectado por interrupção; religa o FDCAN após 100 ms |

Um frame só sai da fila de transmissão quando **outro nó dá ACK**. Se nada
confirma em 100 ms o firmware cancela o envio e mostra `SEM ACK` — o sintoma
típico de C3CAN fechado, bitrate diferente, CANH/CANL trocados ou sem
terminação.

## Passo a passo

```bash
# 1. gravar
make -C firmware/can_smoke_test flash      # ou Run no CubeIDE

# 2. subir o C3CAN como can0 (500 kbit/s)
./tools/c3can_up.sh

# 3. log da NUCLEO
picocom -b 115200 /dev/serial/by-id/usb-STMicroelectronics_*

# 4. tráfego no PC
candump -tz can0
cansend can0 321#DEADBEEF                  # resposta: 322 [4] DE AD BE EF
cansend can0 18FF0A55#0102030405060708     # resposta: 18FF0A56 [8] ...

# 5. verificação automática
python3 tools/can_smoke_check.py
```

Saída esperada na VCP:

```text
[     5.000] TX #2 std 0x123      [8] 00 00 00 02 00 05 CA FE  -> ACK ok
                     ext 0x18FF5021 [8] 00 00 00 02 00 05 CA FE  -> ACK ok
           estado=ERROR-ACTIVE TEC=0 REC=0 ultimo_erro=- | rx=1 perdidos=0 ack=4 sem_ack=0 erros=0
[     6.412] RX std 0x321      [4] DE AD BE EF  -> eco std 0x322      [4] DE AD BE EF ACK ok
```

## Diagnóstico rápido

| Sintoma | Causa provável |
|---|---|
| `SEM ACK`, `ultimo_erro=ACK`, TEC sobe até 128 (ERROR-PASSIVE) | ninguém confirmando: C3CAN não aberto (`ip link … up`), bitrate diferente, CANH/CANL abertos ou trocados |
| `ultimo_erro=BIT0`/`BIT1` | TX/RX do MCU invertidos no transceiver, transceiver sem alimentação ou em standby (pino S/RS) |
| `ultimo_erro=STUFF`/`FORM`/`CRC` | bitrate diferente entre os nós, terminação ausente, cabo longo sem par trançado |
| BUS-OFF | curto em CANH/CANL ou nó com bitrate errado transmitindo |
| VCP OK mas nada no `candump` | interface errada, C3CAN em listen-only, `slcand` sem `-o` |
| `candump` mostra frames mas o eco não chega | NUCLEO sem receber: RX do transceiver → PA11, nível 3,3 V |
| `ip -details link show can0` mostra `bitrate 0` | normal com SLCAN; o bitrate é configurado no adaptador (`-s6`) |

## Diferenças em relação ao `traction_ecu`

- `Core/Src/can_smoke_test.c` substitui `traction_ecu.c`, `can_driver.c`,
  `j1939_codec.c`, `traction_control.c`, `hil_*` e `ecu_diag.c`.
- `main.c` e `app_freertos.c` só trocam as chamadas `TractionEcu_*` por
  `CanSmoke_*` (dentro das seções USER CODE).
- Filtro FDCAN aceita todos os frames padrão e estendidos.
