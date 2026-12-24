"""CAN bus driver: SocketCAN with automatic virtual-bus fallback.

``CanBus`` opens SocketCAN on the configured interface. With ``backend: auto`` it
falls back to python-can's in-process ``virtual`` bus and logs why, so the suite
runs on any host; with ``backend: socketcan`` a missing interface is an error.
Frames are decoded with the configured DBC.
"""

from __future__ import annotations

import logging
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import cast

import can
import cantools
from cantools.database.can.database import Database as CanDatabase

from ..config import CanConfig

log = logging.getLogger(__name__)


def virtual_channel(cfg: CanConfig) -> str:
    """Deterministic virtual-bus channel name derived from the interface."""
    return f"hil-{cfg.interface or 'virtual'}"


@dataclass
class CanFrame:
    timestamp: float
    arbitration_id: int
    data: bytes
    dlc: int
    is_extended: bool
    decoded: dict = field(default_factory=dict)
    decode_error: str | None = None

    @property
    def message_name(self) -> str | None:
        return self.decoded.get("__name__")


class CanBus:
    def __init__(self, cfg: CanConfig) -> None:
        self.cfg = cfg
        self.dbc = cast(CanDatabase, cantools.database.load_file(str(cfg.dbc_path)))
        self.backend, self.bus = self._open()
        self.bus_errors = 0
        #: Wall-clock start and end of the last :meth:`stream` call.
        self.window: tuple[float, float] | None = None

    @property
    def channel(self) -> str:
        if getattr(self, "backend", "socketcan") == "socketcan":
            return self.cfg.interface
        return virtual_channel(self.cfg)

    def _open(self) -> tuple[str, can.BusABC]:
        if self.cfg.backend != "virtual":
            try:
                if not sys.platform.startswith("linux"):
                    raise OSError("SocketCAN needs Linux")
                return "socketcan", can.Bus(interface="socketcan", channel=self.cfg.interface)
            except (OSError, can.CanError) as exc:
                if self.cfg.backend == "socketcan":
                    raise RuntimeError(f"cannot open CAN {self.cfg.interface}: {exc}") from exc
                log.warning("CAN %s unavailable (%s); using a virtual bus", self.channel, exc)
        bus = can.Bus(interface="virtual", channel=virtual_channel(self.cfg))
        return "virtual", bus

    # -- message helpers -------------------------------------------------
    def message_by_id(self, frame_id: int):
        return self.dbc.get_message_by_frame_id(frame_id)

    def _decode(self, frame: can.Message) -> CanFrame:
        out = CanFrame(
            timestamp=frame.timestamp,
            arbitration_id=frame.arbitration_id,
            data=bytes(frame.data),
            dlc=frame.dlc,
            is_extended=frame.is_extended_id,
        )
        try:
            msg = self.message_by_id(frame.arbitration_id)
            out.decoded = msg.decode(bytes(frame.data), decode_choices=True)
            out.decoded["__name__"] = msg.name
        except KeyError:
            out.decode_error = "unknown_id"
        except Exception as exc:  # cantools DecodeError etc.
            out.decode_error = f"decode:{type(exc).__name__}"
        return out

    # -- IO --------------------------------------------------------------
    def send(
        self,
        frame_id: int,
        data: bytes | None = None,
        signals: dict | None = None,
        name: str | None = None,
    ) -> None:
        if signals is not None or name is not None:
            msg = self.dbc.get_message_by_name(name) if name else self.message_by_id(frame_id)
            frame_id = msg.frame_id
            data = msg.encode(signals or {})
        assert data is not None
        self.bus.send(
            can.Message(arbitration_id=frame_id, data=bytearray(data), is_extended_id=False)
        )

    def recv(self, timeout: float = 0.5) -> CanFrame | None:
        try:
            frame = self.bus.recv(timeout=timeout)
        except can.CanError:  # the interface went down: no frame, and try again
            self.bus_errors += 1
            time.sleep(min(timeout, 0.01))
            return None
        return self._decode(frame) if frame is not None else None

    def stream(
        self, duration: float, message_name: str | None = None, max_frames: int = 2_000_000
    ) -> list[CanFrame]:
        """Collect frames for ``duration`` seconds (optionally one message)."""
        deadline = time.monotonic() + duration
        started = time.time()
        frames: list[CanFrame] = []
        while time.monotonic() < deadline and len(frames) < max_frames:
            remaining = deadline - time.monotonic()
            cf = self.recv(timeout=min(0.2, max(0.0, remaining)))
            if cf is None:
                continue
            if message_name is not None and cf.message_name != message_name:
                continue
            frames.append(cf)
        self.window = (started, time.time())
        return frames

    # -- stats -----------------------------------------------------------
    def sequence_loss_stats(
        self,
        frames: list[CanFrame],
        message_name: str = "VEH_SPEED",
        counter_signal: str = "MsgCounter",
    ) -> dict:
        """Compute frame loss from a wrapping rolling-counter signal.

        Without at least two frames there is no counter to follow: that counts as
        all frames lost, not as none.
        """
        counters = [
            int(f.decoded[counter_signal])
            for f in frames
            if f.message_name == message_name and counter_signal in f.decoded
        ]
        if len(counters) < 2:
            return {
                "message": message_name,
                "delivered": len(counters),
                "lost": 0,
                "loss_pct": 100.0,
                "modulus": 16,
            }
        modulus = 16
        lost = 0
        for prev, cur in zip(counters, counters[1:], strict=False):
            gap = (cur - prev) % modulus
            if gap == 0:
                lost += modulus - 1  # duplicate / stalled counter
            else:
                lost += gap - 1
        delivered = len(counters)
        total = delivered + lost
        return {
            "message": message_name,
            "delivered": delivered,
            "lost": lost,
            "loss_pct": round(100.0 * lost / total, 4) if total else 0.0,
            "modulus": modulus,
        }

    def close(self) -> None:
        try:
            self.bus.shutdown()
        except Exception:
            pass


def load_dbc(path: str | Path):
    return cantools.database.load_file(str(path))
