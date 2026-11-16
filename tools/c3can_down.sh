#!/usr/bin/env bash
# Derruba a interface criada por c3can_up.sh.
set -euo pipefail
IFACE=${IFACE:-can0}
sudo ip link set "$IFACE" down 2>/dev/null || true
sudo pkill -f "slcand.*$IFACE" || true
echo "$IFACE removida."
