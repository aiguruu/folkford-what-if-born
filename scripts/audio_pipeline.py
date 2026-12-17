"""V3.1 silence-detection beat sync, RMS vocal envelope extraction, procedural UI/impact/water/whip-pan SFX, and ffmpeg sidechaincompress broadcast VO+BGM+SFX mixer."""
import re
import subprocess
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, filtfilt

SR = 44100


def probe_audio_and_silences(audio_path, noise_db=-32, min_dur=0.18):
    dur_out = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", audio_path
    ]).decode().strip()
    duration = float(dur_out)

    proc = subprocess.run([
        "ffmpeg", "-i", audio_path,
        "-af", f"silencedetect=noise={noise_db}dB:d={min_dur}",
        "-f", "null", "-"
    ], capture_output=True, text=True)

    silences = []
    cur_start = None
    for line in proc.stderr.splitlines():
        m_s = re.search(r"silence_start:\s*([0-9.]+)", line)
        m_e = re.search(r"silence_end:\s*([0-9.]+)", line)
        if m_s:
            cur_start = float(m_s.group(1))
        if m_e and cur_start is not None:
            silences.append((cur_start, float(m_e.group(1))))
            cur_start = None
    return duration, silences


def extract_rms_envelope(audio_path, fps=30, smooth_win=3, threshold=0.14):
    """Extracts a normalized [0.0, 1.0] per-frame RMS vocal envelope and boolean speaking mask aligned to fps."""
    decode_sr = 16000
    raw = subprocess.check_output([
        "ffmpeg", "-v", "error", "-i", audio_path,
        "-ac", "1", "-ar", str(decode_sr), "-f", "f32le", "-"
    ])
    samples = np.frombuffer(raw, dtype=np.float32)
    if len(samples) == 0:
        return np.zeros(1, dtype=np.float32), np.zeros(1, dtype=bool)

    hop = max(1, int(round(decode_sr / float(fps))))
    n_frames = max(1, int(np.ceil(len(samples) / float(hop))))
    rms = np.zeros(n_frames, dtype=np.float32)
    for i in range(n_frames):
        seg = samples[i * hop:(i + 1) * hop]
        if len(seg) > 0:
            rms[i] = float(np.sqrt(np.mean(seg * seg)))

    # Robust 95th-percentile normalization so single loud plosives don't crush normal speech
    ref = float(np.percentile(rms, 95)) if np.any(rms > 0) else 1.0
    rms_norm = np.clip(rms / max(ref, 1e-6), 0.0, 1.0)

    if smooth_win > 1 and len(rms_norm) >= smooth_win:
        kernel = np.ones(smooth_win, dtype=np.float32) / float(smooth_win)
        rms_norm = np.convolve(rms_norm, kernel, mode="same").astype(np.float32)

    is_speaking = rms_norm >= threshold
    return rms_norm, is_speaking


def get_frame_rms(rms_env, frame_idx):
    """Safely fetches the normalized [0.0, 1.0] RMS value for a given frame index."""
    if rms_env is None or len(rms_env) == 0:
        return 0.0
    idx = max(0, min(len(rms_env) - 1, int(frame_idx)))
    return float(rms_env[idx])


def _lp(sig, cutoff):
    b, a = butter(4, min(0.95, cutoff / (SR / 2.0)), btype="low")
    return filtfilt(b, a, sig)


def _bp(sig, lo, hi):
    b, a = butter(3, [max(0.01, lo / (SR / 2.0)), min(0.95, hi / (SR / 2.0))], btype="band")
    return filtfilt(b, a, sig)


def sfx_whoosh(dur=0.55):
    t = np.linspace(0, dur, int(SR * dur))
    return _bp(np.random.randn(len(t)), 180, 1200) * (np.sin(np.pi * t / dur) ** 1.6) * 0.45


def sfx_pop(freq=560.0):
    dur = 0.14
    t = np.linspace(0, dur, int(SR * dur))
    f = freq * (1.0 + 0.45 * np.exp(-t * 35.0))
    return np.sin(2 * np.pi * f * t) * np.exp(-t * 28.0) * 0.55


def sfx_door_creak(dur=0.85):
    t = np.linspace(0, dur, int(SR * dur))
    f_mod = 290.0 + 75.0 * np.sin(2 * np.pi * 2.4 * t) - 60.0 * t
    phase = 2 * np.pi * np.cumsum(f_mod) / SR
    creak = 0.5 * np.sin(phase) + 0.3 * np.sin(2.02 * phase) + 0.2 * np.sin(3.05 * phase)
    env = (np.sin(np.pi * t / dur) ** 1.2) * (0.65 + 0.35 * np.sin(2 * np.pi * 14.0 * t))
    return _bp(creak * env, 220, 1800) * 0.28


def sfx_stamp_thud():
    dur = 0.42
    t = np.linspace(0, dur, int(SR * dur))
    f = 135.0 * np.exp(-t * 14.0) + 38.0
    sub = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9.5)
    slap = _lp(np.random.randn(len(t)), 900) * np.exp(-t * 42.0) * 0.8
    return (sub * 0.95 + slap * 0.55) * 0.95


def sfx_eerie_boom():
    dur = 1.15
    t = np.linspace(0, dur, int(SR * dur))
    f = 82.0 * np.exp(-t * 2.2) + 36.0
    sub = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 2.4)
    grit = _bp(np.random.randn(len(t)), 90, 420) * np.exp(-t * 5.0) * 0.35
    return (sub * 0.85 + grit) * 0.85


def sfx_counter_tick():
    dur = 0.05
    t = np.linspace(0, dur, int(SR * dur))
    return np.sin(2 * np.pi * 1150.0 * t) * np.exp(-t * 75.0) * 0.35


def sfx_water_splash(dur=0.75):
    """V3.1 procedural water splash SFX: plunge sub-thump + frothy broadband spray tail."""
    t = np.linspace(0, dur, int(SR * dur))
    plunge = np.sin(2 * np.pi * (160.0 * np.exp(-t * 10.0) + 52.0) * t) * np.exp(-t * 9.5) * 0.55
    spray = _bp(np.random.randn(len(t)), 550, 4200) * np.exp(-t * 4.2) * (1.0 - np.exp(-t * 45.0)) * 0.72
    bubbles = _bp(np.random.randn(len(t)), 1400, 3200) * (0.5 + 0.5 * np.sin(2 * np.pi * 24.0 * t)) * np.exp(-t * 5.5) * 0.25
    return np.clip(plunge + spray + bubbles, -0.95, 0.95)


def sfx_whip_pan(dur=0.22):
    """V3.1 crisp 6-frame whip-pan directional whoosh SFX."""
    t = np.linspace(0, dur, int(SR * dur))
    env = np.sin(np.pi * t / dur) ** 1.35
    noise = _bp(np.random.randn(len(t)), 320, 2600)
    return noise * env * 0.62


def sfx_wood_step(heavy=False):
    """V3.1 Foley wood floor / stair footstep (heavy=True for slow heavy boots)."""
    dur = 0.16 if heavy else 0.13
    t = np.linspace(0, dur, int(SR * dur))
    f0 = 78.0 if heavy else 125.0
    thud = np.sin(2 * np.pi * (f0 * np.exp(-t * 16.0) + 36.0) * t) * np.exp(-t * 24.0)
    tap = _bp(np.random.randn(len(t)), 280, 1400) * np.exp(-t * 36.0) * 0.45
    return np.clip((thud * 0.75 + tap) * (0.65 if heavy else 0.45), -0.9, 0.9)


def sfx_drawer_slide(dur=0.52):
    """V3.1 Foley wooden cutlery drawer slide with subtle metallic clink."""
    t = np.linspace(0, dur, int(SR * dur))
    env = np.sin(np.pi * t / dur) ** 1.1
    wood = _bp(np.random.randn(len(t)), 240, 1650) * env * 0.48
    clink = np.sin(2 * np.pi * 2450.0 * t) * np.exp(-np.maximum(0.0, t - 0.34) * 35.0) * (t >= 0.34) * 0.22
    return np.clip(wood + clink, -0.9, 0.9)


def sfx_rain_bed(dur=8.0):
    """V3.1 soft atmospheric night rain bed for exterior rain/mist shots."""
    t = np.linspace(0, dur, int(SR * dur))
    env = np.minimum(1.0, t / 0.5) * np.minimum(1.0, (dur - t) / 0.6)
    return np.clip(_bp(np.random.randn(len(t)), 900, 5200) * env * 0.14, -0.8, 0.8)


def mix_vo_bgm_sfx(vo_path, sfx_events, out_wav, duration, bgm_path=None,
                   bgm_volume=0.20, sfx_volume=0.58,
                   use_sidechain=True, sc_threshold=0.025, sc_ratio=6.0,
                   sc_attack=25, sc_release=320, sc_makeup=1.0):
    """Broadcast mixer combining VO, event-synced SFX, and BGM with real ffmpeg sidechaincompress ducking."""
    total_n = int(round(SR * duration))
    sfx_bus = np.zeros(total_n, dtype=np.float64)

    for sig, t_sec, gain in sfx_events:
        idx = int(round(t_sec * SR))
        end = min(total_n, idx + len(sig))
        if idx < total_n and end > idx:
            sfx_bus[idx:end] += sig[:end - idx] * gain

    sfx_wav = out_wav.replace(".wav", "_sfx_only.wav")
    peak = np.max(np.abs(sfx_bus)) + 1e-6
    wavfile.write(sfx_wav, SR, (np.clip(sfx_bus / max(1.0, peak), -0.98, 0.98) * 32767).astype(np.int16))

    if bgm_path:
        fade_out_start = max(0.0, duration - 1.0)
        if use_sidechain:
            filter_graph = (
                f"[0:a]aresample=44100,aformat=channel_layouts=stereo,apad=whole_dur={duration:.3f},volume=1.15,asplit=2[vo_mix][vo_sc];"
                f"[1:a]aresample=44100,aformat=channel_layouts=stereo,volume={sfx_volume:.2f}[sfx];"
                f"[2:a]aresample=44100,aformat=channel_layouts=stereo,atrim=0:{duration:.3f},"
                f"afade=t=in:st=0:d=0.6,afade=t=out:st={fade_out_start:.3f}:d=1.0,volume={bgm_volume:.2f}[bgm_raw];"
                f"[bgm_raw][vo_sc]sidechaincompress=threshold={sc_threshold:.4f}:ratio={sc_ratio:.2f}:"
                f"attack={sc_attack}:release={sc_release}:makeup={sc_makeup:.2f}:detection=rms[bgm_ducked];"
                "[vo_mix][sfx][bgm_ducked]amix=inputs=3:duration=first:dropout_transition=0:normalize=0,alimiter=limit=0.95[out]"
            )
        else:
            filter_graph = (
                f"[0:a]aresample=44100,aformat=channel_layouts=stereo,apad=whole_dur={duration:.3f},volume=1.15[vo];"
                f"[1:a]aresample=44100,aformat=channel_layouts=stereo,volume={sfx_volume:.2f}[sfx];"
                f"[2:a]aresample=44100,aformat=channel_layouts=stereo,atrim=0:{duration:.3f},"
                f"afade=t=in:st=0:d=0.6,afade=t=out:st={fade_out_start:.3f}:d=1.0,volume={bgm_volume:.2f}[bgm];"
                "[vo][sfx][bgm]amix=inputs=3:duration=first:dropout_transition=0:normalize=0,alimiter=limit=0.95[out]"
            )
        cmd = [
            "ffmpeg", "-y",
            "-i", vo_path,
            "-i", sfx_wav,
            "-stream_loop", "-1", "-i", bgm_path,
            "-filter_complex", filter_graph,
            "-map", "[out]", "-ar", "44100", "-ac", "2", out_wav
        ]
    else:
        cmd = [
            "ffmpeg", "-y",
            "-i", vo_path,
            "-i", sfx_wav,
            "-filter_complex",
            f"[0:a]aresample=44100,aformat=channel_layouts=stereo,apad=whole_dur={duration:.3f},volume=1.15[vo];"
            f"[1:a]aresample=44100,aformat=channel_layouts=stereo,volume={sfx_volume:.2f}[sfx];"
            "[vo][sfx]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,alimiter=limit=0.95[out]",
            "-map", "[out]", "-ar", "44100", "-ac", "2", out_wav
        ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return out_wav
