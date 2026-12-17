"""Multiprocessing 1080p 30fps H.264 MP4 renderer + 4x4 Visual QA contact sheet builder."""
import os
import subprocess
from multiprocessing import Pool, cpu_count
import cv2
import numpy as np


def render_mp4_with_qa(render_fn, init_fn, n_frames, fps, audio_wav, out_mp4, qa_sheet_png, w=1920, h=1080):
    os.makedirs(os.path.dirname(out_mp4), exist_ok=True)
    os.makedirs(os.path.dirname(qa_sheet_png), exist_ok=True)

    ffmpeg_cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{w}x{h}", "-pix_fmt", "bgr24", "-r", str(fps),
        "-i", "-",
        "-i", audio_wav,
        "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        "-c:a", "aac", "-b:a", "192k", "-shortest",
        out_mp4
    ]
    proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)

    qa_indices = set(np.linspace(0, n_frames - 1, 16, dtype=int).tolist())
    qa_frames = {}

    n_workers = min(8, cpu_count())
    with Pool(processes=n_workers, initializer=init_fn) as pool:
        for fi, frame in enumerate(pool.imap(render_fn, range(n_frames), chunksize=8)):
            proc.stdin.write(frame.tobytes())
            if fi in qa_indices:
                qa_frames[fi] = cv2.resize(frame, (480, 270), interpolation=cv2.INTER_AREA)

    proc.stdin.close()
    ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"ffmpeg failed with exit code {ret}")

    sorted_keys = sorted(qa_frames.keys())
    rows = []
    for r in range(4):
        tiles = []
        for c in range(4):
            idx = sorted_keys[r * 4 + c]
            tile = qa_frames[idx].copy()
            label = f"t={idx / fps:.2f}s"
            cv2.putText(tile, label, (10, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.72, (0, 0, 0), 4, cv2.LINE_AA)
            cv2.putText(tile, label, (10, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.72, (255, 255, 255), 2, cv2.LINE_AA)
            tiles.append(tile)
        rows.append(np.hstack(tiles))
    cv2.imwrite(qa_sheet_png, np.vstack(rows))
    return out_mp4, qa_sheet_png
