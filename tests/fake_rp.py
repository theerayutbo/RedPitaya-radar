"""Device-free stand-in for the Red Pitaya ``rp`` Python module (test utility).

Return conventions follow the OS 3.00 bindings as PRISM uses them: setters return a
status int, getters return ``[status, value]``.  Only the calls used by
``radar_phase2.board_agent`` are modelled: an ARB burst generator on two channels,
AXI acquisition into one ring per channel with an AWG trigger, and a wired loopback
OUTn -> INn with gain, delay, ADC offset and noise.  Fault switches let tests break
one behaviour at a time.  Nothing here touches a device or the network.
"""

from __future__ import annotations

import types
from typing import Any

import numpy as np

FRAME = 16384
FULL_SCALE = 8192


class FakeBoard:
    def __init__(
        self,
        *,
        gain: tuple[float, float] = (0.5, 0.496),
        ch2_delay: int = 0,
        noise: float = 2.0,
        dc: tuple[int, int] = (-45, -114),
        origin_shift: int = 0,
        trigger_fires: bool = True,
        finite: bool = True,
        missing: tuple[str, ...] = (),
        readback: dict[str, Any] | None = None,
        status: dict[str, int] | None = None,
        source: tuple[int, int] = (0, 1),
        disable_works: bool = True,
        clip: bool = False,
        ring_samples: int = 65536,
        start_ptr: int | None = None,
        written_extra: int = 0,
        trig_ptr_offset_ch2: int = 0,
        trigger_hook: Any = None,
        stuck_on: bool = False,
        enable_fails_ch: int | None = None,
        seed: int = 7,
    ) -> None:
        self.gain = gain
        self.ch2_delay = ch2_delay
        self.noise = noise
        self.dc = dc
        self.origin_shift = origin_shift
        self.trigger_fires = trigger_fires
        self.finite = finite
        self.missing = set(missing)
        self.readback = dict(readback or {})
        self.source = source  # which OUT each IN sees; (0, 0) is the PRISM coil wiring (IN2 = Y on OUT1)
        self.status = dict(status or {})  # name -> error code; the call then has no effect
        self.disable_works = disable_works
        self.clip = clip
        self.B = ring_samples
        self.start_ptr = self.B - 300 if start_ptr is None else start_ptr
        self.written_extra = written_extra
        self.trig_ptr_offset_ch2 = trig_ptr_offset_ch2
        self.trigger_hook = trigger_hook
        self.stuck_on = stuck_on
        self.enable_fails_ch = enable_fails_ch
        self.rng = np.random.default_rng(seed)
        self.m: Any = None
        self.gen: list[dict[str, Any]] = []
        self.acq: dict[str, Any] = {}
        self.rings: list[np.ndarray] = []
        self.calls: list[str] = []
        self.init_calls = 0
        self.ever_enabled = [False, False]
        self.enabled = [False, False]
        self.triggered = False
        self._reset_gen()
        self._reset_acq()

    # ------------------------------------------------------------------ state
    def _reset_gen(self) -> None:
        self.gen = [
            dict(wave=0, arb=None, mode=0, count=0, reps=0, init=0.0, last=0.0,
                 use_last=False, freq=1000.0, amp=0.0, offset=0.0, trig=0, load=1)
            for _ in range(2)
        ]

    def _reset_acq(self) -> None:
        self.acq = dict(dec=1, buf={}, delay=[0, 0], axi=[False, False], running=False,
                        trig_src=0, avg=False, ptr=[0, 0], trig_ptr=[None, None],
                        filled=[False, False])
        self.rings = [np.zeros(self.B, dtype=np.int16) for _ in range(2)]

    def _noise(self, n: int, ch: int) -> np.ndarray:
        return self.dc[ch] + self.noise * self.rng.standard_normal(n)

    def _signal(self, ch: int, k: np.ndarray) -> np.ndarray:
        src = self.source[ch]
        g = self.gen[src]
        out = np.zeros(k.size)
        if not self.enabled[src] or g["arb"] is None:
            return out
        inside = (k >= 0) if not self.finite else ((k >= 0) & (k < FRAME))
        idx = np.mod(k[inside], FRAME)
        koff = 2.0 if g["load"] == 1 else 1.0  # librp doubles the DAC level in 50 ohm mode
        out[inside] = self.gain[ch] * koff * g["amp"] * g["arb"][idx] * FULL_SCALE
        return out

    def _fire(self) -> None:
        self.triggered = True
        if self.trigger_hook is not None:
            self.trigger_hook()
        a = self.acq
        if not (a["running"] and self.trigger_fires and a["trig_src"] == self.m.RP_TRIG_SRC_AWG_PE):
            return
        for ch in (0, 1):
            trig = int(a["ptr"][ch]) % self.B
            delay = int(a["delay"][ch])
            span = np.arange(-1024, delay + self.written_extra)
            k = span - self.origin_shift - (self.ch2_delay if ch == 1 else 0)
            values = self._noise(span.size, ch) + self._signal(ch, k)
            codes = np.clip(np.round(values), -FULL_SCALE, FULL_SCALE - 1).astype(np.int16)
            if self.clip and ch == 0:
                codes[1024 + 100] = FULL_SCALE - 1
            self.rings[ch][np.mod(trig + span, self.B)] = codes
            a["trig_ptr"][ch] = trig + (self.trig_ptr_offset_ch2 if ch == 1 else 0)
            a["ptr"][ch] = (trig + delay + self.written_extra) % self.B
            a["filled"][ch] = True

    # ----------------------------------------------------------------- module
    def module(self) -> types.ModuleType:
        F = self
        m: Any = types.ModuleType("rp")
        m.RP_CH_1, m.RP_CH_2 = 0, 1
        m.RP_WAVEFORM_SINE, m.RP_WAVEFORM_ARBITRARY = 0, 8
        m.RP_GEN_MODE_CONTINUOUS, m.RP_GEN_MODE_BURST = 0, 1
        m.RP_GEN_TRIG_SRC_INTERNAL, m.RP_GEN_TRIG_SRC_EXT_PE = 1, 2
        m.RP_TRIG_SRC_DISABLED, m.RP_TRIG_SRC_NOW, m.RP_TRIG_SRC_AWG_PE = 0, 1, 9
        m.RP_GEN_HI_Z, m.RP_GEN_50Ohm = 0, 1
        F.m = m

        def api(fn):
            if fn.__name__ not in F.missing:
                def wrapped(*args):
                    F.calls.append(fn.__name__)
                    code = F.status.get(fn.__name__)
                    if code is not None:
                        return [code, 0] if "Get" in fn.__name__ else code
                    return fn(*args)
                setattr(m, fn.__name__, wrapped)
            return fn

        def getter(name, value):
            return [0, F.readback.get(name, value)]

        @api
        def rp_Init():
            F.init_calls += 1
            F._reset_gen()
            F._reset_acq()
            if not F.stuck_on:
                F.enabled = [False, False]
            return 0

        @api
        def rp_Release():
            return 0

        @api
        def rp_GenReset():
            F._reset_gen()
            if not F.stuck_on:
                F.enabled = [False, False]
            return 0

        @api
        def rp_GenOutEnable(ch):
            if ch == F.enable_fails_ch:
                return 1
            F.enabled[ch] = True
            F.ever_enabled[ch] = True
            return 0

        @api
        def rp_GenOutDisable(ch):
            if F.disable_works and not F.stuck_on:
                F.enabled[ch] = False
            return 0

        @api
        def rp_GenOutIsEnabled(ch):
            return [0, bool(F.enabled[ch])]

        @api
        def rp_GenWaveform(ch, w):
            F.gen[ch]["wave"] = int(w)
            return 0

        @api
        def rp_GenGetWaveform(ch):
            return getter("rp_GenGetWaveform", F.gen[ch]["wave"])

        @api
        def rp_GenArbWaveformNP(ch, arr):
            arr = np.asarray(arr)
            if arr.dtype != np.float32 or arr.size != FRAME:
                return 1
            F.gen[ch]["arb"] = arr.astype(float)
            return 0

        for key, name in (("mode", "Mode"), ("count", "BurstCount"), ("reps", "BurstRepetitions"),
                          ("freq", "Freq"), ("amp", "Amp"), ("offset", "Offset"), ("trig", "TriggerSource")):
            def make(key=key, name=name):
                def setter(ch, v):
                    F.gen[ch][key] = v
                    return 0
                setter.__name__ = "rp_Gen" + ("FreqDirect" if name == "Freq" else name)

                def get(ch):
                    return getter("rp_GenGet" + name, F.gen[ch][key])
                get.__name__ = "rp_GenGet" + name
                api(setter)
                api(get)
            make()

        @api
        def rp_GenSetLoadMode(ch, mode):
            F.gen[ch]["load"] = int(mode)
            return 0

        @api
        def rp_GenGetLoadMode(ch):
            return getter("rp_GenGetLoadMode", F.gen[ch]["load"])

        @api
        def rp_GenSetInitGenValue(ch, v):
            F.gen[ch]["init"] = float(v)
            return 0

        @api
        def rp_GenGetInitGenValue(ch):
            return getter("rp_GenGetInitGenValue", F.gen[ch]["init"])

        @api
        def rp_GenBurstLastValue(ch, v):
            F.gen[ch]["last"] = float(v)
            return 0

        @api
        def rp_GenGetBurstLastValue(ch):
            return getter("rp_GenGetBurstLastValue", F.gen[ch]["last"])

        @api
        def rp_GenGetUseLastSample(ch):
            return getter("rp_GenGetUseLastSample", F.gen[ch]["use_last"])

        @api
        def rp_GenTriggerOnlyBoth():
            F._fire()
            return 0

        @api
        def rp_AcqReset():
            F._reset_acq()
            return 0

        @api
        def rp_AcqSetAveraging(v):
            F.acq["avg"] = bool(v)
            return 0

        @api
        def rp_AcqGetAveraging():
            return [0, F.acq["avg"]]

        @api
        def rp_AcqAxiGetMemoryRegion():
            return [0, 0x1000000, 4 * F.B]

        @api
        def rp_AcqAxiSetDecimationFactor(d):
            F.acq["dec"] = int(d)
            return 0

        @api
        def rp_AcqAxiGetDecimationFactor():
            return getter("rp_AcqAxiGetDecimationFactor", F.acq["dec"])

        @api
        def rp_AcqAxiSetBufferBytes(ch, addr, nbytes):
            if addr < 0x1000000 or addr + nbytes > 0x1000000 + 4 * F.B or nbytes != 2 * F.B:
                return 1
            F.acq["buf"][ch] = (addr, nbytes)
            return 0

        @api
        def rp_AcqAxiSetTriggerDelay(ch, d):
            F.acq["delay"][ch] = int(d)
            return 0

        @api
        def rp_AcqAxiEnable(ch, on):
            F.acq["axi"][ch] = bool(on)
            return 0

        @api
        def rp_AcqStart():
            if not all(F.acq["axi"]) or len(F.acq["buf"]) != 2:
                return 1
            F.acq.update(running=True, ptr=[F.start_ptr, F.start_ptr], filled=[False, False])
            for ch in (0, 1):
                F.rings[ch][:] = np.round(F._noise(F.B, ch)).astype(np.int16)
            return 0

        @api
        def rp_AcqStop():
            F.acq["running"] = False
            return 0

        @api
        def rp_AcqSetTriggerSrc(src):
            F.acq["trig_src"] = src
            return 0

        @api
        def rp_AcqGetTriggerSrc():
            return getter("rp_AcqGetTriggerSrc", F.acq["trig_src"])

        @api
        def rp_AcqAxiGetBufferFillState(ch):
            return [0, bool(F.acq["filled"][ch])]

        @api
        def rp_AcqAxiGetWritePointer(ch):
            if F.acq["running"] and not F.acq["filled"][ch]:
                F.acq["ptr"][ch] = (F.acq["ptr"][ch] + 997) % F.B
            return [0, int(F.acq["ptr"][ch])]

        @api
        def rp_AcqAxiGetWritePointerAtTrig(ch):
            p = F.acq["trig_ptr"][ch]
            return [0, 0 if p is None else int(p) % F.B]

        @api
        def rp_AcqAxiGetDataRawNP(ch, pos, arr):
            if pos < 0 or pos + len(arr) > F.B or arr.dtype != np.int16:
                return 1
            arr[:] = F.rings[ch][pos:pos + len(arr)]
            return 0

        return m
