# HILHarness

A hardware-in-the-loop test harness for an embedded Linux device such as an infotainment unit. It flashes an image,
power-cycles the device, checks its boot log, drivers, CAN traffic and network control, and ends with a GO or NO-GO
report. **It has only been run against a simulated device, never against a real board.**

Results below: GitHub's Ubuntu runner, Python 3.11, a simulated device process and a SocketCAN `vcan0` interface.

![CI](https://github.com/AbhiramCommits/HILHarness/actions/workflows/ci.yml/badge.svg)

## What is real and what is simulated

| Part | In CI | On a real rig (`configs/rig_hw_raspi.yaml`, not tested) |
|---|---|---|
| CAN | Linux SocketCAN on `vcan0`, frames from a separate C program | SocketCAN on `can0` |
| Device | a Python process that prints a boot log | the board |
| Power | starting and killing that process | relay on GPIO 17 |
| Console | pseudo-terminal | USB serial adapter |
| Network control | TCP on localhost | TCP to the device |
| Flashing | checksum and file copy | `dd` or `fastboot` |

`vcan0` goes through the kernel's CAN code and sockets, but it has no wires: no bit rate, arbitration, bus load or
electrical errors.

## Results with the simulated device

From one CI run ([`reports/`](reports)): 50 power cycles, 10 of them with an injected fault.

| Check | Result | Gate |
|---|---:|---:|
| Injected faults detected | 10 of 10 | at least 80 % |
| Cycles without a boot fault that came up clean | all | 100 % |
| CAN frames lost, 30 s stream | 0 of 1,515 | at most 1 % |
| CAN frame period (nominal 20 ms) | 20.00 ms, jitter 1.44 ms | not gated |
| CAN faults reported on a clean bus | 0 | 0 |
| Network and console checks passed | 100 % | 100 % |
| Verdict | GO | |

The 10 faults are one each of: missing, failed and hanging driver, second missing driver, slow boot, and lost frames,
stale signal, wrong length, value out of range and silence on the CAN bus.

The report also lists boot time (p95 5.4 s) and driver start times. **They are not performance figures**: the simulated
device waits for times written in `simtarget/ecu_profile.py`. They only show that the harness reads the log correctly.

## Results with real hardware

None yet. The relay, serial console, `can0` and real flashing need a Raspberry Pi, a relay board, a USB serial
adapter and a CAN adapter. [`configs/rig_hw_raspi.yaml`](configs/rig_hw_raspi.yaml) describes the wiring.
[`docs/runbook.md`](docs/runbook.md) explains how to investigate a failed gate.

## Validated and not validated

- Validated in CI on Python 3.11 and 3.12: 92 tests, including the CAN tests on both SocketCAN and an in-memory bus, and
  a test that takes `vcan0` down and up again.
- Not validated: every driver in the right-hand column of the first table.

## How the verdict works

`hil report` fails with exit code 1 when a gate fails, or when a metric is more than 10 % worse than
`reports/baseline.json`. A gate whose metric was never measured fails too. CPU and memory are reported but not gated,
because they depend on the machine.

## How to run

```bash
python3.11 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
make native                                             # boot log parser, and the CAN node on Linux
pytest tests                                            # SocketCAN tests are skipped without vcan0

hil run --suite all --config configs/rig_sim.yaml       # any system, in-memory CAN bus
hil soak --cycles 50 --config configs/rig_sim.yaml
hil report --config configs/rig_sim.yaml

bash scripts/setup_vcan.sh                              # Linux, needs sudo
hil can-test --duration 30 --config configs/rig_vcan.yaml
hil soak --cycles 50 --config configs/rig_vcan.yaml
```

`docker compose up -d` starts Prometheus and Grafana with a dashboard for `hil prom`.

## Layout

`hilharness/` harness, drivers, checks and report · `simtarget/` simulated device · `native/` C boot log parser and
SocketCAN node · `configs/` rigs and CAN database · `tests/` · `dashboards/`

## Limitations

- The simulated device and the checks were written together, so detecting all 10 faults says little about faults on
  a real board.
- CAN timing on `vcan0` measures the Linux scheduler, not a bus.
- One device at a time; no power measurement.

## What I learned

- A fallback can hide that a test never ran. CI set up `vcan0` without root, ignored the error and used an in-memory
  bus, so "SocketCAN" had never been tested.
- Silence has to count as a failure. With no frames at all, my frame loss was 0 % and the gate passed. The same
  happened with any metric that was never measured.
- An interface that goes down is a normal event on a real bus. The harness and the C node now survive it, and a
  test takes `vcan0` down to prove it.

MIT license.
