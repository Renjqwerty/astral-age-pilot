"""Astral Age - original synth score.

Every sound here is synthesised from sine waves and noise with numpy:
no samples, loops or recordings are used. The cue is 48 s long at 80 BPM,
so each of the pilot's 8 shots gets exactly two bars (6 s).

    python studio/score.py out.wav
"""
import sys
import wave

import numpy as np

SR = 44100
BPM = 80.0
BEAT = 60.0 / BPM          # 0.75 s
BAR = 4 * BEAT             # 3 s
SHOT = 2 * BAR             # 6 s
N_SHOTS = 8
DUR = SHOT * N_SHOTS       # 48 s
N = int(DUR * SR)
RNG = np.random.default_rng(1986)

# One chord per shot: (bass MIDI note, pad voicing).
CHORDS = [
    (38, [50, 57, 61, 64, 66]),      # 1 Dmaj9      - the traveller
    (35, [47, 54, 57, 61, 62]),      # 2 Bm9        - the causeway
    (43, [55, 59, 62, 66, 69]),      # 3 Gmaj9      - the sigil
    (45, [52, 57, 59, 64, 69]),      # 4 Asus2      - the crystal stag
    (46, [50, 53, 57, 64, 65]),      # 5 Bbmaj7#11  - the eclipse serpent
    (36, [52, 55, 60, 62, 67]),      # 6 C6/9       - the ride
    (43, [55, 59, 62, 66, 73]),      # 7 Gmaj7#11   - the reveal
    (38, [50, 57, 61, 64, 66, 69]),  # 8 Dmaj9      - the dawn
]


def mtof(m):
    return 440.0 * 2.0 ** ((m - 69) / 12.0)


def t_axis(n):
    return np.arange(n) / SR


def adsr(n, a, d, s, r):
    """Linear attack/decay, sustain level s, release at the end (seconds)."""
    env = np.full(n, s, dtype=np.float64)
    na, nd, nr = int(a * SR), int(d * SR), int(r * SR)
    na = max(1, min(na, n))
    env[:na] = np.linspace(0, 1, na)
    nd = max(0, min(nd, n - na))
    if nd:
        env[na:na + nd] = np.linspace(1, s, nd)
    nr = max(1, min(nr, n))
    env[n - nr:] *= np.linspace(1, 0, nr)
    return env


def add(buf, start_s, sig):
    i = int(start_s * SR)
    if i >= len(buf):
        return
    j = min(len(buf), i + len(sig))
    buf[i:j] += sig[: j - i]


def fft_filter(x, lo=None, hi=None, order=2.0):
    """Zero-phase Butterworth-shaped band filter applied in the frequency domain."""
    n = len(x)
    spec = np.fft.rfft(x, n)
    f = np.fft.rfftfreq(n, 1 / SR)
    g = np.ones_like(f)
    if hi is not None:
        g /= np.sqrt(1 + (f / hi) ** (2 * order))
    if lo is not None:
        with np.errstate(divide="ignore"):
            g /= np.sqrt(1 + (lo / np.maximum(f, 1e-9)) ** (2 * order))
    return np.fft.irfft(spec * g, n)


# ----------------------------------------------------------------- voices
def warm_pad(freq, dur, bright=10.0, detune=0.11):
    """Additive band-limited saw stack, three detuned voices, slow swell."""
    n = int(dur * SR)
    t = t_axis(n)
    out = np.zeros((2, n))
    sweep = 0.6 + 0.4 * np.sin(2 * np.pi * t / dur - np.pi / 2) ** 2   # filter breath
    for v, cents in enumerate((-detune * 100, 0.0, detune * 100)):
        f0 = freq * 2 ** (cents / 1200)
        kmax = int(min(28, (SR / 2.4) / f0))
        voice = np.zeros(n)
        phase0 = RNG.uniform(0, 2 * np.pi)
        for k in range(1, kmax + 1):
            gain = (1.0 / k) * np.exp(-k / (bright * sweep))
            voice += gain * np.sin(2 * np.pi * f0 * k * t + phase0 * k)
        pan = (v - 1) * 0.6
        out[0] += voice * (1 - pan) * 0.5
        out[1] += voice * (1 + pan) * 0.5
    return out * adsr(n, 1.2, 0.8, 0.85, 1.6)


def choir(freq, dur, vowel=(800, 1150, 2900)):
    """Wordless 'aah' voice: harmonics shaped by three formant peaks, with vibrato."""
    n = int(dur * SR)
    t = t_axis(n)
    vib = 1 + 0.006 * np.sin(2 * np.pi * 5.1 * t) * np.clip(t / 1.5, 0, 1)
    phase = 2 * np.pi * np.cumsum(freq * vib) / SR
    kmax = int(min(40, 5200 / freq))
    sig = np.zeros(n)
    for k in range(1, kmax + 1):
        fk = k * freq
        g = sum(a / (1 + ((fk - fc) / bw) ** 2)
                for fc, bw, a in zip(vowel, (90, 110, 160), (1.0, 0.55, 0.18)))
        sig += g * np.sin(k * phase) / np.sqrt(k)
    breath = fft_filter(RNG.standard_normal(n), lo=700, hi=3200) * 0.02
    sig = (sig + breath) * adsr(n, 1.6, 0.5, 0.9, 1.8)
    return np.stack([sig, sig])


def crystal_bell(freq, dur=2.6, index=2.2):
    """Two-operator FM bell with an inharmonic glass partial."""
    n = int(dur * SR)
    t = t_axis(n)
    idx = index * np.exp(-t / 0.35)
    body = np.sin(2 * np.pi * freq * t + idx * np.sin(2 * np.pi * freq * 3.5 * t))
    glass = 0.35 * np.sin(2 * np.pi * freq * 2.756 * t) * np.exp(-t / 0.5)
    env = np.exp(-t / (dur * 0.33)) * np.clip(t / 0.003, 0, 1)
    return (body + glass) * env


def bass(freq, dur, pluck=False):
    n = int(dur * SR)
    t = t_axis(n)
    sig = np.sin(2 * np.pi * freq * t) + 0.25 * np.sin(2 * np.pi * 2 * freq * t) \
        + 0.08 * np.sin(2 * np.pi * 3 * freq * t)
    if pluck:
        env = np.exp(-t / 0.28) * 0.85 + 0.15
        env *= adsr(n, 0.004, 0.05, 1.0, 0.06)
    else:
        env = adsr(n, 0.25, 0.5, 0.8, 0.9)
    return sig * env


def kick():
    n = int(0.55 * SR)
    t = t_axis(n)
    f = 45 + 110 * np.exp(-t / 0.045)
    sig = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.22)
    click = fft_filter(RNG.standard_normal(n), lo=1500) * np.exp(-t / 0.004) * 0.3
    return sig + click


def gated_snare():
    """The big 80s snare: a noise crack into a dense room that is cut off hard."""
    n = int(0.42 * SR)
    t = t_axis(n)
    crack = fft_filter(RNG.standard_normal(n), lo=900, hi=9000) * np.exp(-t / 0.09)
    body = np.sin(2 * np.pi * 185 * t) * np.exp(-t / 0.06) * 0.8
    dry = crack + body
    room = fft_filter(RNG.standard_normal(int(0.38 * SR)), lo=400, hi=7000) * \
        np.exp(-t_axis(int(0.38 * SR)) / 0.5)
    wet = np.convolve(dry, room)[:n] * 0.012
    gate = np.ones(n)
    g0 = int(0.30 * SR)
    gate[g0:] = np.linspace(1, 0, n - g0) ** 3
    return (dry * 0.6 + wet) * gate


def hat(open_=False):
    n = int((0.25 if open_ else 0.06) * SR)
    t = t_axis(n)
    return fft_filter(RNG.standard_normal(n), lo=7000) * np.exp(-t / (0.08 if open_ else 0.015))


def riser(dur=1.4):
    """Filtered noise swell that leads into a cut."""
    n = int(dur * SR)
    t = t_axis(n)
    x = RNG.standard_normal(n)
    lo = fft_filter(x, lo=300, hi=1500)
    hi = fft_filter(x, lo=2500, hi=9000)
    k = (t / dur) ** 2
    return (lo * (1 - k) + hi * k) * (t / dur) ** 2.2


def impact():
    """Opening hit: sub drop, bright shimmer and noise burst."""
    n = int(3.5 * SR)
    t = t_axis(n)
    sub = 0.5 * np.sin(2 * np.pi * np.cumsum(32 + 90 * np.exp(-t / 0.12)) / SR) * np.exp(-t / 0.9)
    burst = fft_filter(RNG.standard_normal(n), lo=200, hi=6000) * np.exp(-t / 0.25) * 0.5
    shimmer = sum(np.sin(2 * np.pi * f * t + RNG.uniform(0, 6)) for f in (1760, 2217, 2637, 3520))
    shimmer = shimmer * np.exp(-t / 1.4) * 0.05
    return sub + burst + shimmer


# ----------------------------------------------------------------- effects
def reverb(stereo, seconds=4.2, mix=0.32, predelay=0.025):
    """Convolution with a synthetic, slowly darkening stereo tail (FFT, both channels)."""
    n_ir = int(seconds * SR)
    t = t_axis(n_ir)
    out = np.empty_like(stereo)
    for c in range(2):
        noise = RNG.standard_normal(n_ir)
        early = fft_filter(noise, hi=9000) * np.exp(-t / 0.35)
        late = fft_filter(noise, hi=2600) * np.exp(-t / (seconds / 6.9))
        ir = np.concatenate([np.zeros(int(predelay * SR)), 0.35 * early + late])
        ir /= np.sqrt(np.sum(ir ** 2))
        m = len(stereo[c]) + len(ir)
        size = 1 << (m - 1).bit_length()
        wet = np.fft.irfft(np.fft.rfft(stereo[c], size) * np.fft.rfft(ir, size), size)
        out[c] = wet[: len(stereo[c])]
    return stereo * (1 - mix) + out * mix * 2.2


def ping_pong(stereo, delay_s, fb=0.42, taps=6):
    d = int(delay_s * SR)
    out = stereo.copy()
    mono = stereo.mean(axis=0)
    for i in range(1, taps + 1):
        c = i % 2
        g = fb ** i
        out[c, d * i:] += mono[: -d * i] * g
    return out


# ----------------------------------------------------------------- arrangement
def compose():
    pad = np.zeros((2, N))
    voc = np.zeros((2, N))
    arp = np.zeros((2, N))
    low = np.zeros(N)
    drm = np.zeros((2, N))
    fx = np.zeros((2, N))

    for s, (root, voicing) in enumerate(CHORDS):
        t0 = s * SHOT
        hold = SHOT + (1.5 if s < N_SHOTS - 1 else 0.0)   # overlap into the next chord
        if s == N_SHOTS - 1:
            hold = SHOT
        for m in voicing:
            sig = warm_pad(mtof(m), hold, bright=7.0 if s in (0, 1, 7) else 10.0)
            if s == 0:
                sig[:, : int(0.4 * SR)] *= np.linspace(0.6, 1, int(0.4 * SR))
            add(pad[0], t0, sig[0] * 0.075)
            add(pad[1], t0, sig[1] * 0.075)

        # choir on the wonder shots
        if s in (2, 3, 6, 7):
            for m in voicing[1:4]:
                v = choir(mtof(m + 12), hold)
                add(voc[0], t0, v[0] * 0.05)
                add(voc[1], t0, v[1] * 0.05)

        # bass: long notes, then a driving eighth-note pulse for the conflict and ride
        if s in (4, 5, 6):
            for k in range(16):
                b = bass(mtof(root), BEAT / 2 * 0.92, pluck=True)
                add(low, t0 + k * BEAT / 2, b * (0.17 if k % 2 == 0 else 0.13))
        else:
            add(low, t0, bass(mtof(root), hold) * 0.15)

        # crystal arpeggio: eighths, sixteenths from the spell onward
        tones = sorted(set(voicing + [v + 12 for v in voicing]))
        pattern = tones + tones[-2:0:-1]
        step = BEAT / 2 if s in (0, 1, 7) else BEAT / 4
        steps = int(round(SHOT / step))
        for k in range(steps):
            m = pattern[k % len(pattern)] + 12
            if s == 7 and k >= steps // 2:
                break
            vel = 0.55 + 0.45 * (k % 4 == 0)
            bell = crystal_bell(mtof(m), dur=1.8 if step < 0.3 else 2.6) * vel * 0.08
            pan = 0.5 + 0.35 * np.sin(k * 0.9 + s)
            add(arp[0], t0 + k * step, bell * (1 - pan))
            add(arp[1], t0 + k * step, bell * pan)

        # drums for the confrontation, the ride and the reveal
        if s in (4, 5, 6):
            for beat in range(8):
                tb = t0 + beat * BEAT
                if beat % 2 == 0:
                    add(drm[0], tb, kick() * 0.32)
                    add(drm[1], tb, kick() * 0.32)
                else:
                    sn = gated_snare()
                    add(drm[0], tb, sn * 0.33)
                    add(drm[1], tb, sn * 0.33)
            if s in (5, 6):
                for e in range(16):
                    h = hat(open_=(e % 4 == 2)) * (0.10 if e % 2 else 0.06)
                    add(drm[e % 2], t0 + e * BEAT / 2, h)

        # risers into every cut except the first, and a hit on the cut
        if s > 0:
            r = riser(1.4) * 0.05
            add(fx[0], t0 - 1.4, r)
            add(fx[1], t0 - 1.4, r)
        if s in (3, 6):
            hit = impact() * 0.35
            add(fx[0], t0, hit)
            add(fx[1], t0, hit)

    # opening impact so the first frame lands with a hit
    hit = impact() * 0.55
    add(fx[0], 0.0, hit)
    add(fx[1], 0.0, hit)

    # closing chime
    for m, d in ((74, 0.0), (78, 0.12), (81, 0.24), (86, 0.36)):
        b = crystal_bell(mtof(m), dur=5.0, index=1.2) * 0.07
        add(arp[0], DUR - 5.6 + d, b)
        add(arp[1], DUR - 5.6 + d + 0.01, b)

    arp = ping_pong(arp, BEAT * 0.75)
    low = fft_filter(low, hi=420)
    mix = pad + voc + arp + np.stack([low, low]) + drm + fx
    mix = reverb(mix, seconds=4.2, mix=0.30)
    mix = np.stack([fft_filter(mix[0], lo=28), fft_filter(mix[1], lo=28)])   # clear sub rumble

    # master: gentle saturation, quick fade-in click guard, 1.6 s fade-out
    mix /= np.max(np.abs(mix))
    mix = np.tanh(mix * 1.25) / np.tanh(1.25)
    mix[:, : int(0.01 * SR)] *= np.linspace(0, 1, int(0.01 * SR))
    nf = int(1.6 * SR)
    mix[:, -nf:] *= np.linspace(1, 0, nf) ** 1.5
    mix *= 0.89 / np.max(np.abs(mix))
    return mix


def write_wav(path, stereo):
    pcm = (np.clip(stereo.T, -1, 1) * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "score.wav"
    write_wav(out, compose())
    print(out)
