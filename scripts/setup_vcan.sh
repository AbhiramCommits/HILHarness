#!/usr/bin/env bash
# Bring up a virtual SocketCAN interface (default vcan0). Safe to run repeatedly.
# Needs root or sudo. Ubuntu 24.04 and older keep the module in linux-modules-extra-$(uname -r).
# On other systems than Linux there is nothing to do: the harness uses a virtual bus.
set -euo pipefail

IFACE="${1:-vcan0}"

if [[ "$(uname -s)" != "Linux" ]]; then
    echo "setup_vcan: SocketCAN needs Linux; configs/rig_sim.yaml will use a virtual bus"
    exit 0
fi

as_root() { if [[ $EUID -eq 0 ]]; then "$@"; else sudo "$@"; fi; }

if ! ip link show "$IFACE" >/dev/null 2>&1; then
    as_root modprobe vcan
    as_root ip link add dev "$IFACE" type vcan
fi
as_root ip link set up "$IFACE"
ip -details -brief link show "$IFACE"
