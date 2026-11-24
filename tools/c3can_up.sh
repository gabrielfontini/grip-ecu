#!/usr/bin/env bash
# Sobe o adaptador C3CAN (ESP32-C3, protocolo SLCAN/LAWICEL) como SocketCAN.
#
#   ./tools/c3can_up.sh                 # detecta o C3CAN em /dev/serial/by-id
#   ./tools/c3can_up.sh /dev/ttyACM1    # porta explícita
#   IFACE=can1 BITRATE=6 ./tools/c3can_up.sh
#
# BITRATE segue o comando SLCAN Sx: 4=125k 5=250k 6=500k (padrão) 8=1M.
# O C3CAN e a VCP do ST-LINK aparecem ambos como /dev/ttyACM*; por isso o
# script usa /dev/serial/by-id, onde o C3CAN se identifica como "Espressif".
set -euo pipefail

IFACE=${IFACE:-can0}
BITRATE=${BITRATE:-6}
DEV=${1:-}

if [[ -z "$DEV" ]]; then
  DEV=$(ls /dev/serial/by-id/*Espressif* 2>/dev/null | head -n1 || true)
fi
if [[ -z "$DEV" || ! -e "$DEV" ]]; then
  echo "C3CAN não encontrado. Dispositivos seriais:" >&2
  ls -l /dev/serial/by-id/ 2>/dev/null >&2 || ls /dev/ttyACM* /dev/ttyUSB* 2>/dev/null >&2 || true
  echo "Informe a porta: $0 /dev/ttyACMx" >&2
  exit 1
fi
DEV=$(readlink -f "$DEV")

STLINK=$(ls /dev/serial/by-id/*STMicroelectronics* 2>/dev/null | head -n1 || true)

# Uma regra udev (esp-tin@/c3can@) pode já ter aberto o adaptador com outro
# bitrate (ex.: -b43A301 = 250k). Para o serviço antes, senão o ExecStopPost
# dele derruba o can0 recém-criado e o udev o reabre a 250k.
for unit in $(systemctl list-units --plain --no-legend 'esp-tin@*' 'c3can@*' 2>/dev/null | awk '{print $1}'); do
  echo "Parando $unit (abriu o adaptador com outro bitrate)."
  sudo systemctl stop "$unit" || true
done

if ip link show "$IFACE" &>/dev/null; then
  echo "$IFACE já existe; derrubando antes de recriar."
  sudo ip link set "$IFACE" down || true
  sudo pkill -f "slcand.*$IFACE" || true
  sleep 0.5
fi

sudo modprobe -a can can_raw slcan
# -o abre o canal (O), -c fecha ao sair (C), -f lê flags de status (F),
# -s define o bitrate. slcand envia "C" antes de "Sx", como o C3CAN exige.
sudo slcand -o -c -f -s"$BITRATE" "$DEV" "$IFACE"

for _ in $(seq 20); do
  ip link show "$IFACE" &>/dev/null && break
  sleep 0.1
done
sudo ip link set "$IFACE" txqueuelen 1000
sudo ip link set "$IFACE" up

echo
echo "C3CAN: $DEV -> $IFACE (S$BITRATE)"
[[ -n "$STLINK" ]] && echo "VCP do ST-LINK (HIL/log da Nucleo): $(readlink -f "$STLINK")"
echo "Obs.: com SLCAN o kernel mostra 'bitrate 0'; o bitrate fica no adaptador."
ip -details -statistics link show "$IFACE"
