import os
import random
import tempfile
import subprocess
from functools import lru_cache

import numpy as np
import soundfile as sf
import imageio_ffmpeg

# 01–10: настоящие записи клавиатур и печатных машинок (качает GitHub Actions).
# 11–20: уникальные приятные звуки, синтезируются локально при первом запуске.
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
    "11. Музыкальная шкатулка — нежные ноты",
    "12. Калимба — тёплые язычки",
    "13. Маримба — мягкое дерево",
    "14. Стеклянные капли — чистый хрусталь",
    "15. Арфа — перебор струн",
    "16. Ханг-драм — космический барабан",
    "17. Кото — японская щипковая",
    "18. Колокольчики — тихий перезвон",
    "19. Тёплый винил — мягкий щелчок",
    "20. Пузырьки — весёлые капли",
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
    """Декодирует любой аудиоформат, который поддерживает FFmpeg."""
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    fd, tmp_wav = tempfile.mkstemp(suffix=".wav")
    os.close(fd)
    cmd = [
        ffmpeg, "-y", "-i", path, "-vn", "-ac", "1", "-ar", str(sr),
        "-t", str(max_seconds), "-acodec", "pcm_f32le", tmp_wav
    ]
    try:
        subprocess.run(
            cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            check=True
        )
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
    """Gentle EQ and output ceiling for comfortable listening."""
    x = np.asarray(clip, dtype=np.float32).copy()
    if len(x) < 2:
        return x
    hp_alpha = (1.0 / (2.0 * np.pi * 95.0)) / ((1.0 / (2.0 * np.pi * 95.0)) + (1.0 / sr))
    y = np.empty_like(x)
    previous_x = 0.0
    previous_y = 0.0
    for i, sample in enumerate(x):
        current = hp_alpha * (previous_y + float(sample) - previous_x)
        y[i] = current
        previous_x = float(sample)
        previous_y = current
    lp_alpha = (1.0 / (2.0 * np.pi * 220.0)) / ((1.0 / (2.0 * np.pi * 220.0)) + (1.0 / sr))
    low = np.empty_like(y)
    state = 0.0
    for i, sample in enumerate(y):
        state += lp_alpha * (float(sample) - state)
        low[i] = state
    y = y - low * 0.38
    peak = float(np.max(np.abs(y))) if y.size else 0.0
    if peak > 0.32:
        y *= 0.32 / peak
    return y.astype(np.float32)

def _extract_real_keypresses(data, sr):
    """
    Выделяет короткие фрагменты отдельных нажатий из настоящей записи.
    Сохраняет исходный тембр; не синтезирует ноты и не добавляет мелодию.
    """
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

    candidates = np.where(
        (env[1:-1] >= env[:-2]) &
        (env[1:-1] > env[2:]) &
        (env[1:-1] >= threshold)
    )[0] + 1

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
            peak = float(np.max(np.abs(clip)))
            if peak > 0.008:
                clips.append(_comfort_process(clip, sr))

    if len(clips) < 2:
        chunk = int(sr * 0.085)
        clips = [
            _comfort_process(data[i:i + chunk], sr)
            for i in range(0, max(0, len(data) - chunk), chunk)
            if np.max(np.abs(data[i:i + chunk])) > 0.008
        ]

    return clips[:180] or [_comfort_process(data[:int(sr * 0.12)], sr)]

@lru_cache(maxsize=12)
def _load_profile_samples(profile_idx, sr):
    if not 0 <= profile_idx < len(SOUND_FILES):
        return ()
    path = _resource_path(os.path.join("bundled_sounds", SOUND_FILES[profile_idx]))
    if not os.path.isfile(path) and profile_idx == 4:
        legacy_path = _resource_path(os.path.join("bundled_sounds", "05_computer_keyboard.ogg"))
        if os.path.isfile(legacy_path):
            path = legacy_path
    if not os.path.isfile(path):
        return ()
    try:
        raw = _decode_audio(path, sr=sr)
        return tuple(_extract_real_keypresses(raw, sr))
    except Exception:
        return ()

@lru_cache(maxsize=8)
def _load_custom_sound(path, sr, modified_time):
    data = _decode_audio(path, sr=sr, max_seconds=180)
    if len(data) == 0:
        return ()
    return tuple(_extract_real_keypresses(data, sr))

def _load_any_sound(path, sr=48000):
    """Совместимость со старым вызовом; поддерживает аудио через FFmpeg."""
    return _load_custom_sound(path, sr, os.path.getmtime(path))

# ---------------------------------------------------------------------------
# 11–20: уникальные мелодичные звуки. Чистый синтез, без скачивания файлов.
# Пентатоника — любые случайные ноты звучат приятно для уха.
# ---------------------------------------------------------------------------
_SYNTH_SCALE = [523.25, 587.33, 659.25, 783.99, 880.0, 1046.5, 1174.66, 1318.51]

def _synth_note(freq, sr, dur, partials, decay, attack=0.004, fall=0.0, rise=0.0, noise=0.0, seed=0):
    n = max(8, int(dur * sr))
    t = np.arange(n, dtype=np.float64) / sr
    f = np.full(n, float(freq), dtype=np.float64)
    if fall:
        f *= 1.0 + fall * np.exp(-t * 26.0)
    if rise:
        f *= 0.55 + 0.45 * (1.0 - np.exp(-t * 42.0))
    phase = 2.0 * np.pi * np.cumsum(f) / sr
    x = np.zeros(n, dtype=np.float64)
    for mult, amp in partials:
        x += amp * np.sin(phase * mult)
    env = np.exp(-t * decay)
    a = max(1, int(attack * sr))
    env[:a] *= np.linspace(0.0, 1.0, a)
    x *= env
    if noise > 0:
        rng = np.random.default_rng(seed)
        x += rng.standard_normal(n) * np.exp(-t * 95.0) * noise
    peak = float(np.max(np.abs(x))) or 1.0
    return (x * (0.26 / peak)).astype(np.float32)

def _vinyl_tick(sr, seed):
    n = int(0.13 * sr)
    t = np.arange(n, dtype=np.float64) / sr
    rng = np.random.default_rng(seed)
    raw = rng.standard_normal(n)
    lp = np.empty(n, dtype=np.float64)
    state = 0.0
    for i, v in enumerate(raw):
        state += 0.22 * (v - state)
        lp[i] = state
    x = lp * np.exp(-t * 70.0) * 0.8 + np.sin(2 * np.pi * 105.0 * t) * np.exp(-t * 45.0) * 0.7
    peak = float(np.max(np.abs(x))) or 1.0
    return (x * (0.22 / peak)).astype(np.float32)

@lru_cache(maxsize=24)
def _synth_samples(kind, sr):
    if kind == 8:  # тёплый винил
        return tuple(_comfort_process(_vinyl_tick(sr, 1000 + i), sr) for i in range(6))
    cfgs = {
        0: dict(mult=2.0, partials=[(1, 1), (3, 0.22), (6.1, 0.07)], decay=9, dur=0.5),
        1: dict(mult=1.0, partials=[(1, 1), (2.7, 0.18), (5.4, 0.06)], decay=7, dur=0.45, noise=0.02),
        2: dict(mult=1.0, partials=[(1, 1), (4, 0.32), (9.2, 0.05)], decay=10, dur=0.35, noise=0.03),
        3: dict(mult=2.0, partials=[(1, 1), (2.32, 0.12)], decay=8, dur=0.4, fall=0.35),
        4: dict(mult=1.0, partials=[(1, 1), (2, 0.5), (3, 0.26), (4, 0.13), (5, 0.06)], decay=6, dur=0.55, noise=0.012),
        5: dict(mult=0.5, partials=[(1, 1), (2, 0.45), (3.01, 0.2)], decay=5, dur=0.6),
        6: dict(mult=1.0, partials=[(1, 1), (2, 0.4), (3, 0.18), (4.2, 0.09)], decay=11, dur=0.3, noise=0.04),
        7: dict(mult=2.0, partials=[(1, 1), (2.76, 0.32), (5.4, 0.1), (8.9, 0.04)], decay=6.5, dur=0.55),
        9: dict(mult=1.5, partials=[(1, 1), (2, 0.14)], decay=14, dur=0.22, rise=1.0),
    }
    c = cfgs[kind]
    notes = []
    for i, f0 in enumerate(_SYNTH_SCALE):
        notes.append(_synth_note(f0 * c["mult"], sr, c["dur"], c["partials"], c["decay"],
                                 fall=c.get("fall", 0.0), rise=c.get("rise", 0.0),
                                 noise=c.get("noise", 0.0), seed=kind * 100 + i))
    return tuple(_comfort_process(n, sr) for n in notes)

@lru_cache(maxsize=48)
def preview_profile(profile_idx, sr=48000):
    """Короткий готовый превью-клип. Кэшируется — листание стрелками без задержки."""
    profile_idx, sr = int(profile_idx), int(sr)
    if profile_idx >= len(SOUND_FILES):
        samples = _synth_samples(profile_idx - len(SOUND_FILES), sr)
        if not samples:
            return None
        clip = np.asarray(samples[min(2, len(samples) - 1)][:int(sr * 0.4)], dtype=np.float32).copy()
    else:
        samples = _load_profile_samples(profile_idx, sr)
        if not samples:
            return None
        clip = max(samples, key=lambda item: float(np.sqrt(np.mean(np.asarray(item, dtype=np.float32) ** 2))))
        clip = np.asarray(clip[:int(sr * 0.22)], dtype=np.float32).copy()
    peak = float(np.max(np.abs(clip))) if clip.size else 0.0
    if peak > 1e-6:
        clip *= min(1.0, 0.20 / peak)
    tail = np.zeros(int(sr * 0.035), dtype=np.float32)
    return np.concatenate((clip, tail))

def warm_sound_previews(sr=48000):
    """Прогревает ВСЕ превью в фоне при старте — стрелки играют мгновенно."""
    for i in range(len(SOUND_PROFILES)):
        try:
            preview_profile(i, sr=sr)
        except Exception:
            pass

def build_synced_audio(events, total_dur, profile_idx, custom_wav=None, sr=48000):
    n_samples = max(sr, int(total_dur * sr) + sr // 2)
    stereo = np.zeros((n_samples, 2), dtype=np.float32)

    samples = ()
    if profile_idx == len(SOUND_PROFILES) and custom_wav and os.path.isfile(custom_wav):
        try:
            samples = _load_any_sound(custom_wav, sr=sr)
        except Exception:
            samples = ()
    elif 0 <= profile_idx < len(SOUND_FILES):
        samples = _load_profile_samples(profile_idx, sr)
    elif len(SOUND_FILES) <= profile_idx < len(SOUND_PROFILES):
        samples = _synth_samples(profile_idx - len(SOUND_FILES), sr)

    rng = random.Random()
    for t_sec, ch in events:
        pos = int(t_sec * sr)
        if pos >= n_samples:
            continue

        if samples:
            smp = samples[rng.randrange(len(samples))]
            if ch == " ":
                smp = smp[:min(len(smp), int(sr * 0.11))]
            elif ch == "\n":
                smp = smp[:min(len(smp), int(sr * 0.14))]
        else:
            continue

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
