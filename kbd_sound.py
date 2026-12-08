import random
import numpy as np
import soundfile as sf

SOUND_PROFILES = [
    "iPhone Tap (iOS)", "Android Gboard", "Mechanical Blue",
    "Thocky Custom", "Vintage Typewriter", "MacBook Laptop",
    "Sci-Fi Terminal", "8-Bit Retro", "Newspaper Rustle (Бумага)", "Свой WAV файл"
]

def _synth_click(profile, sr, is_space=False, is_enter=False, pitch_var=1.0):
    dur = 0.14 if "Newspaper" in profile else (0.085 if is_enter else (0.065 if is_space else 0.045))
    t = np.linspace(0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
    env = np.exp(-t * (28.0 if "Newspaper" in profile else (45.0 if is_enter else 75.0)))
    noise = np.random.uniform(-1.0, 1.0, len(t)).astype(np.float32)

    if "Newspaper" in profile:
        # Хруст и шуршание газетной бумаги (полосно-пропускающий шум + микро-треск)
        diff1 = np.diff(noise, prepend=0.0)
        crackle = (np.abs(noise) > 0.78).astype(np.float32) * noise * 1.8
        mod = 0.6 + 0.4 * np.sin(2 * np.pi * (38.0 * pitch_var) * t)
        sig = (diff1 * 0.65 + crackle * 0.55) * mod * (1.25 if is_enter else 0.95)
    elif "iPhone" in profile:
        f = (1150.0 if is_space else 1650.0) * pitch_var
        sig = np.sin(2 * np.pi * f * t) * np.exp(-t * 180.0) * 0.75 + noise * np.exp(-t * 260.0) * 0.25
    elif "Android" in profile:
        f = (520.0 if is_space else 780.0) * pitch_var
        sig = np.sin(2 * np.pi * f * (1.0 - t * 4.0) * t) * np.exp(-t * 130.0) * 0.85
    elif "Mechanical" in profile:
        f = (2100.0 if not is_space else 950.0) * pitch_var
        click = np.sin(2 * np.pi * f * t) * np.exp(-t * 210.0)
        body = np.sin(2 * np.pi * (240.0 * pitch_var) * t) * np.exp(-t * 85.0)
        sig = click * 0.65 + body * 0.45 + noise * np.exp(-t * 150.0) * 0.35
    elif "Thocky" in profile:
        f = (190.0 if is_space else 290.0) * pitch_var
        sig = np.sin(2 * np.pi * f * t) * np.exp(-t * 95.0) * 0.9 + noise * np.exp(-t * 190.0) * 0.2
    elif "Vintage" in profile:
        f = 1350.0 * pitch_var
        clack = noise * np.exp(-t * 110.0) * 0.7 + np.sin(2 * np.pi * f * t) * np.exp(-t * 140.0) * 0.5
        if is_enter:
            bell_t = np.linspace(0, 0.35, int(sr * 0.35), endpoint=False, dtype=np.float32)
            bell = np.sin(2 * np.pi * 2640.0 * bell_t) * np.exp(-bell_t * 9.0) * 0.55
            clack = np.pad(clack, (0, max(0, len(bell) - len(clack))))
            clack[:len(bell)] += bell
        sig = clack
    elif "MacBook" in profile:
        f = (1400.0 if is_space else 1950.0) * pitch_var
        sig = (np.sin(2 * np.pi * f * t) * 0.5 + noise * 0.5) * np.exp(-t * 240.0)
    elif "Sci-Fi" in profile:
        f = (1800.0 if is_enter else 1200.0) * pitch_var
        sig = np.sin(2 * np.pi * f * t) * np.exp(-t * 120.0) * 0.7
    else:
        f = (440.0 if is_space else 880.0) * pitch_var
        sig = np.sign(np.sin(2 * np.pi * f * t)) * np.exp(-t * 140.0) * 0.45

    return (sig * env).astype(np.float32)

def build_synced_audio(events, total_dur, profile_idx, custom_wav=None, sr=48000):
    n_samples = max(sr, int(total_dur * sr) + sr // 2)
    stereo = np.zeros((n_samples, 2), dtype=np.float32)
    prof = SOUND_PROFILES[profile_idx] if 0 <= profile_idx < len(SOUND_PROFILES) else SOUND_PROFILES[0]
    rng = random.Random(77)

    custom_data = None
    if prof == "Свой WAV файл" and custom_wav:
        try:
            d, _ = sf.read(custom_wav, dtype="float32")
            custom_data = d[:, 0] if d.ndim > 1 else d
        except Exception:
            custom_data = None

    for t_sec, ch in events:
        pos = int(t_sec * sr)
        if pos >= n_samples:
            continue
        p_var = rng.uniform(0.92, 1.08)
        vol = rng.uniform(0.75, 1.0)
        if custom_data is not None:
            step = max(1, int(round(1.0 / p_var)))
            smp = custom_data[::step][:sr // 2] * vol
        else:
            smp = _synth_click(prof, sr, is_space=(ch == " "), is_enter=(ch == "\n"), pitch_var=p_var) * vol

        pan = rng.uniform(-0.22, 0.22)
        end = min(n_samples, pos + len(smp))
        seg = smp[:end - pos]
        stereo[pos:end, 0] += seg * (1.0 - max(0.0, pan))
        stereo[pos:end, 1] += seg * (1.0 + min(0.0, pan))

    peak = np.max(np.abs(stereo))
    return stereo / peak * 0.92 if peak > 0.92 else stereo
