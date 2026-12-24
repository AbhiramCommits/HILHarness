# HIL Release-Readiness Report

- Generated: 2026-12-24T16:29:47+00:00
- Rig: `infotainment-sim-vcan` (target `sim`)
- Run ID: 1
- Verdict: **GO**

## Gates

| Metric | Measured | Gate | Result | Baseline | Delta |
|---|---:|---:|:--:|---:|---:|
| Boot time p95 | 5374.17 ms | <= 15000 ms | PASS | 5352.07 | +0.4% |
| Driver init p95 | 547.81 ms | <= 1500 ms | PASS | 546.45 | +0.2% |
| CAN frame loss (max) | 0.00 % | <= 1 % | PASS | 0.00 | - |
| Fault detection rate | 100.00 % | >= 80 % | PASS | 100.00 | +0.0% |
| CAN faults on a clean bus | 0.00  | <= 0  | PASS | - | - |
| Network and console checks | 100.00 % | >= 100 % | PASS | - | - |
| Target CPU peak | 139.40 % | informational | - | 173.90 | -19.8% |
| Target RSS peak | 46.92 MiB | informational | - | 50.19 | -6.5% |
| Suite pass rate | 100.00 % | >= 95 % | PASS | 100.00 | +0.0% |
| Clean boot rate | 100.00 % | >= 100 % | PASS | 100.00 | +0.0% |

### Regression check (threshold 10%)

No regressions detected against the baseline.

## Soak summary

- Cycles: 50
- Clean boots: 46 (92.0%)
- Boot p50/p95/max: 5268.4 / 5374.2 / 7523.1 ms

## Driver init latency (p95)

| Driver | p50 ms | p95 ms | max ms | n |
|---|---:|---:|---:|---:|
| audio | 210.0 | 216.9 | 217.8 | 40 |
| bt | 332.8 | 342.8 | 343.0 | 40 |
| camera | 412.2 | 425.6 | 426.3 | 40 |
| display | 140.3 | 144.9 | 145.6 | 40 |
| usb | 95.0 | 98.5 | 98.6 | 40 |
| wifi | 539.5 | 559.7 | 561.2 | 40 |

## Verdict

**GO**
