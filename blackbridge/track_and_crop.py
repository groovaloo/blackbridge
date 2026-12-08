#!/usr/bin/env python3
"""Segue um ponto (template matching) ao longo de um clip e recorta em volta dele
frame a frame, para manter esse ponto sempre centrado no resultado final.

Uso:
    python3 track_and_crop.py input.mp4 output.mp4 \
        --template-frame 0 --template-box x,y,w,h \
        --crop-w 800 --crop-h 800
"""
import argparse
import subprocess
import sys
import cv2
import numpy as np


def extract_frames(path):
    cap = cv2.VideoCapture(path)
    fps = cap.get(cv2.CAP_PROP_FPS)
    frames = []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        frames.append(frame)
    cap.release()
    return frames, fps


def _track_range(frames, indices, box, template):
    x, y, w, h = box
    search_margin = 60
    prev_x, prev_y = x, y
    out = {}
    for i in indices:
        frame = frames[i]
        sx0 = max(0, prev_x - search_margin)
        sy0 = max(0, prev_y - search_margin)
        sx1 = min(frame.shape[1], prev_x + w + search_margin)
        sy1 = min(frame.shape[0], prev_y + h + search_margin)
        search = frame[sy0:sy1, sx0:sx1]
        res = cv2.matchTemplate(search, template, cv2.TM_CCOEFF_NORMED)
        _, _, _, max_loc = cv2.minMaxLoc(res)
        found_x = sx0 + max_loc[0]
        found_y = sy0 + max_loc[1]
        out[i] = (found_x + w // 2, found_y + h // 2)
        prev_x, prev_y = found_x, found_y
    return out


def track_points(frames, box, template_frame=0):
    x, y, w, h = box
    template = frames[template_frame][y:y + h, x:x + w]
    n = len(frames)
    forward = _track_range(frames, range(template_frame, n), box, template)
    backward = _track_range(frames, range(template_frame, -1, -1), box, template)
    merged = {**forward, **backward}
    return [merged[i] for i in range(n)]


def write_crop_video(frames, fps, centers, crop_w, crop_h, out_path):
    import os
    import shutil
    import tempfile

    fh, fw = frames[0].shape[:2]
    tmp_dir = tempfile.mkdtemp(prefix="track_crop_")
    try:
        for i, (frame, (cx, cy)) in enumerate(zip(frames, centers)):
            x0 = int(np.clip(cx - crop_w // 2, 0, fw - crop_w))
            y0 = int(np.clip(cy - crop_h // 2, 0, fh - crop_h))
            crop = frame[y0:y0 + crop_h, x0:x0 + crop_w]
            cv2.imwrite(os.path.join(tmp_dir, f"f_{i:04d}.png"), crop)
        result = subprocess.run(
            ["ffmpeg", "-y", "-framerate", str(fps), "-i",
             os.path.join(tmp_dir, "f_%04d.png"),
             "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p", out_path],
            capture_output=True,
        )
        if result.returncode != 0:
            print(result.stderr.decode(errors="replace")[-3000:], file=sys.stderr)
            sys.exit(1)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("output")
    ap.add_argument("--template-box", required=True, help="x,y,w,h do ponto a seguir")
    ap.add_argument("--template-frame", type=int, default=0)
    ap.add_argument("--crop-w", type=int, required=True)
    ap.add_argument("--crop-h", type=int, required=True)
    args = ap.parse_args()

    box = tuple(int(v) for v in args.template_box.split(","))
    frames, fps = extract_frames(args.input)
    if not frames:
        print("Sem frames.", file=sys.stderr)
        sys.exit(1)
    centers = track_points(frames, box, template_frame=args.template_frame)
    write_crop_video(frames, fps, centers, args.crop_w, args.crop_h, args.output)
    print(f"OK: {len(frames)} frames, centros de {centers[0]} a {centers[-1]}")


if __name__ == "__main__":
    main()
