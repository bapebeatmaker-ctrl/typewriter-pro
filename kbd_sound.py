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
    """Мягкий EQ + выравнивание громкости. Теперь УСИЛИВАЕТ тихие записи, чтобы их было слышно."""
    x = np.asarray(clip, dtype=np.float32).copy()
    if len(x) < 2:
        return x
    hp_a = (1.0 / (2.0 * np.pi * 95.0)) / ((1.0 / (2.0 * np.pi * 95.0)) + (1.0 / sr))
    lp_a = (1.0 / (2.0 * np.pi * 220.0)) / ((1.0 / (2.0 * np.pi * 220.0)) + (1.0 / sr))
    if _HAS_SCIPY:
        # Быстрые векторные фильтры вместо питоновских циклов по миллионам сэмплов.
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
        y *= 0.5 / peak  # нормализуем к комфортной громкости (и тихие, и громкие)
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

@lru_cache(maxsize=12)
def _load_profile_samples(profile_idx, sr):
    if not 0 <= profile_idx < len(SOUND_FILES):
        return ()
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

@lru_cache(maxsize=8)
def _load_custom_sound(path, sr, modified_time):
    data = _decode_audio(path, sr=sr, max_seconds=180)
    if len(data) == 0:
        return ()
    return tuple(_extract_real_keypresses(data, sr))

def _load_any_sound(path, sr=48000):
    return _load_custom_sound(path, sr, os.path.getmtime(path))

def preload_all_profiles(sr=48000):
    """Прогрев всех профилей в фоне, чтобы стрелки не тупили."""
    for i in range(len(SOUND_FILES)):
        try:
            _load_profile_samples(i, int(sr))
        except Exception:
            pass

def preview_profile(profile_idx, sr=48000):
    samples = _load_profile_samples(int(profile_idx), int(sr))
    if not samples:
        return None
    clip = max(samples, key=lambda it: float(np.sqrt(np.mean(np.asarray(it, np.float32) ** 2))))
    clip = np.asarray(clip[:int(sr * 0.22)], dtype=np.float32).copy()
    peak = float(np.max(np.abs(clip))) if clip.size else 0.0
    if peak > 1e-6:
        clip *= 0.5 / peak  # усиливаем тихие — теперь слышно все
    tail = np.zeros(int(sr * 0.035), dtype=np.float32)
    return np.concatenate((clip, tail))

def build_synced_audio(events, total_dur, profile_idx, custom_wav=None, sr=48000):
    n_samples = max(sr, int(total_dur * sr) + sr // 2)
    stereo = np.zeros((n_samples, 2), dtype=np.float32)
    samples = ()
    if profile_idx == len(SOUND_FILES) and custom_wav and os.path.isfile(custom_wav):
        try:
            samples = _load_any_sound(custom_wav, sr=sr)
        except Exception:
            samples = ()
    elif 0 <= profile_idx < len(SOUND_FILES):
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
