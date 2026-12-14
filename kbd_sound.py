import os
import random
import tempfile
import subprocess
from functools import lru_cache

import numpy as np
import soundfile as sf
import imageio_ffmpeg

try:
    from scipy.signal import lfilter
    _HAS_SCIPY = True
except Exception:
    _HAS_SCIPY = False

SOUND_PROFILES = [
    "01. Cherry MX Blue — механическая, звонкая",
    "02. Cherry MX Red — механическая, мягкая",
    "03. IBM M2 — классическая механическая",
    "04. IBM Model M — громкая механическая",
    "05. Macintosh SE/30 — мягкая фирменная клавиатура",
    "06. Ноутбук — тихая клавиатура в стиле Mac",
    "07. Быстрый набор — реальная запись",
    "08. Средний темп — реальная запись",
    "09. Медленный набор — hunt and peck",
    "10. Smith-Corona — электрическая печатная машинка",
    "11. Музыкальная шкатулка — нежный звонок",
    "12. Калимба — тёплый ламеллофон",
    "13. Маримба — мягкое дерево",
    "14. Стеклянная капля — хрустальный плинь",
    "15. Пузырь — мягкий поп",
    "16. ASMR-тик — тихий щелчок",
    "17. Деревянный блок — мягкий стук",
    "18. Арфа — щипок струны",
    "19. Винил — тёплый лоу-фай щелчок",
    "20. Колокольчик — мягкий перезвон",
]

SOUND_FILES = [
    "01_cherry_mx_blue.wav",
    "02_cherry_mx_red.wav",
    "03_ibm_m2.ogg",
    "04_ibm_model_m.ogg",
    "05_macintosh_se30.ogg",
    "06_laptop_keyboard.ogg",
    "07_typing_fast.ogg",
    "08_typing_medium.ogg",
    "09_typing_hunt_peck.ogg",
    "10_smith_corona.ogg",
]

def _resource_path(relative):
    base = getattr(__import__("sys"), "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, relative)

def _decode_audio(path, sr=48000, max_seconds=90):
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    fd, tmp_wav = tempfile.mkstemp(suffix=".wav")
    os.close(fd)
    cmd = [ffmpeg, "-y", "-i", path, "-vn", "-ac", "1", "-ar", str(sr),
           "-t", str(max_seconds), "-acodec", "pcm_f32le", tmp_wav]
    try:
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
                       check=True)
        data, _ = sf.read(tmp_wav, dtype="float32")
        if data.ndim > 1:
            data = np.mean(data, axis=1)
        return np.asarray(data, dtype=np.float32)
    finally:
        try:
            os.remove(tmp_wav)
        except OSError:
            pass

def _comfort_process(clip, sr):
    x = np.asarray(clip, dtype=np.float32).copy()
    if len(x) < 2:
        return x
    hp_a = (1.0 / (2.0 * np.pi * 95.0)) / ((1.0 / (2.0 * np.pi * 95.0)) + (1.0 / sr))
    lp_a = (1.0 / (2.0 * np.pi * 220.0)) / ((1.0 / (2.0 * np.pi * 220.0)) + (1.0 / sr))
    if _HAS_SCIPY:
        y = lfilter([hp_a, -hp_a], [1.0, -hp_a], x).astype(np.float32)
        low = lfilter([lp_a], [1.0, -(1.0 - lp_a)], y).astype(np.float32)
    else:
        y = np.empty_like(x)
        px = py = 0.0
        for i, s in enumerate(x):
            cur = hp_a * (py + float(s) - px)
            y[i] = cur
            px = float(s)
            py = cur
        low = np.empty_like(y)
        st = 0.0
        for i, s in enumerate(y):
            st += lp_a * (float(s) - st)
            low[i] = st
    y = y - low * 0.38
    peak = float(np.max(np.abs(y))) if y.size else 0.0
    if peak > 1e-6:
        y *= 0.5 / peak
    return y.astype(np.float32)

def _extract_real_keypresses(data, sr):
    data = np.asarray(data, dtype=np.float32)
    if len(data) < int(sr * 0.08):
        return [data] if len(data) else []
    win = max(32, int(sr * 0.006))
    squared = data.astype(np.float64) ** 2
    cumulative = np.concatenate(([0.0], np.cumsum(squared)))
    moving = (cumulative[win:] - cumulative[:-win]) / win
    env = np.empty(len(data), dtype=np.float32)
    center = win // 2
    env[center:center + len(moving)] = np.sqrt(np.maximum(moving, 0.0)).astype(np.float32)
    env[:center] = env[center]
    env[center + len(moving):] = env[center + len(moving) - 1]
    threshold = max(float(env.max()) * 0.13, 0.002)
    min_gap = int(sr * 0.055)
    candidates = np.where((env[1:-1] >= env[:-2]) & (env[1:-1] > env[2:]) &
                          (env[1:-1] >= threshold))[0] + 1
    peaks = []
    for p in candidates:
        if not peaks or p - peaks[-1] >= min_gap:
            peaks.append(int(p))
        elif env[p] > env[peaks[-1]]:
            peaks[-1] = int(p)
    clips = []
    before = int(sr * 0.012)
    after = int(sr * 0.075)
    for p in peaks:
        start = max(0, p - before)
        end = min(len(data), p + after)
        clip = data[start:end]
        if len(clip) >= int(sr * 0.025):
            if float(np.max(np.abs(clip))) > 0.008:
                clips.append(_comfort_process(clip, sr))
    if len(clips) < 2:
        chunk = int(sr * 0.085)
        clips = [_comfort_process(data[i:i + chunk], sr)
                 for i in range(0, max(0, len(data) - chunk), chunk)
                 if np.max(np.abs(data[i:i + chunk])) > 0.008]
    return clips[:180] or [_comfort_process(data[:int(sr * 0.12)], sr)]

# ---------- Синтезированные приятные звуки (профили 11–20) ----------

def _norm_clip(x, peak=0.5):
    x = np.asarray(x, dtype=np.float32)
    p = float(np.max(np.abs(x))) if x.size else 0.0
    return (x * (peak / p)).astype(np.float32) if p > 1e-6 else x

def _env_exp(n, sr, decay, attack=0.001):
    t = np.arange(n) / float(sr)
    return (np.exp(-t * decay) * (1.0 - np.exp(-t / max(attack, 1e-4)))).astype(np.float32)

def _partial(sr, dur, freq, amp, decay, attack=0.001, glide=0.0):
    n = int(sr * dur)
    t = np.arange(n) / float(sr)
    f = freq * (1.0 + glide * t / max(dur, 1e-6))
    phase = 2.0 * np.pi * np.cumsum(f) / sr
    return (amp * np.sin(phase) * _env_exp(n, sr, decay, attack)).astype(np.float32)

def _noise_burst(sr, dur, decay, amp=1.0, lowpass_hz=None, attack=0.0005):
    n = int(sr * dur)
    x = np.random.randn(n).astype(np.float32) * amp
    if lowpass_hz:
        a = (1.0 / (2 * np.pi * lowpass_hz)) / ((1.0 / (2 * np.pi * lowpass_hz)) + (1.0 / sr))
        if _HAS_SCIPY:
            x = lfilter([a], [1.0, -(1.0 - a)], x).astype(np.float32)
        else:
            y = np.empty_like(x)
            st = 0.0
            for i, s in enumerate(x):
                st += a * (float(s) - st)
                y[i] = st
            x = y
    return (x * _env_exp(n, sr, decay, attack)).astype(np.float32)

def _karplus(sr, dur, freq, amp=0.55):
    n = int(sr * dur)
    p = max(2, int(sr / max(40.0, freq)))
    buf = np.random.randn(p).astype(np.float64) * 0.5
    y = np.empty(n, dtype=np.float64)
    for i in range(n):
        j = i % p
        buf[j] = 0.5 * (buf[j] + buf[(j + 1) % p]) * 0.996
        y[i] = buf[j]
    return (y * amp).astype(np.float32)

def _synth_music_box(sr):
    return [_norm_clip(_partial(sr, .55, f, .55, 8.5) + _partial(sr, .38, f * 2.0, .16, 13) +
                       _partial(sr, .15, f * 3.02, .05, 22))
            for f in np.random.uniform(1100, 1600, 10)]

def _synth_kalimba(sr):
    return [_norm_clip(_partial(sr, .55, f, .5, 6.5) + _partial(sr, .3, f * 2.01, .12, 11) +
                       _noise_burst(sr, .02, 200, .15, lowpass_hz=4000))
            for f in np.random.uniform(550, 900, 10)]

def _synth_marimba(sr):
    return [_norm_clip(_partial(sr, .4, f, .5, 9) + _partial(sr, .12, f * 3.98, .10, 28) +
                       _noise_burst(sr, .015, 300, .12, lowpass_hz=2500))
            for f in np.random.uniform(300, 480, 10)]

def _synth_glass_drop(sr):
    return [_norm_clip(_partial(sr, .22, f, .45, 10, glide=0.5) + _partial(sr, .3, f * 1.5, .15, 12))
            for f in np.random.uniform(900, 1400, 10)]

def _synth_bubble(sr):
    return [_norm_clip(_partial(sr, .12, f, .5, 14, glide=1.2) +
                       _noise_burst(sr, .01, 400, .2, lowpass_hz=5000))
            for f in np.random.uniform(260, 420, 10)]

def _synth_asmr_tick(sr):
    return [_norm_clip(_noise_burst(sr, .045, 80, .4, lowpass_hz=7000) +
                       _partial(sr, .03, np.random.uniform(1900, 2300), .12, 60))
            for _ in range(10)]

def _synth_wood_block(sr):
    return [_norm_clip(_noise_burst(sr, .05, 55, .35, lowpass_hz=1600) +
                       _partial(sr, .09, np.random.uniform(170, 210), .4, 35))
            for _ in range(10)]

def _synth_harp(sr):
    return [_norm_clip(_karplus(sr, .7, f) + _partial(sr, .3, f * 2, .06, 10))
            for f in np.random.uniform(320, 640, 10)]

def _synth_vinyl(sr):
    return [_norm_clip(_noise_burst(sr, .02, 180, .3, lowpass_hz=3200) +
                       _partial(sr, .12, np.random.uniform(100, 130), .35, 22) +
                       _noise_burst(sr, .008, 500, .08, lowpass_hz=9000))
            for _ in range(10)]

def _synth_bell(sr):
    return [_norm_clip(_partial(sr, .9, f, .4, 3.2) + _partial(sr, .7, f * 2.76, .18, 4.0) +
                       _partial(sr, .4, f * 5.42, .06, 6.5))
            for f in np.random.uniform(780, 980, 10)]

SYNTH_GENERATORS = [
    _synth_music_box, _synth_kalimba, _synth_marimba, _synth_glass_drop, _synth_bubble,
    _synth_asmr_tick, _synth_wood_block, _synth_harp, _synth_vinyl, _synth_bell,
]

# ---------- Загрузка профилей ----------

@lru_cache(maxsize=24)
def _load_profile_samples(profile_idx, sr):
    if 0 <= profile_idx < len(SOUND_FILES):
        path = _resource_path(os.path.join("bundled_sounds", SOUND_FILES[profile_idx]))
        if not os.path.isfile(path) and profile_idx == 4:
            legacy = _resource_path(os.path.join("bundled_sounds", "05_computer_keyboard.ogg"))
            if os.path.isfile(legacy):
                path = legacy
        if not os.path.isfile(path):
            return ()
        try:
            raw = _decode_audio(path, sr=sr)
            return tuple(_extract_real_keypresses(raw, sr))
        except Exception:
            return ()
    gen = profile_idx - len(SOUND_FILES)
    if 0 <= gen < len(SYNTH_GENERATORS):
        try:
            return tuple(SYNTH_GENERATORS[gen](int(sr)))
        except Exception:
            return ()
    return ()

@lru_cache(maxsize=8)
def _load_custom_sound(path, sr, modified_time):
    data = _decode_audio(path, sr=sr, max_seconds=180)
    if len(data) == 0:
        return ()
    return tuple(_extract_real_keypresses(data, sr))

def _load_any_sound(path, sr=48000):
    return _load_custom_sound(path, sr, os.path.getmtime(path))

def preload_all_profiles(sr=48000):
    for i in range(len(SOUND_PROFILES)):
        try:
            _load_profile_samples(i, int(sr))
        except Exception:
            pass

def preview_profile(profile_idx, sr=48000, seconds=0.25):
    samples = _load_profile_samples(int(profile_idx), int(sr))
    if not samples:
        return None
    clip = max(samples, key=lambda it: float(np.sqrt(np.mean(np.asarray(it, np.float32) ** 2))))
    clip = np.asarray(clip[:int(sr * seconds)], dtype=np.float32).copy()
    peak = float(np.max(np.abs(clip))) if clip.size else 0.0
    if peak > 1e-6:
        clip *= 0.5 / peak
    tail = np.zeros(int(sr * 0.035), dtype=np.float32)
    return np.concatenate((clip, tail))

def build_synced_audio(events, total_dur, profile_idx, custom_wav=None, sr=48000):
    n_samples = max(sr, int(total_dur * sr) + sr // 2)
    stereo = np.zeros((n_samples, 2), dtype=np.float32)
    samples = ()
    if profile_idx == len(SOUND_PROFILES) and custom_wav and os.path.isfile(custom_wav):
        try:
            samples = _load_any_sound(custom_wav, sr=sr)
        except Exception:
            samples = ()
    elif 0 <= profile_idx < len(SOUND_PROFILES):
        samples = _load_profile_samples(profile_idx, sr)
    rng = random.Random()
    for t_sec, ch in events:
        pos = int(t_sec * sr)
        if pos >= n_samples or not samples:
            continue
        smp = samples[rng.randrange(len(samples))]
        if ch == " ":
            smp = smp[:min(len(smp), int(sr * 0.11))]
        elif ch == "\n":
            smp = smp[:min(len(smp), int(sr * 0.14))]
        vol = rng.uniform(0.82, 1.0)
        pan = rng.uniform(-0.12, 0.12)
        end = min(n_samples, pos + len(smp))
        seg = smp[:end - pos]
        stereo[pos:end, 0] += seg * vol * (1.0 - max(0.0, pan))
        stereo[pos:end, 1] += seg * vol * (1.0 + min(0.0, pan))
    peak = float(np.max(np.abs(stereo))) if stereo.size else 0.0
    if peak > 0.32:
        stereo *= 0.32 / peak
    return stereo
