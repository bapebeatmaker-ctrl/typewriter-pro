@lru_cache(maxsize=48)
def preview_profile(profile_idx, sr=48000):
    """Полноценное комфортное превью звука (серия из 6 нажатий для клавиатур)."""
    profile_idx, sr = int(profile_idx), int(sr)
    if profile_idx >= len(SOUND_FILES):
        samples = _synth_samples(profile_idx - len(SOUND_FILES), sr)
        if not samples:
            return None
        # 3 переливающиеся ноты для мелодичных пресетов 11-20
        out = np.zeros(int(sr * 0.72), dtype=np.float32)
        offsets = [0.0, 0.16, 0.32]
        notes_idx = [0, 2, 4]
        for off, ni in zip(offsets, notes_idx):
            s = np.asarray(samples[min(ni, len(samples) - 1)], dtype=np.float32)
            pos = int(off * sr)
            seg = s[: min(len(s), len(out) - pos)]
            out[pos : pos + len(seg)] += seg * 0.85
        clip = out
    else:
        samples = _load_profile_samples(profile_idx, sr)
        if not samples:
            # Мягкий встроенный резерв на случай отсутствия внешнего файла
            samples = _synth_samples(8, sr)
        if not samples:
            return None
        # Серия из 6 живых ударов клавиш (~0.78 сек), чтобы сразу услышать характер клавиатуры
        out = np.zeros(int(sr * 0.80), dtype=np.float32)
        r = random.Random(100 + profile_idx * 17)
        step_times = [0.0, 0.11, 0.21, 0.35, 0.46, 0.58]
        for idx_hit, t_off in enumerate(step_times):
            smp = np.asarray(samples[(idx_hit * 3) % len(samples)], dtype=np.float32)
            if idx_hit == 3:
                smp = smp[: min(len(smp), int(sr * 0.12))]
            pos = int(t_off * sr)
            seg = smp[: min(len(smp), len(out) - pos)]
            out[pos : pos + len(seg)] += seg * r.uniform(0.82, 1.0)
        clip = out

    peak = float(np.max(np.abs(clip))) if clip.size else 0.0
    if peak > 1e-6:
        clip *= min(1.0, 0.28 / peak)
    tail = np.zeros(int(sr * 0.04), dtype=np.float32)
    return np.concatenate((clip, tail))
