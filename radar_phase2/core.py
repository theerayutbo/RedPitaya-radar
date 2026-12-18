"""PRISM-R synthesis and processing. No instrument dependencies."""

from dataclasses import asdict, dataclass
from time import perf_counter

import numpy as np
from scipy.ndimage import maximum_filter
from scipy.signal import hilbert
from scipy.signal.windows import hann

C, D, M, N = 299792458.0, 256, 32, 512
FS = 125e6 / D
T = N / FS
F0, BW = 5e6 / D, 40e6 / D
DR, DF = C / (2 * BW * D), 1 / (M * T)
NR, NF = N * 16, M * 4
R = np.fft.fftshift(np.fft.fftfreq(NR)) * N * DR
F = np.fft.fftshift(np.fft.fftfreq(NF, T))
WINDOW = hann(M, sym=False)[:, None] * hann(N, sym=False)
GRID = dict(
    fs=FS,
    decimation=D,
    chirps=M,
    samples_per_chirp=N,
    frame_ms=M * T * 1000,
    physical_band_hz=[F0, F0 + BW],
    range_resolution_m=DR,
    doppler_bin_hz=DF,
    range_padding=16,
    doppler_padding=4,
    window="periodic Hann x Hann",
)


def bounded(name, x, low, high):
    if type(x) not in (int, float) or not low <= x <= high:
        raise ValueError(f"{name} must be in [{low}, {high}]")


@dataclass(frozen=True)
class Target:
    range_m: float
    doppler_hz: float
    amplitude: float

    def __post_init__(self):
        bounded("range (m)", self.range_m, 0, 150)
        bounded("Doppler (Hz)", self.doppler_hz, -460, 460)
        bounded("amplitude", self.amplitude, 0, 1.3)


@dataclass(frozen=True)
class Scene:
    ceiling: float = 2.25
    ceiling_amp: float = 0.13
    leakage: float = 0.65
    noise: float = 0.0015
    drift: float = 0.0
    seed: int = 20261218
    targets: tuple[Target, ...] = (
        Target(5 * DR, 2 * DF, 0.22),
        Target(8 * DR, -3 * DF, 0.18),
    )

    def __post_init__(self):
        bounded("ceiling (m)", self.ceiling, 2, 2.5)
        bounded("ceiling amplitude", self.ceiling_amp, 0, 1.3)
        bounded("leakage", self.leakage, 0, 1.3)
        bounded("noise", self.noise, 0, 0.1)
        bounded("background gain drift", self.drift, -0.1, 0.1)
        bounded("seed", self.seed, 0, 2**32 - 1)
        if type(self.seed) is not int or len(self.targets) > 8:
            raise ValueError("Use an integer seed and up to eight targets")

    @classmethod
    def parse(cls, data):
        if not isinstance(data, dict):
            raise ValueError("Expected a scene object")
        data = dict(data)
        if "targets" in data:
            if not isinstance(data["targets"], list):
                raise ValueError("Expected a target list")
            data["targets"] = tuple(Target(**t) for t in data["targets"])
        return cls(**data)

    def truth(self):
        return {
            "leakage": Target(0, 0, self.leakage),
            "ceiling": Target(self.ceiling, 0, self.ceiling_amp),
            **{f"target_{i + 1}": t for i, t in enumerate(self.targets)},
        }


def chirp(range_m):
    t = (np.arange(N) / FS - D * 2 * range_m / C) % T
    return np.exp(2j * np.pi * (F0 * t + 0.5 * BW / T * t * t))


def waveform(target):
    phase = 2j * np.pi * (target.doppler_hz / DF) * np.arange(M)[:, None] / M
    return target.amplitude * np.real(chirp(target.range_m) * np.exp(phase))


def validate(x, name):
    if x.shape != (M, N) or x.dtype.kind != "f" or not np.isfinite(x).all():
        raise ValueError(
            f"{name} must contain 32 x 512 finite real floating-point samples"
        )
    if np.max(abs(x)) >= 1:
        raise ValueError(f"{name} clipping risk. Reduce amplitude or noise.")


def synthesize(scene):
    ref = waveform(Target(0, 0, 1))
    leak = waveform(Target(0, 0, scene.leakage))
    full = leak + waveform(Target(scene.ceiling, 0, scene.ceiling_amp))
    for t in scene.targets:
        full += waveform(t)
    waves = dict(out1=ref / 1.3, out2=full / 1.3, leak_only=leak / 1.3)
    for name, x in waves.items():
        validate(x, name)
    return waves


def simulate(scene):
    a = synthesize(scene)
    rng = np.random.default_rng(scene.seed)
    # Keep the starter's RNG order for exact comparison, then sample a fresh IN1.
    for key, x in (
        ("in1", a["out1"]),
        ("in2", a["out2"]),
        ("background", a["leak_only"] * (1 + scene.drift)),
        ("background_in1", a["out1"]),
    ):
        analog = x + scene.noise * rng.normal(size=x.shape)
        validate(analog, key)
        a[key] = np.round(analog * 8191) / 8191
        validate(a[key], key)
    return a


def dechirp(ref, echo):
    return np.asarray(hilbert(ref, axis=1)).conj() * np.asarray(hilbert(echo, axis=1))


def transform(z):
    # Delays have negative beat frequency under conj(ref)*echo.
    x = np.fft.ifft(z * WINDOW, n=NR, axis=1) * NR
    return np.abs(np.fft.fftshift(np.fft.fft(x, n=NF, axis=0)))


def db(x, norm):
    return 20 * np.log10(np.maximum(x / norm, 1e-8))


def detect(a, norm):
    """Search the entire periodic transform without target coordinates or masks."""
    limit = max(float(a.max()) * 10 ** (-28 / 20), float(np.median(a)) * 8, 1e-10)
    mask = (a >= limit) & (a == maximum_filter(a, size=3, mode="wrap"))
    rows, cols = np.nonzero(mask)
    order = np.argsort(-a[rows, cols])[:32]
    return [
        dict(range_m=float(R[j]), doppler_hz=float(F[i]), db=float(db(a[i, j], norm)))
        for i, j in zip(rows[order], cols[order])
    ]


def errors(peaks, scene, corrected):
    # Associate only after detection, at most one assignment per observation.
    if scene is None:
        return {}
    truth = {
        k: v
        for k, v in scene.truth().items()
        if v.amplitude and not (corrected and k == "leakage")
    }
    matches = dict.fromkeys(truth)
    candidates = []
    for name, t in truth.items():
        for i, p in enumerate(peaks):
            r, f = p["range_m"] - t.range_m, p["doppler_hz"] - t.doppler_hz
            if abs(r) <= DR / 2 and abs(f) <= DF / 2:
                candidates.append(((r / DR) ** 2 + (f / DF) ** 2, name, i, r, f))
    used = set()
    for _, name, i, r, f in sorted(candidates):
        if matches[name] is None and i not in used:
            matches[name] = dict(peak_index=i, error_m=r, error_hz=f)
            used.add(i)
    return matches


def analyze(a, scene=None, label="SIMULATION", dropped=None) -> dict:
    start = perf_counter()
    for k in ("in1", "in2", "background", "background_in1"):
        validate(a[k], k)
    raw = dechirp(a["in1"], a["in2"])
    corrected = raw - dechirp(a["background_in1"], a["background"])
    maps = [transform(z) for z in (raw, corrected)]
    norm = float(maps[0].max()) or float(maps[1].max()) or 1.0
    peaks = [detect(m, norm) for m in maps]
    far = max(
        [30.0] + [p["range_m"] for ps in peaks for p in ps if p["range_m"] <= 150]
    )
    if scene:
        far = max([far] + [t.range_m for t in scene.targets])
    crop = (R >= -5) & (R <= far + 10)
    # FFT bin centre on the physical, signed beat-frequency axis.
    freq = np.fft.fftshift(np.fft.fftfreq(NR, 1 / FS)) / 1000
    band = (freq >= -(far + 10) / (DR * T * 1000)) & (freq <= 5)
    beats = [
        np.sqrt(
            np.mean(
                abs(
                    np.fft.fftshift(
                        np.fft.fft(z * hann(N, sym=False), n=NR, axis=1), axes=1
                    )
                )
                ** 2,
                axis=0,
            )
        )
        for z in (raw, corrected)
    ]
    bnorm = float(beats[0].max()) or float(beats[1].max()) or 1.0
    metrics = dict(
        fs=FS,
        frame_ms=M * T * 1000,
        dropped_samples=dropped,
        dsp_ms=round((perf_counter() - start) * 1000, 3),
    )
    data = dict(
        scene=asdict(scene) if scene else None,
        label=label,
        metrics=metrics,
        range_m=R[crop].tolist(),
        doppler_hz=F.tolist(),
        in1=a["in1"][0].tolist(),
        in2=a["in2"][0].tolist(),
        beat_khz=freq[band].tolist(),
    )
    for i, name in enumerate(("raw", "corrected")):
        levels = db(maps[i][:, crop], norm)
        data[name] = dict(
            heat=levels.round(2).tolist(),
            profile=levels[NF // 2].tolist(),
            peaks=peaks[i],
            errors=errors(peaks[i], scene, bool(i)),
        )
        data["beat_" + name] = db(beats[i][band], bnorm).tolist()
    return data
