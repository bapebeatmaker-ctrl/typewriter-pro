import os
import random
import tempfile
import subprocess
import numpy as np
import soundfile as sf
import imageio_ffmpeg

SOUND_PROFILES = [
    "Классика офиса (Мягкая)",
    "Custom Creamy (Нежная)",
    "Thocky Deep (Бархат)",
    "iPhone Tap (iOS)",
    "Android Gboard (Мягкий)",
    "MacBook Laptop (Тонкий)",
    "Mechanical Blue (Звонкий)",
    "Газета: Хруст и отрыв",
    "Наклейка вырезки (Стикер)",
    "Печатная машинка (Ретро)",
    "Sci-Fi Терминал",
    "8-Bit Ретро",
    "+ Свой звук (MP3/WAV/OGG)",
]

def _load_any_sound(path, sr=48000):
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    tmp_wav = tempfile.mktemp(suffix=".wav")
    cmd = [ffmpeg, "-y", "-i", path, "-vn", "-ac", "1", "-ar", str(sr), "-acodec", "pcm_f32le", tmp_wav]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                   creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0, check=True)
    data, _ = sf.read(tmp_wav, dtype="float32")
    try: os.remove(tmp_wav)
    except OSError: pass
    # Авто-обрезка тишины в начале сэмпла для мгновенного срабатывания
    idx = np.where(np.abs(data) > 0.02)[0]
    if len(idx) > 0:
        data = data[max(0, idx[0] - 120):]
    return data[:sr // 2]

def _synth_click(profile, sr, is_space=False, is_enter=False, pitch_var=1.0):
    rng = np.random.default_rng()
    if "Газета" in profile:
        dur = 0.13 if is_enter else 0.095
        t = np.linspace(0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
        sig = np.zeros_like(t)
        # Серия сухих микро-тресков волокон бумаги (без шипящего белого шума)
        for _ in range(14 if is_enter else 9):
            p = int(rng.uniform(0.02, 0.85) * len(t))
            ln = min(len(t) - p, int(sr * rng.uniform(0.004, 0.011)))
            if ln > 4:
                lt = np.linspace(0, 1, ln, dtype=np.float32)
                imp = rng.normal(0, 1, ln).astype(np.float32) * np.exp(-lt * 6.0)
                imp = np.diff(imp, prepend=0.0)
                sig[p:p+ln] += imp * rng.uniform(0.4, 1.0)
        res = np.sin(2 * np.pi * (420.0 * pitch_var) * t) * np.exp(-t * 55.0) * 0.25
        return (sig * 0.85 + res).astype(np.float32)

    if "Наклейка" in profile:
        dur = 0.065
        t = np.linspace(0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
        thump = np.sin(2 * np.pi * (165.0 * pitch_var) * (1.0 - t * 6.0) * t) * np.exp(-t * 95.0) * 0.85
        crisp = np.diff(rng.normal(0, 1, len(t)).astype(np.float32), prepend=0.0) * np.exp(-t * 140.0) * 0.35
        return (thump + crisp).astype(np.float32)

    dur = 0.075 if is_enter else (0.06 if is_space else 0.045)
    t = np.linspace(0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
    noise = rng.normal(0, 0.5, len(t)).astype(np.float32)

    if "Классика офиса" in profile:
        f = (145.0 if is_space else (175.0 if is_enter else 235.0)) * pitch_var
        body = np.sin(2 * np.pi * f * (1.0 - t * 3.5) * t) * np.exp(-t * 95.0) * 0.85
        tap = np.sin(2 * np.pi * (980.0 * pitch_var) * t) * np.exp(-t * 210.0) * 0.35
        return (body + tap + noise * np.exp(-t * 180.0) * 0.15).astype(np.float32)

    if "Creamy" in profile:
        f = (210.0 if is_space else 340.0) * pitch_var
        pop = np.sin(2 * np.pi * f * (1.0 - t * 5.0) * t) * np.exp(-t * 105.0) * 0.9
        tick = np.sin(2 * np.pi * (1350.0 * pitch_var) * t) * np.exp(-t * 250.0) * 0.3
        return (pop + tick).astype(np.float32)

    if "Thocky" in profile:
        f = (155.0 if is_space else 245.0) * pitch_var
        return (np.sin(2 * np.pi * f * t) * np.exp(-t * 88.0) * 0.95 + noise * np.exp(-t * 200.0) * 0.15).astype(np.float32)

    if "iPhone" in profile:
        f = (1150.0 if is_space else 1650.0) * pitch_var
        return (np.sin(2 * np.pi * f * t) * np.exp(-t * 185.0) * 0.8 + noise * np.exp(-t * 260.0) * 0.2).astype(np.float32)

    if "Android" in profile:
        f = (520.0 if is_space else 780.0) * pitch_var
        return (np.sin(2 * np.pi * f * (1.0 - t * 4.0) * t) * np.exp(-t * 135.0) * 0.85).astype(np.float32)

    if "MacBook" in profile:
        f = (1350.0 if is_space else 1900.0) * pitch_var
        return ((np.sin(2 * np.pi * f * t) * 0.55 + noise * 0.45) * np.exp(-t * 240.0)).astype(np.float32)

    if "Mechanical" in profile:
        f = (2150.0 if not is_space else 950.0) * pitch_var
        return (np.sin(2 * np.pi * f * t) * np.exp(-t * 210.0) * 0.65 + np.sin(2 * np.pi * (240.0 * pitch_var) * t) * np.exp(-t * 85.0) * 0.45 + noise * np.exp(-t * 150.0) * 0.3).astype(np.float32)

    if "Печатная машинка" in profile:
        clack = noise * np.exp(-t * 110.0) * 0.75 + np.sin(2 * np.pi * (1350.0 * pitch_var) * t) * np.exp(-t * 140.0) * 0.5
        if is_enter:
            bt = np.linspace(0, 0.35, int(sr * 0.35), endpoint=False, dtype=np.float32)
            bell = np.sin(2 * np.pi * 2640.0 * bt) * np.exp(-bt * 9.0) * 0.55
            clack = np.pad(clack, (0, max(0, len(bell) - len(clack))))
            clack[:len(bell)] += bell
        return clack.astype(np.float32)

    if "Sci-Fi" in profile:
        f = (1800.0 if is_enter else 1200.0) * pitch_var
        return (np.sin(2 * np.pi * f * t) * np.exp(-t * 125.0) * 0.7).astype(np.float32)

    f = (440.0 if is_space else 880.0) * pitch_var
    return (np.sign(np.sin(2 * np.pi * f * t)) * np.exp(-t * 140.0) * 0.45).astype(np.float32)

def build_synced_audio(events, total_dur, profile_idx, custom_wav=None, sr=48000):
    n_samples = max(sr, int(total_dur * sr) + sr // 2)
    stereo = np.zeros((n_samples, 2), dtype=np.float32)
    prof = SOUND_PROFILES[profile_idx] if 0 <= profile_idx < len(SOUND_PROFILES) else SOUND_PROFILES[0]
    rng = random.Random(77)

    custom_data = None
    if "Свой звук" in prof and custom_wav:
        try: custom_data = _load_any_sound(custom_wav, sr=sr)
        except Exception: custom_data = None

    for t_sec, ch in events:
        pos = int(t_sec * sr)
        if pos >= n_samples: continue
        p_var, vol = rng.uniform(0.93, 1.07), rng.uniform(0.78, 1.0)
        if custom_data is not None and len(custom_data) > 0:
            step = max(1, int(round(1.0 / p_var)))
            smp = custom_data[::step] * vol
        else:
            smp = _synth_click(prof, sr, is_space=(ch == " "), is_enter=(ch == "\n"), pitch_var=p_var) * vol

        pan = rng.uniform(-0.2, 0.2)
        end = min(n_samples, pos + len(smp))
        seg = smp[:end - pos]
        stereo[pos:end, 0] += seg * (1.0 - max(0.0, pan))
        stereo[pos:end, 1] += seg * (1.0 + min(0.0, pan))

    peak = np.max(np.abs(stereo))
    return stereo / peak * 0.92 if peak > 0.92 else stereo
