"""Take the SocketCAN interface down under a running ECU. Needs root or passwordless sudo."""

from __future__ import annotations

import os
import subprocess
import threading
import time

import pytest

from hilharness.validators.can import detect_faults, fault_kinds
from simtarget.can_node import make_node
from tests.conftest import open_vcan


def set_link(state: str) -> None:
    sudo = [] if os.geteuid() == 0 else ["sudo", "-n"]
    subprocess.run([*sudo, "ip", "link", "set", "vcan0", state], check=True)


@pytest.fixture
def vcan():
    bus = open_vcan()
    node = make_node(bus)
    node.start()
    time.sleep(0.2)
    yield bus
    set_link("up")
    node.stop()
    bus.close()


@pytest.mark.hil
@pytest.mark.sim
def test_link_down_and_up_is_detected_and_survived(vcan):
    timers = [threading.Timer(0.5, set_link, ["down"]), threading.Timer(1.1, set_link, ["up"])]
    for t in timers:
        t.start()
    frames = vcan.stream(2.0)
    for t in timers:
        t.join()
    kinds = fault_kinds(detect_faults(frames, db=vcan.dbc, window=vcan.window))
    assert "BusSilence" in kinds
    # Harness and ECU both carry on when the link is back.
    assert vcan.window is not None
    assert sum(f.timestamp > vcan.window[1] - 0.5 for f in frames) > 20


@pytest.mark.hil
@pytest.mark.sim
def test_link_that_stays_down_is_detected(vcan):
    timer = threading.Timer(0.5, set_link, ["down"])
    timer.start()
    frames = vcan.stream(1.2)
    timer.join()
    assert frames
    assert vcan.bus_errors > 0
    assert "BusSilence" in fault_kinds(detect_faults(frames, db=vcan.dbc, window=vcan.window))
