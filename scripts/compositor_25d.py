"""V3.1 2.5D compositing, spatial-physics grounding, anchor-locked UI, hook cards, natural auto-blink (zero procedural oval mouths), waist-up walking, occluders/mirrors/mist/candlelight/water-splash FX, 6-frame Whip-Pan transitions, Stage 6 split-screen thumbnail generator, and specialty shot engine."""
from dataclasses import dataclass
import math
import os
import cairo
import cv2
import numpy as np

W, H = 1920, 1080

INK = (0.11, 0.086, 0.086)       # #1C1616
CREAM = (0.985, 0.968, 0.935)
WHITE = (1.0, 1.0, 1.0)
GOLD_1 = (0.86, 0.67, 0.28)
GOLD_2 = (0.64, 0.45, 0.16)
GOLD_HI = (0.96, 0.84, 0.48)
STAMP_RED = (0.80, 0.13, 0.13)


@dataclass
class CharacterAnchor:
    """Exact screen-space bounding and facial anchor returned by place_character()."""
    cx: float
    ground_y: float
    top_y: float
    width: float
    height: float
    head_x: float
    head_y: float
    mouth_x: float
    mouth_y: float
    facing: str = "right"
    opacity: float = 1.0


# ===================== EASING & MOTION =====================
def clamp(x, lo=0.0, hi=1.0):
    return lo if x < lo else (hi if x > hi else x)


def lerp(a, b, t):
    return a + (b - a) * t


def ease_out_cubic(t):
    t = clamp(t)
    return 1.0 - (1.0 - t) ** 3


def ease_in_out_cubic(t):
    t = clamp(t)
    return 4 * t * t * t if t < 0.5 else 1 - ((-2 * t + 2) ** 3) / 2


def spring_pop(t):
    t = clamp(t)
    if t <= 0.0:
        return 0.0
    if t >= 1.0:
        return 1.0
    return 1.0 + math.exp(-7.0 * t) * (-math.cos(13.0 * t))


def stamp_scale(t):
    t = clamp(t)
    if t < 0.65:
        u = t / 0.65
        return lerp(1.75, 0.96, u * u)
    u = (t - 0.65) / 0.35
    return lerp(0.96, 1.0, ease_out_cubic(u))


def shake_offset(t_since_hit, dur=0.22, amp=16.0):
    if t_since_hit < 0 or t_since_hit > dur:
        return 0.0, 0.0
    decay = (1.0 - t_since_hit / dur) ** 2
    dx = math.sin(t_since_hit * 145.0) * amp * decay
    dy = math.cos(t_since_hit * 190.0) * amp * 0.7 * decay
    return dx, dy


# ===================== ZERO-HALO MAGENTA CHROMA KEY =====================
def key_magenta(bgr, lo=20.0, hi=72.0):
    """Key pure #FF00FF magenta background with edge despill and enclosed-cavity preservation."""
    b = bgr[:, :, 0].astype(np.float32)
    g = bgr[:, :, 1].astype(np.float32)
    r = bgr[:, :, 2].astype(np.float32)

    mag = np.minimum(r, b) - g
    alpha = np.clip((hi - mag) / (hi - lo), 0.0, 1.0)

    a_u8 = (alpha * 255).astype(np.uint8)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    a_u8 = cv2.morphologyEx(a_u8, cv2.MORPH_OPEN, kernel)
    a_eroded = cv2.erode(a_u8, np.ones((2, 2), np.uint8), iterations=1)
    alpha = cv2.GaussianBlur(a_eroded.astype(np.float32) / 255.0, (3, 3), 0.7)

    spill = np.maximum(0.0, np.minimum(r, b) - g)
    spill_mask = np.clip(spill / 35.0, 0.0, 1.0)
    r_clean = r - spill * 0.85 * spill_mask
    b_clean = b - spill * 0.85 * spill_mask

    out = np.zeros((bgr.shape[0], bgr.shape[1], 4), dtype=np.uint8)
    out[:, :, 0] = np.clip(b_clean, 0, 255).astype(np.uint8)
    out[:, :, 1] = np.clip(g, 0, 255).astype(np.uint8)
    out[:, :, 2] = np.clip(r_clean, 0, 255).astype(np.uint8)
    out[:, :, 3] = np.clip(alpha * 255.0, 0, 255).astype(np.uint8)
    return out


def crop_rgba(rgba, pad=6):
    ys, xs = np.where(rgba[:, :, 3] > 20)
    if len(xs) == 0:
        return rgba
    x0 = max(0, int(xs.min()) - pad)
    x1 = min(rgba.shape[1], int(xs.max()) + pad)
    y0 = max(0, int(ys.min()) - pad)
    y1 = min(rgba.shape[0], int(ys.max()) + pad)
    return rgba[y0:y1, x0:x1].copy()


def split_character_sheet(bgr, min_width=30, pad=8):
    """Automatically key and split a horizontal multi-character magenta sheet into cropped BGRA sprites."""
    rgba = key_magenta(bgr)
    col_sum = (rgba[:, :, 3] > 25).sum(axis=0)
    sprites = []
    in_seg = False
    start = 0
    for x in range(rgba.shape[1]):
        if col_sum[x] > 12 and not in_seg:
            start = x
            in_seg = True
        elif col_sum[x] <= 12 and in_seg:
            if x - start >= min_width:
                sprites.append(crop_rgba(rgba[:, max(0, start - pad):min(rgba.shape[1], x + pad)], pad=4))
            in_seg = False
    if in_seg and rgba.shape[1] - start >= min_width:
        sprites.append(crop_rgba(rgba[:, max(0, start - pad):], pad=4))
    return sprites


# ===================== V3 RMS-DRIVEN AUTO-BLINK & MICRO-MOUTH =====================
def is_auto_blink(t, rms=0.0, blink_interval=3.4, blink_dur=0.13, seed=0):
    """Returns eyelid closure factor in [0.0, 1.0]. Blinks naturally on pauses and suppresses on loud speech peaks."""
    if rms > 0.42:
        return 0.0
    cycle_idx = int(math.floor((t + seed * 0.73) / blink_interval))
    # Deterministic organic jitter inside each blink window
    jitter = (math.sin(cycle_idx * 12.9898 + seed * 78.233) * 43758.5453) % 1.0
    blink_center = cycle_idx * blink_interval + blink_interval * (0.35 + 0.45 * jitter) - seed * 0.73
    dt = abs(t - blink_center)
    half_d = blink_dur * 0.5
    if dt >= half_d:
        return 0.0
    u = 1.0 - (dt / half_d)
    return math.sin(u * math.pi * 0.5)


def draw_facial_micro_overlays(dst_bgr, anchor: CharacterAnchor, t=0.0, rms=0.0,
                               blink=True, lip_sync=False,
                               eye_y_ratio=0.155, eye_dx_ratio=0.068,
                               mouth_w_ratio=0.085, blink_seed=0, skin_bgr=None):
    """V3.1: Draws ink-matched natural auto-blink eyelids ONLY. Procedural oval mouth patches are permanently removed (lip_sync is a no-op; use sprite_open_bgra cuts for close-up dialogue)."""
    _ = (lip_sync, mouth_w_ratio)
    if anchor.opacity < 0.25 or anchor.height < 40 or not blink:
        return

    blink_amt = is_auto_blink(t, rms=rms, seed=blink_seed)
    if blink_amt < 0.20:
        return

    h_img, w_img = dst_bgr.shape[:2]
    ink_bgr = (22, 22, 28)

    eye_y = int(round(anchor.top_y + anchor.height * eye_y_ratio))
    eye_dx = max(4, int(round(anchor.width * eye_dx_ratio)))
    eye_rx = max(3, int(round(anchor.width * 0.032)))
    eye_ry = max(2, int(round(eye_rx * 0.75 * blink_amt)))
    face_shift = int(round(anchor.width * (0.04 if anchor.facing == "right" else -0.04)))
    ex_l = int(round(anchor.head_x + face_shift - eye_dx))
    ex_r = int(round(anchor.head_x + face_shift + eye_dx))

    # Sample local skin tone just above eyes if not explicitly provided
    if skin_bgr is None:
        sy = int(clamp(eye_y - max(6, eye_rx * 2), 0, h_img - 1))
        sx = int(clamp(anchor.head_x + face_shift, 0, w_img - 1))
        sampled = dst_bgr[sy, sx].tolist()
        lid_color = (int(sampled[0]), int(sampled[1]), int(sampled[2]))
    else:
        lid_color = tuple(int(c) for c in skin_bgr)

    overlay = dst_bgr.copy()
    for ex in (ex_l, ex_r):
        if 4 <= ex < w_img - 4 and 4 <= eye_y < h_img - 4:
            cv2.ellipse(overlay, (ex, eye_y), (eye_rx, max(2, eye_ry)), 0, 0, 360, lid_color, -1, cv2.LINE_AA)
            cv2.ellipse(overlay, (ex, eye_y + max(1, eye_ry // 3)), (eye_rx, max(2, int(eye_rx * 0.35))),
                        0, 15, 165, ink_bgr, max(2, int(round(anchor.height * 0.0045))), cv2.LINE_AA)
    alpha = clamp(blink_amt * anchor.opacity, 0.0, 0.95)
    dst_bgr[:] = cv2.addWeighted(overlay, alpha, dst_bgr, 1.0 - alpha, 0.0)


# ===================== GROUNDED CHARACTER PLACEMENT =====================
def alpha_blend(dst_bgr, src_bgra, x, y, scale_x=1.0, scale_y=1.0, anchor="bottom_center", opacity=1.0, clip_rect=None):
    if opacity <= 0.005 or scale_x <= 0.005 or scale_y <= 0.005:
        return
    sh, sw = src_bgra.shape[:2]
    nw = max(1, int(round(sw * scale_x)))
    nh = max(1, int(round(sh * scale_y)))
    interp = cv2.INTER_AREA if (nw < sw or nh < sh) else cv2.INTER_CUBIC
    resized = cv2.resize(src_bgra, (nw, nh), interpolation=interp)

    if anchor == "bottom_center":
        x0, y0 = int(round(x - nw / 2.0)), int(round(y - nh))
    elif anchor == "top_left":
        x0, y0 = int(round(x)), int(round(y))
    else:
        x0, y0 = int(round(x - nw / 2.0)), int(round(y - nh / 2.0))

    H_d, W_d = dst_bgr.shape[:2]
    min_x, min_y, max_x, max_y = (0, 0, W_d, H_d) if clip_rect is None else clip_rect
    cx0, cy0 = max(min_x, x0), max(min_y, y0)
    cx1, cy1 = min(max_x, x0 + nw), min(max_y, y0 + nh)
    if cx0 >= cx1 or cy0 >= cy1:
        return

    sx0, sy0 = cx0 - x0, cy0 - y0
    patch = resized[sy0:sy0 + (cy1 - cy0), sx0:sx0 + (cx1 - cx0)]
    a = (patch[:, :, 3:4].astype(np.float32) / 255.0) * opacity
    dst_roi = dst_bgr[cy0:cy1, cx0:cx1].astype(np.float32)
    dst_bgr[cy0:cy1, cx0:cx1] = np.clip(patch[:, :, :3].astype(np.float32) * a + dst_roi * (1.0 - a), 0, 255).astype(np.uint8)


def draw_ground_shadow(dst_bgr, cx, ground_y, width_px, opacity=0.30, clip_rect=None):
    """Draws a grounded contact shadow ellipse beneath a character's feet."""
    if opacity <= 0.01 or width_px <= 4:
        return
    rx = max(10, int(round(width_px * 0.42)))
    ry = max(5, int(round(rx * 0.16)))
    overlay = dst_bgr.copy()
    cv2.ellipse(overlay, (int(round(cx)), int(round(ground_y - 2))), (rx, ry), 0, 0, 360, (18, 16, 16), -1, cv2.LINE_AA)
    if clip_rect is not None:
        x0, y0, x1, y1 = [int(round(v)) for v in clip_rect]
        x0, y0 = max(0, x0), max(0, y0)
        x1, y1 = min(dst_bgr.shape[1], x1), min(dst_bgr.shape[0], y1)
        if x1 > x0 and y1 > y0:
            dst_bgr[y0:y1, x0:x1] = cv2.addWeighted(overlay[y0:y1, x0:x1], opacity, dst_bgr[y0:y1, x0:x1], 1.0 - opacity, 0.0)
    else:
        dst_bgr[:] = cv2.addWeighted(overlay, opacity, dst_bgr, 1.0 - opacity, 0.0)


def place_character(dst_bgr, sprite_bgra, cx, ground_y, height_px, t=0.0,
                    facing="right", flip_x=False, opacity=1.0,
                    breathe=True, is_speaking=False, walk_bob=0.0,
                    shadow=True, clip_rect=None, head_ratio=0.17, mouth_ratio=0.23,
                    rms=0.0, auto_blink=False, lip_sync=False, blink_seed=0, skin_bgr=None,
                    sprite_open_bgra=None, rms_open_threshold=0.22):
    """Places a character with feet locked to ground_y, contact shadow, living motion, natural auto-blink, optional face-locked open-mouth variant cut (sprite_open_bgra), and returns CharacterAnchor. Procedural oval lip_sync is disabled in V3.1."""
    use_open = (sprite_open_bgra is not None) and (is_speaking or rms >= rms_open_threshold)
    chosen_spr = sprite_open_bgra if use_open else sprite_bgra
    spr = cv2.flip(chosen_spr, 1) if flip_x else chosen_spr
    sh, sw = spr.shape[:2]
    base_scale = height_px / float(sh)
    scaled_w = sw * base_scale

    breath_s = (1.0 + 0.008 * math.sin(t * 2.7)) if breathe else 1.0
    speaking_active = is_speaking or (rms > 0.12)
    speak_amp = 0.015 * max(0.6, rms) if rms > 0.12 else 0.012
    speak_s = (1.0 + speak_amp * abs(math.sin(t * 14.0))) if speaking_active else 1.0
    bob_y = -abs(math.sin(t * 10.0)) * walk_bob if walk_bob > 0.0 else 0.0

    sy = base_scale * breath_s * speak_s
    actual_h = sh * sy

    if shadow and opacity > 0.05:
        draw_ground_shadow(dst_bgr, cx, ground_y, scaled_w, opacity=0.28 * opacity, clip_rect=clip_rect)

    alpha_blend(dst_bgr, spr, cx, ground_y + bob_y, scale_x=base_scale, scale_y=sy,
                anchor="bottom_center", opacity=opacity, clip_rect=clip_rect)

    top_y = ground_y + bob_y - actual_h
    head_y = top_y + actual_h * head_ratio
    mouth_y = top_y + actual_h * mouth_ratio
    mouth_dx = scaled_w * (0.08 if facing == "right" else -0.08)

    anchor = CharacterAnchor(
        cx=cx, ground_y=ground_y, top_y=top_y, width=scaled_w, height=actual_h,
        head_x=cx, head_y=head_y, mouth_x=cx + mouth_dx, mouth_y=mouth_y,
        facing=facing, opacity=opacity
    )

    if auto_blink:
        draw_facial_micro_overlays(
            dst_bgr, anchor, t=t, rms=rms, blink=True, lip_sync=False,
            blink_seed=blink_seed, skin_bgr=skin_bgr
        )

    return anchor


def place_walking_character(dst_bgr, sprite_bgra, cx, bottom_y=H + 18, height_px=860, t=0.0,
                            facing="right", flip_x=False, opacity=1.0,
                            walk_speed=1.0, bob_px=12.0, sway_deg=1.35,
                            waist_crop_ratio=0.56, clip_rect=None,
                            rms=0.0, auto_blink=True, lip_sync=False, blink_seed=0,
                            head_ratio=0.28, mouth_ratio=0.39, skin_bgr=None,
                            sprite_open_bgra=None, is_speaking=False, rms_open_threshold=0.22):
    """V3.1 default walking framing: waist-up medium close-up anchored to bottom_y to prevent foot-sliding, with natural auto-blink and optional face-locked open-mouth variant cut."""
    use_open = (sprite_open_bgra is not None) and (is_speaking or rms >= rms_open_threshold)
    chosen_spr = sprite_open_bgra if use_open else sprite_bgra
    spr = cv2.flip(chosen_spr, 1) if flip_x else chosen_spr
    sh, sw = spr.shape[:2]
    crop_h = max(16, int(round(sh * clamp(waist_crop_ratio, 0.35, 0.85))))
    upper = spr[:crop_h, :, :].copy()

    # Subtle stride rotation sway around waist center
    angle = math.sin(t * 6.5 * walk_speed) * sway_deg
    if abs(angle) > 0.05:
        M = cv2.getRotationMatrix2D((sw / 2.0, float(crop_h)), angle, 1.0)
        upper = cv2.warpAffine(upper, M, (sw, crop_h), flags=cv2.INTER_CUBIC,
                               borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))

    base_scale = height_px / float(crop_h)
    scaled_w = sw * base_scale
    breath_s = 1.0 + 0.007 * math.sin(t * 2.8)
    speak_s = (1.0 + 0.012 * max(0.5, rms) * abs(math.sin(t * 14.0))) if rms > 0.12 else 1.0
    sy = base_scale * breath_s * speak_s
    actual_h = crop_h * sy
    bob_y = -abs(math.sin(t * 7.2 * walk_speed)) * bob_px

    alpha_blend(dst_bgr, upper, cx, bottom_y + bob_y, scale_x=base_scale, scale_y=sy,
                anchor="bottom_center", opacity=opacity, clip_rect=clip_rect)

    top_y = bottom_y + bob_y - actual_h
    head_y = top_y + actual_h * head_ratio
    mouth_y = top_y + actual_h * mouth_ratio
    mouth_dx = scaled_w * (0.08 if facing == "right" else -0.08)

    anchor = CharacterAnchor(
        cx=cx, ground_y=bottom_y, top_y=top_y, width=scaled_w, height=actual_h,
        head_x=cx, head_y=head_y, mouth_x=cx + mouth_dx, mouth_y=mouth_y,
        facing=facing, opacity=opacity
    )

    if auto_blink:
        # Scale eye_y_ratio for waist-up crop coordinates (procedural oval mouth disabled in V3.1)
        draw_facial_micro_overlays(
            dst_bgr, anchor, t=t, rms=rms, blink=True, lip_sync=False,
            eye_y_ratio=head_ratio * 0.90, eye_dx_ratio=0.070,
            blink_seed=blink_seed, skin_bgr=skin_bgr
        )

    return anchor


def place_character_through_doorway(dst_bgr, sprite_bgra, cx, ground_y, height_px, door_rect, **kwargs):
    """Clips a character strictly inside an open doorway rect so entry/exit never floats across walls."""
    return place_character(dst_bgr, sprite_bgra, cx, ground_y, height_px, clip_rect=door_rect, **kwargs)


# ===================== V3 HOOK TITLE CARD & PARTICLE OVERLAYS =====================
def draw_particle_overlay(ctx, t, mode="embers", count=46, out_w=W, out_h=H):
    """Draws embers, fire sparks, or rain-night streaks on a Cairo context."""
    ctx.save()
    if mode in ("embers", "fire"):
        if mode == "fire":
            glow = cairo.LinearGradient(0, out_h, 0, out_h * 0.48)
            glow.add_color_stop_rgba(0.0, 0.96, 0.34, 0.06, 0.42 + 0.08 * math.sin(t * 9.0))
            glow.add_color_stop_rgba(0.5, 0.92, 0.20, 0.04, 0.16)
            glow.add_color_stop_rgba(1.0, 0.92, 0.20, 0.04, 0.0)
            ctx.rectangle(0, out_h * 0.48, out_w, out_h * 0.52)
            ctx.set_source(glow)
            ctx.fill()
        for i in range(count):
            seed = i * 29.7 + 5.3
            speed_y = 140.0 + (i % 7) * 42.0
            y = out_h - ((seed * 131.0 + t * speed_y) % (out_h + 160)) + 80
            x = (seed * 257.0 + t * (28.0 + (i % 5) * 14.0) + math.sin(t * 2.6 + seed) * 58.0) % (out_w + 80) - 40
            r = 2.5 + (i % 5) * 1.4
            flicker = 0.55 + 0.45 * math.sin(t * 11.0 + seed)
            # Soft ember halo
            ctx.arc(x, y, r * 2.6, 0, 2 * math.pi)
            ctx.set_source_rgba(1.0, 0.45, 0.08, 0.24 * flicker)
            ctx.fill()
            # Hot core
            ctx.arc(x, y, r, 0, 2 * math.pi)
            ctx.set_source_rgba(1.0, 0.88 if i % 3 == 0 else 0.62, 0.22, 0.92 * flicker)
            ctx.fill()
    elif mode == "sparks":
        for i in range(count):
            seed = i * 41.3 + 2.1
            speed_y = 260.0 + (i % 6) * 65.0
            y = out_h - ((seed * 97.0 + t * speed_y) % (out_h + 140)) + 70
            dx = 95.0 + (i % 4) * 35.0
            x = (seed * 193.0 + t * dx + math.sin(t * 4.5 + seed) * 35.0) % (out_w + 80) - 40
            ctx.set_line_width(2.2 + (i % 3))
            ctx.set_source_rgba(1.0, 0.78, 0.28, 0.85)
            ctx.move_to(x, y)
            ctx.line_to(x - dx * 0.06, y + speed_y * 0.06)
            ctx.stroke()
    elif mode == "rain":
        # Moody cool blue-night tint
        ctx.rectangle(0, 0, out_w, out_h)
        ctx.set_source_rgba(0.05, 0.10, 0.18, 0.22)
        ctx.fill()
        # Brief subtle lightning pulse every ~2.6s
        if abs((t % 2.6) - 1.15) < 0.08:
            ctx.rectangle(0, 0, out_w, out_h)
            ctx.set_source_rgba(0.85, 0.92, 1.0, 0.18)
            ctx.fill()
        rain_n = max(count, 85)
        for i in range(rain_n):
            seed = i * 19.3 + 3.7
            speed = 1150.0 + (i % 6) * 180.0
            y = (seed * 173.0 + t * speed) % (out_h + 120) - 60
            x = (seed * 311.0 - t * 220.0) % (out_w + 160) - 80
            length = 28.0 + (i % 4) * 14.0
            ctx.set_line_width(1.6 + (i % 2) * 0.8)
            ctx.set_source_rgba(0.76, 0.86, 0.98, 0.36 + (i % 3) * 0.12)
            ctx.move_to(x, y)
            ctx.line_to(x - length * 0.22, y + length)
            ctx.stroke()
    ctx.restore()


def draw_hook_title_card(bg_bgr, hero_bgra, title_lines, t, duration=3.0,
                         subtitle=None, particle_mode="embers",
                         push_start_scale=1.03, push_end_scale=1.18,
                         hero_height=960, hero_x_ratio=0.73, title_x=115,
                         accent_rgb=STAMP_RED, out_w=W, out_h=H):
    """V3 3-second strong opening hook title card: bold title + hero close-up + embers/fire/rain particles + frame-1 push-in."""
    p = clamp(t / max(0.1, duration), 0.0, 1.0)
    # Active push-in starting immediately on frame 0 (t=0.0)
    bg_scale = lerp(push_start_scale, push_end_scale, ease_out_cubic(p))
    ih, iw = bg_bgr.shape[:2]
    frame = camera_crop(bg_bgr, iw * 0.50, ih * 0.50, bg_scale, out_w=out_w, out_h=out_h)

    # Dark dramatic left-side readability gradient for stacked title
    grad_x = np.linspace(0.32, 0.92, out_w, dtype=np.float32)[None, :, None]
    frame = np.clip(frame.astype(np.float32) * grad_x, 0, 255).astype(np.uint8)

    # Back-layer particles behind hero
    surf_back = bgr_to_cairo_surface(frame)
    ctx_b = cairo.Context(surf_back)
    draw_particle_overlay(ctx_b, t, mode=particle_mode, count=24, out_w=out_w, out_h=out_h)
    frame = cairo_surface_to_bgr(surf_back)

    # Hero close-up with slightly stronger 2.5D parallax push-in
    hero_push = lerp(1.00, 1.14, ease_out_cubic(p))
    hero_h_now = hero_height * hero_push
    hero_cx = out_w * hero_x_ratio + lerp(16.0, -14.0, ease_out_cubic(p))
    # Crop slightly below chest if full-body sprite is passed so it reads as dramatic close-up
    sh_h = hero_bgra.shape[0]
    hero_crop = hero_bgra[:max(32, int(round(sh_h * 0.68))), :, :]
    s_hero = hero_h_now / float(hero_crop.shape[0])
    alpha_blend(frame, hero_crop, hero_cx, out_h + 36, scale_x=s_hero, scale_y=s_hero,
                anchor="bottom_center", opacity=1.0)

    # Foreground particles + bold stacked comic title
    surf = bgr_to_cairo_surface(frame)
    ctx = cairo.Context(surf)
    draw_particle_overlay(ctx, t, mode=particle_mode, count=36, out_w=out_w, out_h=out_h)

    # Title slam/pop enters immediately on frame 0 (never blank at t=0)
    title_pop = lerp(0.88, 1.0, ease_out_cubic(clamp(t / 0.28)))
    lines = [title_lines] if isinstance(title_lines, str) else list(title_lines)
    n_lines = max(1, len(lines))
    font_sz = 112 if n_lines <= 3 else 92
    line_gap = int(font_sz * 1.14)
    start_y = out_h * 0.50 - (n_lines - 1) * line_gap * 0.5 + 18

    ctx.save()
    ctx.translate(title_x, start_y)
    ctx.scale(title_pop, title_pop)
    ctx.select_font_face("Nimbus Sans Narrow", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(font_sz)
    for idx, ln in enumerate(lines):
        y_off = idx * line_gap
        is_accent = (idx == n_lines - 1 and n_lines > 1)
        # Drop shadow
        ctx.move_to(8, y_off + 9)
        ctx.text_path(ln)
        ctx.set_source_rgba(0, 0, 0, 0.55)
        ctx.fill()
        # Thick comic ink outline + fill
        ctx.move_to(0, y_off)
        ctx.text_path(ln)
        ctx.set_source_rgb(*INK)
        ctx.set_line_width(18.0)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.stroke_preserve()
        ctx.set_source_rgb(*(accent_rgb if is_accent else CREAM))
        ctx.fill()

    if subtitle:
        ctx.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(34)
        ext = ctx.text_extents(subtitle)
        by = (n_lines - 1) * line_gap + 44
        rounded_rect(ctx, -4, by, ext.width + 44, 54, 8)
        ctx.set_source_rgba(0.08, 0.08, 0.09, 0.90)
        ctx.fill_preserve()
        ctx.set_source_rgba(*GOLD_HI, 0.95)
        ctx.set_line_width(3.5)
        ctx.stroke()
        ctx.set_source_rgb(*CREAM)
        ctx.move_to(18 - ext.x_bearing, by + 27 - ext.height / 2 - ext.y_bearing)
        ctx.show_text(subtitle)
    ctx.restore()

    return apply_vignette(cairo_surface_to_bgr(surf), 0.28)


# ===================== V3 OCCLUDERS, MIRROR REFLECTION, MIST & CANDLELIGHT =====================
def draw_foreground_occluder(dst_bgr, style="railing", t=0.0, parallax_x=0.0,
                             color_rgb=(0.14, 0.11, 0.10), opacity=0.96,
                             blur_sigma=1.2, out_w=W, out_h=H):
    """Draws foreground depth occluder layers (railing, window_frame, door_jamb, bars) over characters.
    V3.1 rule: style='window_frame' is strictly reserved for exterior-to-interior peeking-through-window shots; NEVER apply it to standard interior two-person dialogue scenes."""
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, out_w, out_h)
    ctx = cairo.Context(surf)
    r, g, b = color_rgb
    hi = (min(1.0, r + 0.14), min(1.0, g + 0.11), min(1.0, b + 0.09))

    if style == "railing":
        rail_y = int(out_h * 0.74)
        # Balusters with parallax shift
        spacing = 155
        offset = int(round(parallax_x)) % spacing
        for x in range(-spacing + offset, out_w + spacing, spacing):
            ctx.rectangle(x, rail_y + 24, 28, out_h - rail_y)
            ctx.set_source_rgba(r, g, b, opacity)
            ctx.fill_preserve()
            ctx.set_source_rgba(*INK, opacity)
            ctx.set_line_width(4.0)
            ctx.stroke()
        # Top handrail beam
        ctx.rectangle(-20, rail_y, out_w + 40, 34)
        ctx.set_source_rgba(*hi, opacity)
        ctx.fill_preserve()
        ctx.set_source_rgba(*INK, opacity)
        ctx.set_line_width(5.0)
        ctx.stroke()
    elif style == "window_frame":
        frame_w = 88
        # Outer dark casement border
        ctx.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
        ctx.rectangle(0, 0, out_w, out_h)
        ctx.rectangle(frame_w, frame_w, out_w - 2 * frame_w, out_h - 2 * frame_w)
        ctx.set_source_rgba(r, g, b, opacity)
        ctx.fill()
        # Center vertical and horizontal mullions with subtle parallax
        mx = out_w * 0.5 + parallax_x * 0.35
        my = out_h * 0.52
        ctx.rectangle(mx - 18, frame_w, 36, out_h - 2 * frame_w)
        ctx.rectangle(frame_w, my - 16, out_w - 2 * frame_w, 32)
        ctx.set_source_rgba(*hi, opacity)
        ctx.fill()
        ctx.set_source_rgba(*INK, opacity)
        ctx.set_line_width(5.0)
        ctx.rectangle(frame_w, frame_w, out_w - 2 * frame_w, out_h - 2 * frame_w)
        ctx.stroke()
    elif style == "door_jamb":
        pillar_w = 190
        shift = parallax_x * 0.4
        ctx.rectangle(-40 + shift, 0, pillar_w + 40, out_h)
        ctx.rectangle(out_w - pillar_w + shift, 0, pillar_w + 40, out_h)
        ctx.rectangle(0, 0, out_w, 56)
        ctx.set_source_rgba(r, g, b, opacity)
        ctx.fill()
    elif style == "bars":
        spacing = 210
        offset = int(round(parallax_x)) % spacing
        for x in range(-spacing + offset, out_w + spacing, spacing):
            ctx.rectangle(x, 0, 26, out_h)
            ctx.set_source_rgba(r, g, b, opacity)
            ctx.fill_preserve()
            ctx.set_source_rgba(*INK, opacity)
            ctx.set_line_width(4.0)
            ctx.stroke()

    rgba = np.frombuffer(surf.get_data(), dtype=np.uint8).reshape((out_h, out_w, 4)).copy()
    if blur_sigma > 0.2:
        rgba = cv2.GaussianBlur(rgba, (0, 0), sigmaX=blur_sigma, sigmaY=blur_sigma)
    alpha_blend(dst_bgr, rgba, 0, 0, scale_x=1.0, scale_y=1.0, anchor="top_left", opacity=1.0)
    return dst_bgr


def draw_mirror_reflection(dst_bgr, mirror_rect, sprite_bgra,
                           refl_cx_rel=0.5, refl_bottom_rel=1.08, refl_height_px=None,
                           flip_x=True, tint_bgr=(215, 228, 222), opacity=0.78,
                           glass_sheen=0.22, shape="rect", border_thickness=8):
    """Composites a real-time clipped reflection inside a vanity/wall mirror with glass tint & sheen."""
    x0, y0, x1, y1 = [int(round(v)) for v in mirror_rect]
    mw, mh = max(4, x1 - x0), max(4, y1 - y0)
    x0c, y0c = max(0, x0), max(0, y0)
    x1c, y1c = min(dst_bgr.shape[1], x1), min(dst_bgr.shape[0], y1)
    if x1c <= x0c or y1c <= y0c:
        return dst_bgr

    # Render reflection onto a local copy of the mirror ROI
    roi_orig = dst_bgr[y0c:y1c, x0c:x1c].copy()
    roi_work = roi_orig.copy()

    spr = cv2.flip(sprite_bgra, 1) if flip_x else sprite_bgra.copy()
    rh = float(refl_height_px) if refl_height_px is not None else mh * 0.92
    scale = rh / float(spr.shape[0])
    local_cx = (x0 + mw * refl_cx_rel) - x0c
    local_by = (y0 + mh * refl_bottom_rel) - y0c

    alpha_blend(roi_work, spr, local_cx, local_by, scale_x=scale, scale_y=scale,
                anchor="bottom_center", opacity=opacity)

    # Apply subtle cool mirror glass tint
    tint = np.array(tint_bgr, dtype=np.float32) / 255.0
    roi_work = np.clip(roi_work.astype(np.float32) * (0.82 + 0.18 * tint), 0, 255).astype(np.uint8)

    # Diagonal specular glass sheen streaks
    if glass_sheen > 0.01:
        sheen = roi_work.copy()
        h_r, w_r = roi_work.shape[:2]
        pts1 = np.array([[int(w_r * 0.14), 0], [int(w_r * 0.28), 0], [0, int(h_r * 0.45)], [0, int(h_r * 0.24)]], np.int32)
        pts2 = np.array([[int(w_r * 0.58), 0], [int(w_r * 0.65), 0], [int(w_r * 0.18), h_r], [int(w_r * 0.10), h_r]], np.int32)
        cv2.fillPoly(sheen, [pts1, pts2], (245, 250, 252))
        roi_work = cv2.addWeighted(sheen, clamp(glass_sheen, 0.0, 0.5), roi_work, 1.0 - clamp(glass_sheen, 0.0, 0.5), 0.0)

    # Clip to oval or rect mirror mask
    mask = np.zeros((y1c - y0c, x1c - x0c), dtype=np.uint8)
    if shape == "oval":
        cv2.ellipse(mask, ((x1c - x0c) // 2, (y1c - y0c) // 2),
                    (max(2, (x1c - x0c) // 2 - 2), max(2, (y1c - y0c) // 2 - 2)), 0, 0, 360, 255, -1, cv2.LINE_AA)
    else:
        mask[:, :] = 255

    m_f = (mask.astype(np.float32) / 255.0)[:, :, None]
    dst_bgr[y0c:y1c, x0c:x1c] = np.clip(roi_work.astype(np.float32) * m_f + roi_orig.astype(np.float32) * (1.0 - m_f), 0, 255).astype(np.uint8)

    if border_thickness > 0:
        if shape == "oval":
            cv2.ellipse(dst_bgr, ((x0 + x1) // 2, (y0 + y1) // 2), (mw // 2, mh // 2),
                        0, 0, 360, (22, 22, 28), border_thickness, cv2.LINE_AA)
        else:
            cv2.rectangle(dst_bgr, (x0, y0), (x1, y1), (22, 22, 28), border_thickness, cv2.LINE_AA)
    return dst_bgr


def draw_mist_layer(dst_bgr, t, density=0.30, speed=32.0, y_start_ratio=0.52,
                    color_bgr=(218, 224, 232), layers=3):
    """Multi-layer drifting procedural low-lying mist/fog overlay."""
    if density <= 0.005:
        return dst_bgr
    h, w = dst_bgr.shape[:2]
    y0 = int(clamp(y_start_ratio, 0.0, 0.95) * h)
    band_h = h - y0
    if band_h <= 4:
        return dst_bgr

    # Compute mist field at 1/4 resolution for fast 30fps rendering, then upscale smoothly
    sw, sh = max(32, w // 4), max(16, band_h // 4)
    xs = np.linspace(0.0, 1.0, sw, dtype=np.float32)[None, :]
    ys = np.linspace(0.0, 1.0, sh, dtype=np.float32)[:, None]

    field = np.zeros((sh, sw), dtype=np.float32)
    for k in range(max(1, layers)):
        freq_x = 2.6 + k * 1.9
        freq_y = 1.8 + k * 1.4
        drift = (t * speed * (0.0008 + k * 0.00045)) * (1.0 if k % 2 == 0 else -0.75)
        wave = 0.5 + 0.5 * np.sin(2.0 * math.pi * (xs * freq_x + drift) + np.cos(2.0 * math.pi * (ys * freq_y + k * 0.37)))
        field += wave / float(layers)

    # Vertical fade-in from y0 downward so mist hugs the ground naturally
    v_fade = np.power(ys, 1.35)
    alpha_small = np.clip(field * v_fade * density, 0.0, 0.85)
    alpha = cv2.resize(alpha_small, (w, band_h), interpolation=cv2.INTER_LINEAR)[:, :, None]

    mist_col = np.array(color_bgr, dtype=np.float32)[None, None, :]
    roi = dst_bgr[y0:h, :].astype(np.float32)
    dst_bgr[y0:h, :] = np.clip(roi * (1.0 - alpha) + mist_col * alpha, 0, 255).astype(np.uint8)
    return dst_bgr


def draw_candlelight_fx(dst_bgr, light_xy, t, radius=420.0, intensity=0.45,
                        flicker_speed=11.0, draw_flame=True, seed=7):
    """Warm flickering radial candlelight illumination + optional stylized comic flame."""
    h, w = dst_bgr.shape[:2]
    lx, ly = float(light_xy[0]), float(light_xy[1])
    flicker = (1.0 + 0.11 * math.sin(t * flicker_speed + seed)
               + 0.07 * math.sin(t * flicker_speed * 2.37 + seed * 1.9)
               + 0.04 * math.cos(t * flicker_speed * 4.1 + seed * 0.7))
    eff_r = max(24.0, radius * (0.96 + 0.05 * flicker))
    eff_int = clamp(intensity * flicker, 0.0, 0.95)

    # Compute radial falloff at 1/4 resolution for speed
    sw, sh = w // 4, h // 4
    Y, X = np.ogrid[:sh, :sw]
    dx = (X * 4.0) - lx
    dy = (Y * 4.0) - ly
    dist = np.sqrt(dx * dx + dy * dy)
    falloff = np.clip(1.0 - dist / eff_r, 0.0, 1.0) ** 2.1
    glow = cv2.resize(falloff.astype(np.float32), (w, h), interpolation=cv2.INTER_LINEAR)[:, :, None]

    # Warm amber-gold additive/screen illumination (BGR)
    warm_bgr = np.array([38.0, 138.0, 245.0], dtype=np.float32)[None, None, :]
    base = dst_bgr.astype(np.float32)
    lit = base + warm_bgr * glow * eff_int
    dst_bgr[:] = np.clip(lit, 0, 255).astype(np.uint8)

    if draw_flame:
        sway = math.sin(t * flicker_speed * 1.3 + seed) * 3.5
        fh = 26.0 * (0.92 + 0.12 * flicker)
        fw = 11.0
        # Outer orange teardrop
        pts_out = np.array([
            [lx + sway, ly - fh],
            [lx + fw, ly - fh * 0.25],
            [lx, ly + 4],
            [lx - fw, ly - fh * 0.25],
        ], np.int32)
        cv2.fillPoly(dst_bgr, [pts_out], (40, 145, 255), cv2.LINE_AA)
        # Bright yellow-white core
        pts_in = np.array([
            [lx + sway * 0.5, ly - fh * 0.65],
            [lx + fw * 0.52, ly - fh * 0.18],
            [lx, ly + 1],
            [lx - fw * 0.52, ly - fh * 0.18],
        ], np.int32)
        cv2.fillPoly(dst_bgr, [pts_in], (190, 245, 255), cv2.LINE_AA)
    return dst_bgr


# ===================== CAMERA & SPECIALTY SHOTS =====================
def camera_crop(img_bgr, target_cx, target_cy, scale, out_w=W, out_h=H):
    scale = max(1.0, float(scale))
    ih, iw = img_bgr.shape[:2]
    view_w = iw / scale
    view_h = ih / scale
    x0 = clamp(target_cx - view_w / 2.0, 0.0, max(0.0, iw - view_w))
    y0 = clamp(target_cy - view_h / 2.0, 0.0, max(0.0, ih - view_h))
    M = np.float32([
        [out_w / view_w, 0.0, -x0 * (out_w / view_w)],
        [0.0, out_h / view_h, -y0 * (out_h / view_h)],
    ])
    return cv2.warpAffine(
        img_bgr, M, (out_w, out_h),
        flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE
    )


def draw_horizontal_pan(wide_bgr, progress, scale=1.28, direction="left_to_right"):
    """Smooth tracking pan across a town, street, or hallway plate. V3.1 enforces scale >= 1.15 to guarantee zero left/right black edges."""
    scale = max(1.15, float(scale))
    p = ease_in_out_cubic(progress)
    ih, iw = wide_bgr.shape[:2]
    view_w = iw / scale
    x_min = view_w / 2.0
    x_max = iw - view_w / 2.0
    cx = lerp(x_min, x_max, p) if direction == "left_to_right" else lerp(x_max, x_min, p)
    return camera_crop(wide_bgr, cx, ih * 0.5, scale)


def optical_zoom_crossfade(wide_bgr, close_bgr, progress, wide_target_xy, max_wide_scale=3.0, close_start_scale=0.55):
    p = clamp(progress)
    s_wide = lerp(1.0, max_wide_scale, p)
    ih, iw = wide_bgr.shape[:2]
    cx = lerp(iw * 0.5, wide_target_xy[0], p)
    cy = lerp(ih * 0.5, wide_target_xy[1], p)
    f_wide = camera_crop(wide_bgr, cx, cy, s_wide)

    if p <= 0.45:
        return f_wide

    blend = ease_in_out_cubic((p - 0.45) / 0.40)
    ch, cw = close_bgr.shape[:2]
    s_close = lerp(close_start_scale, 1.0, (p - 0.45) / 0.55)
    f_close = camera_crop(close_bgr, cw * 0.5, ch * 0.5, max(1.0, s_close))
    return cv2.addWeighted(f_wide, 1.0 - blend, f_close, blend, 0.0)


def warp_door_swing(base_bgr, door_rect, door_patch, interior_bgr, angle_deg, hinge="left"):
    out = base_bgr.copy()
    if angle_deg <= 0.2:
        return out

    dx0, dy0, dx1, dy1 = door_rect
    dw, dh = dx1 - dx0, dy1 - dy0
    hall = cv2.resize(interior_bgr, (dw, dh), interpolation=cv2.INTER_AREA)
    shade_grad = np.linspace(0.84, 1.0, dh, dtype=np.float32)[:, None, None]
    out[dy0:dy1, dx0:dx1] = np.clip(hall.astype(np.float32) * shade_grad, 0, 255).astype(np.uint8)

    rad = math.radians(clamp(angle_deg, 0.0, 86.0))
    proj_w = max(4.0, dw * math.cos(rad))
    inset_y = dh * 0.085 * math.sin(rad)

    src_pts = np.float32([[0, 0], [dw, 0], [dw, dh], [0, dh]])
    if hinge == "left":
        dst_pts = np.float32([[0, 0], [proj_w, inset_y], [proj_w, dh - inset_y], [0, dh]])
    else:
        dst_pts = np.float32([[dw - proj_w, inset_y], [dw, 0], [dw, dh], [dw - proj_w, dh - inset_y]])

    M = cv2.getPerspectiveTransform(src_pts, dst_pts)
    warped = cv2.warpPerspective(door_patch, M, (dw, dh), flags=cv2.INTER_CUBIC)
    wmask = cv2.warpPerspective(np.full((dh, dw), 255, dtype=np.uint8), M, (dw, dh))
    warped = np.clip(warped.astype(np.float32) * (1.0 - 0.28 * math.sin(rad)), 0, 255).astype(np.uint8)

    roi = out[dy0:dy1, dx0:dx1]
    roi[:] = np.where((wmask > 128)[:, :, None], warped, roi)
    pts = dst_pts.astype(np.int32) + np.array([dx0, dy0])
    cv2.polylines(out, [pts], True, (22, 22, 28), 3, cv2.LINE_AA)
    return out


def draw_silhouette_impact_frame(char_bgra, t, palette="crimson", char_height=860, out_w=W, out_h=H):
    """High-contrast comic silhouette over spinning radial sunburst rays for twists, kills, or reveals."""
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, out_w, out_h)
    ctx = cairo.Context(surf)
    if palette == "amber":
        c1, c2 = (0.95, 0.56, 0.14), (0.76, 0.26, 0.08)
    else:
        c1, c2 = (0.82, 0.14, 0.14), (0.42, 0.05, 0.07)

    ctx.set_source_rgb(*c2)
    ctx.paint()
    cx, cy = out_w / 2.0, out_h * 0.52
    n_rays = 18
    rot = t * 0.45
    radius = math.hypot(out_w, out_h)
    ctx.set_source_rgb(*c1)
    for i in range(n_rays):
        a0 = rot + (2 * math.pi * i) / n_rays
        a1 = a0 + math.pi / n_rays
        ctx.move_to(cx, cy)
        ctx.line_to(cx + math.cos(a0) * radius, cy + math.sin(a0) * radius)
        ctx.line_to(cx + math.cos(a1) * radius, cy + math.sin(a1) * radius)
        ctx.close_path()
        ctx.fill()

    frame = cairo_surface_to_bgr(surf)
    # Turn character sprite into crisp pure-black silhouette with glowing rim
    sil = char_bgra.copy()
    sil[:, :, :3] = 14
    s = char_height / float(sil.shape[0]) * (1.0 + 0.06 * ease_out_cubic(min(1.0, t / 0.45)))
    alpha_blend(frame, sil, out_w / 2.0, out_h + 20, scale_x=s, scale_y=s, anchor="bottom_center", opacity=1.0)
    return apply_vignette(frame, 0.30)


def draw_dossier_counter(header, entries, crossed_count, counter_val, subtitle="CASE FILE", out_w=W, out_h=H):
    """Overhead vintage police/case dossier folder with animated red strikethroughs and corner counter."""
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, out_w, out_h)
    ctx = cairo.Context(surf)
    # Warm wooden desk background
    ctx.set_source_rgb(0.32, 0.21, 0.12)
    ctx.paint()

    # Cream manila folder sheet
    fx, fy, fw, fh = 290, 75, 1340, 930
    rounded_rect(ctx, fx + 12, fy + 14, fw, fh, 10)
    ctx.set_source_rgba(0, 0, 0, 0.35)
    ctx.fill()
    rounded_rect(ctx, fx, fy, fw, fh, 10)
    ctx.set_source_rgb(0.95, 0.91, 0.80)
    ctx.fill_preserve()
    ctx.set_source_rgb(*INK)
    ctx.set_line_width(5.0)
    ctx.stroke()

    # Header
    ctx.select_font_face("Nimbus Mono PS", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(52)
    ctx.set_source_rgb(*INK)
    ctx.move_to(fx + 70, fy + 95)
    ctx.show_text(header)
    ctx.set_font_size(26)
    ctx.set_source_rgb(0.38, 0.30, 0.24)
    ctx.move_to(fx + 70, fy + 135)
    ctx.show_text(subtitle)
    ctx.move_to(fx + 65, fy + 158)
    ctx.line_to(fx + fw - 65, fy + 158)
    ctx.set_source_rgb(*INK)
    ctx.set_line_width(3.5)
    ctx.stroke()

    # Entries + red strikethrough lines
    ctx.set_font_size(34)
    for i, item in enumerate(entries[:12]):
        y = fy + 225 + i * 62
        ctx.set_source_rgb(*INK)
        ctx.move_to(fx + 80, y)
        ctx.show_text(item)
        if i < crossed_count:
            ext = ctx.text_extents(item)
            ctx.set_source_rgb(*STAMP_RED)
            ctx.set_line_width(6.0)
            ctx.move_to(fx + 70, y - 10)
            ctx.line_to(fx + 95 + ext.width, y - 14)
            ctx.stroke()

    # Big red counter bottom-right
    c_str = str(counter_val)
    ctx.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(120)
    ext = ctx.text_extents(c_str)
    tx, ty = fx + fw - ext.width - 75, fy + fh - 65
    ctx.move_to(tx, ty)
    ctx.text_path(c_str)
    ctx.set_source_rgb(*INK)
    ctx.set_line_width(14.0)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.stroke_preserve()
    ctx.set_source_rgb(*STAMP_RED)
    ctx.fill()
    return apply_vignette(cairo_surface_to_bgr(surf), 0.18)


def apply_rack_focus(bgr, blur_progress, max_sigma=12.0):
    sigma = max_sigma * clamp(blur_progress)
    if sigma <= 0.3:
        return bgr
    return cv2.GaussianBlur(bgr, (0, 0), sigmaX=sigma, sigmaY=sigma)


def apply_vignette(bgr, strength=0.16):
    h, w = bgr.shape[:2]
    Y, X = np.ogrid[:h, :w]
    nx = (X - w / 2.0) / (w / 2.0)
    ny = (Y - h / 2.0) / (h / 2.0)
    r2 = nx * nx + ny * ny
    vig = 1.0 - strength * np.clip(r2 - 0.35, 0.0, 1.5) / 1.5
    return np.clip(bgr.astype(np.float32) * vig[:, :, None], 0, 255).astype(np.uint8)


# ===================== CAIRO SURFACE BRIDGE =====================
def bgr_to_cairo_surface(bgr):
    bgra = cv2.cvtColor(bgr, cv2.COLOR_BGR2BGRA)
    return cairo.ImageSurface.create_for_data(
        bytearray(bgra.tobytes()), cairo.FORMAT_ARGB32, bgr.shape[1], bgr.shape[0]
    )


def cairo_surface_to_bgr(surf):
    buf = np.frombuffer(surf.get_data(), dtype=np.uint8).reshape((surf.get_height(), surf.get_width(), 4))
    return buf[:, :, :3].copy()


# ===================== ANCHOR-LOCKED VINTAGE COMIC UI PACK =====================
def rounded_rect(ctx, x, y, w, h, r):
    r = min(r, w / 2.0, h / 2.0)
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    ctx.close_path()


def draw_top_pill(ctx, text, cx=W / 2, cy=68, scale=1.0, alpha=1.0):
    if scale <= 0.01 or alpha <= 0.01:
        return
    ctx.save()
    ctx.translate(cx, cy)
    ctx.scale(scale, scale)
    ctx.select_font_face("Nimbus Sans Narrow", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(38)
    ext = ctx.text_extents(text)
    pw, ph = ext.width + 60, 58
    rounded_rect(ctx, -pw / 2 + 4, -ph / 2 + 5, pw, ph, 10)
    ctx.set_source_rgba(0, 0, 0, 0.28 * alpha)
    ctx.fill()
    rounded_rect(ctx, -pw / 2, -ph / 2, pw, ph, 10)
    ctx.set_source_rgba(*CREAM, alpha)
    ctx.fill_preserve()
    ctx.set_source_rgba(*INK, alpha)
    ctx.set_line_width(4.2)
    ctx.stroke()
    ctx.set_source_rgba(*INK, alpha)
    ctx.move_to(-ext.width / 2 - ext.x_bearing, -ext.height / 2 - ext.y_bearing)
    ctx.show_text(text)
    ctx.restore()


def draw_bio_card(ctx, title, subtitle, cx, cy, angle_deg=-3.5, scale=1.0, alpha=1.0, arrow_to=None):
    if scale <= 0.01 or alpha <= 0.01:
        return
    ctx.save()
    if arrow_to is not None:
        tx, ty = arrow_to
        ctx.set_source_rgba(*INK, alpha)
        ctx.set_line_width(4.0)
        ctx.move_to(cx, cy)
        ctx.line_to(tx, ty)
        ctx.stroke()
        ctx.arc(tx, ty, 6.5, 0, 2 * math.pi)
        ctx.set_source_rgba(*CREAM, alpha)
        ctx.fill_preserve()
        ctx.set_source_rgba(*INK, alpha)
        ctx.set_line_width(3.0)
        ctx.stroke()

    ctx.translate(cx, cy)
    ctx.rotate(math.radians(angle_deg))
    ctx.scale(scale, scale)

    ctx.select_font_face("URW Bookman", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(34)
    t_ext = ctx.text_extents(title)

    sub_w = 0
    if subtitle:
        ctx.select_font_face("Z003", cairo.FONT_SLANT_ITALIC, cairo.FONT_WEIGHT_NORMAL)
        ctx.set_font_size(28)
        s_ext = ctx.text_extents(subtitle)
        sub_w = s_ext.width

    pw = max(t_ext.width, sub_w) + 54
    ph = 88 if subtitle else 58

    rounded_rect(ctx, -pw / 2 + 5, -ph / 2 + 6, pw, ph, 11)
    ctx.set_source_rgba(0, 0, 0, 0.28 * alpha)
    ctx.fill()
    rounded_rect(ctx, -pw / 2, -ph / 2, pw, ph, 11)
    ctx.set_source_rgba(*CREAM, alpha)
    ctx.fill_preserve()
    ctx.set_source_rgba(*INK, alpha)
    ctx.set_line_width(4.0)
    ctx.stroke()

    ctx.select_font_face("URW Bookman", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(34)
    ctx.set_source_rgba(*INK, alpha)
    if subtitle:
        ctx.move_to(-t_ext.width / 2 - t_ext.x_bearing, -6)
        ctx.show_text(title)
        ctx.select_font_face("Z003", cairo.FONT_SLANT_ITALIC, cairo.FONT_WEIGHT_NORMAL)
        ctx.set_font_size(28)
        ctx.set_source_rgba(0.26, 0.22, 0.20, alpha)
        ctx.move_to(-s_ext.width / 2 - s_ext.x_bearing, 26)
        ctx.show_text(subtitle)
    else:
        ctx.move_to(-t_ext.width / 2 - t_ext.x_bearing, -t_ext.height / 2 - t_ext.y_bearing)
        ctx.show_text(title)
    ctx.restore()


def attach_bio_card(ctx, anchor: CharacterAnchor, title, subtitle=None, side="auto",
                    scale=1.0, alpha=1.0, dx=270.0, dy=-55.0, lock_side=None, ref_cx=None,
                    avoid_anchors=None):
    """Anchor-locked bio card: never points at empty walls, auto-avoids screen edges, and avoids overlapping secondary characters.
    V3.1: In moving shots, pass side='left'/'right', lock_side='left'/'right', or ref_cx=start_cx so the card stays locked to one side and never jumps across screen center.
    Pass avoid_anchors=[other_anchor, ...] in two-person scenes to automatically lift the card above colliding faces/heads."""
    if anchor.opacity < 0.20 or scale <= 0.01 or alpha <= 0.01:
        return
    if lock_side in ("left", "right"):
        resolved_side = lock_side
    elif side in ("left", "right"):
        resolved_side = side
    else:
        x_ref = float(ref_cx) if ref_cx is not None else anchor.cx
        resolved_side = "right" if x_ref < W * 0.50 else "left"
    dir_sign = 1.0 if resolved_side == "right" else -1.0
    cx = clamp(anchor.head_x + dir_sign * max(dx, anchor.width * 0.55 + 115), 240.0, W - 240.0)
    cy = clamp(anchor.head_y + dy, 130.0, H - 140.0)

    # Multi-character collision avoidance: lift card above any colliding secondary character's head
    if avoid_anchors:
        card_hw, card_hh = 215.0 * scale, 54.0 * scale
        for other in avoid_anchors:
            if other is None or other.opacity < 0.20:
                continue
            o_x0, o_x1 = other.cx - other.width * 0.48, other.cx + other.width * 0.48
            o_y0, o_y1 = other.top_y - 12.0, other.top_y + other.height * 0.45
            if (cx + card_hw > o_x0 and cx - card_hw < o_x1 and
                cy + card_hh > o_y0 and cy - card_hh < o_y1):
                cy = clamp(min(anchor.top_y, other.top_y) - card_hh - 28.0, 125.0, H - 140.0)

    target_x = anchor.head_x + dir_sign * (anchor.width * 0.22)
    target_y = anchor.head_y + 18.0
    ang = -3.2 if resolved_side == "left" else 3.0
    draw_bio_card(ctx, title, subtitle, cx, cy, angle_deg=ang, scale=scale, alpha=alpha * anchor.opacity,
                  arrow_to=(target_x, target_y))


def draw_comic_bubble(ctx, text, cx, cy, tail_xy, scale=1.0, alpha=1.0):
    if scale <= 0.01 or alpha <= 0.01:
        return
    ctx.save()
    ctx.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(30)
    lines = text.split("\n")
    max_w = max(ctx.text_extents(ln).width for ln in lines)
    pw = max_w + 62
    ph = len(lines) * 40 + 42

    tx, ty = tail_xy
    # Aim tail cleanly from bubble center toward speaker mouth
    ctx.move_to(cx - 18, cy + 8)
    ctx.line_to(tx, ty)
    ctx.line_to(cx + 18, cy + 8)
    ctx.close_path()
    ctx.set_source_rgba(*WHITE, alpha)
    ctx.fill_preserve()
    ctx.set_source_rgba(*INK, alpha)
    ctx.set_line_width(4.0)
    ctx.stroke()

    rounded_rect(ctx, cx - pw / 2, cy - ph / 2, pw, ph, 26)
    ctx.set_source_rgba(*WHITE, alpha)
    ctx.fill_preserve()
    ctx.set_source_rgba(*INK, alpha)
    ctx.set_line_width(4.2)
    ctx.stroke()

    ctx.set_source_rgba(*INK, alpha)
    start_y = cy - (len(lines) - 1) * 20
    for i, ln in enumerate(lines):
        ext = ctx.text_extents(ln)
        ctx.move_to(cx - ext.width / 2 - ext.x_bearing, start_y + i * 40 - ext.height / 2 - ext.y_bearing)
        ctx.show_text(ln)
    ctx.restore()


def attach_speech_bubble(ctx, anchor: CharacterAnchor, text, side="auto", scale=1.0, alpha=1.0):
    """Anchor-locked speech bubble: tail always hits speaker mouth and auto-hides when speaker exits."""
    if anchor.opacity < 0.25 or scale <= 0.01 or alpha <= 0.01:
        return
    if side == "auto":
        side = "right" if anchor.cx < W * 0.55 else "left"
    dir_sign = 1.0 if side == "right" else -1.0
    cx = clamp(anchor.mouth_x + dir_sign * 270.0, 260.0, W - 260.0)
    cy = clamp(anchor.top_y - 55.0, 115.0, H - 220.0)
    draw_comic_bubble(ctx, text, cx, cy, tail_xy=(anchor.mouth_x, anchor.mouth_y),
                      scale=scale, alpha=alpha * anchor.opacity)


def draw_dark_badge(ctx, text, cx, cy, angle_deg=-3.5, scale=1.0, alpha=1.0):
    if scale <= 0.01 or alpha <= 0.01:
        return
    ctx.save()
    ctx.translate(cx, cy)
    ctx.rotate(math.radians(angle_deg))
    ctx.scale(scale, scale)
    ctx.select_font_face("Nimbus Sans Narrow", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(50)
    ext = ctx.text_extents(text)
    pw, ph = ext.width + 54, 76
    rounded_rect(ctx, -pw / 2 + 6, -ph / 2 + 7, pw, ph, 6)
    ctx.set_source_rgba(0, 0, 0, 0.35 * alpha)
    ctx.fill()
    rounded_rect(ctx, -pw / 2, -ph / 2, pw, ph, 6)
    ctx.set_source_rgba(0.08, 0.08, 0.09, 0.96 * alpha)
    ctx.fill_preserve()
    ctx.set_source_rgba(0.95, 0.92, 0.86, alpha)
    ctx.set_line_width(4.0)
    ctx.stroke()
    ctx.set_source_rgba(0.98, 0.96, 0.92, alpha)
    ctx.move_to(-ext.width / 2 - ext.x_bearing, -ext.height / 2 - ext.y_bearing)
    ctx.show_text(text)
    ctx.restore()


def draw_grunge_stamp(dst_bgr, text, cx, cy, angle_deg=-7.5, scale=1.0, alpha=1.0,
                      color_rgb=STAMP_RED, backing_alpha=0.72, seed=42):
    if scale <= 0.01 or alpha <= 0.01:
        return
    bw, bh = 860, 260
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, bw, bh)
    ctx = cairo.Context(surf)
    ctx.translate(bw / 2.0, bh / 2.0)
    ctx.rotate(math.radians(angle_deg))

    ctx.select_font_face("Nimbus Mono PS", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(58)
    ext = ctx.text_extents(text)
    pw, ph = ext.width + 64, 96

    if backing_alpha > 0.01:
        rounded_rect(ctx, -pw / 2, -ph / 2, pw, ph, 8)
        ctx.set_source_rgba(0.99, 0.96, 0.92, backing_alpha)
        ctx.fill()

    rounded_rect(ctx, -pw / 2, -ph / 2, pw, ph, 8)
    ctx.set_source_rgba(*color_rgb, 0.95)
    ctx.set_line_width(8.0)
    ctx.stroke()
    rounded_rect(ctx, -pw / 2 + 10, -ph / 2 + 10, pw - 20, ph - 20, 4)
    ctx.set_source_rgba(*color_rgb, 0.88)
    ctx.set_line_width(3.0)
    ctx.stroke()
    ctx.set_source_rgba(*color_rgb, 0.96)
    ctx.move_to(-ext.width / 2 - ext.x_bearing, -ext.height / 2 - ext.y_bearing)
    ctx.show_text(text)

    rgba = np.frombuffer(surf.get_data(), dtype=np.uint8).reshape((bh, bw, 4)).copy()
    rng = np.random.default_rng(seed)
    noise = rng.random((bh // 2, bw // 2), dtype=np.float32)
    noise = cv2.resize(noise, (bw, bh), interpolation=cv2.INTER_NEAREST)
    wear = np.where(noise > 0.84, 0.35, 1.0).astype(np.float32)
    rgba[:, :, 3] = np.clip(rgba[:, :, 3].astype(np.float32) * wear, 0, 255).astype(np.uint8)
    alpha_blend(dst_bgr, rgba, cx, cy, scale_x=scale, scale_y=scale, anchor="center", opacity=alpha)


def draw_gold_frame_and_plaque(ctx, fx, fy, fw, fh, plaque_text="1957"):
    ctx.save()
    ctx.rectangle(fx + 10, fy + 14, fw, fh)
    ctx.set_source_rgba(0, 0, 0, 0.34)
    ctx.fill()
    bw = 26
    grad = cairo.LinearGradient(fx, fy, fx + fw, fy + fh)
    grad.add_color_stop_rgb(0.0, *GOLD_HI)
    grad.add_color_stop_rgb(0.45, *GOLD_1)
    grad.add_color_stop_rgb(1.0, *GOLD_2)
    ctx.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
    ctx.rectangle(fx - bw, fy - bw, fw + 2 * bw, fh + 2 * bw)
    ctx.rectangle(fx, fy, fw, fh)
    ctx.set_source(grad)
    ctx.fill()
    ctx.rectangle(fx - bw, fy - bw, fw + 2 * bw, fh + 2 * bw)
    ctx.set_source_rgb(*INK)
    ctx.set_line_width(4.0)
    ctx.stroke()
    ctx.rectangle(fx, fy, fw, fh)
    ctx.set_line_width(3.5)
    ctx.stroke()

    pw, ph = 210, 42
    px, py = fx + fw / 2 - pw / 2, fy + fh + bw + 22
    rounded_rect(ctx, px, py, pw, ph, 4)
    ctx.set_source_rgb(*GOLD_1)
    ctx.fill_preserve()
    ctx.set_source_rgb(*INK)
    ctx.set_line_width(3.0)
    ctx.stroke()
    ctx.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(20)
    ext = ctx.text_extents(plaque_text)
    ctx.move_to(px + pw / 2 - ext.width / 2 - ext.x_bearing, py + ph / 2 - ext.height / 2 - ext.y_bearing)
    ctx.show_text(plaque_text)
    ctx.restore()


def draw_autumn_leaves(ctx, t, count=14):
    colors = [(0.84, 0.36, 0.12), (0.90, 0.54, 0.14), (0.72, 0.24, 0.10), (0.88, 0.45, 0.16)]
    for i in range(count):
        seed = i * 37.3 + 11.7
        x = ((seed * 193.0 + t * (45.0 + (i % 5) * 18.0) + math.sin(t * 2.1 + seed) * 45.0) % (W + 120)) - 60
        y = ((seed * 97.0 + t * (65.0 + (i % 4) * 22.0)) % (H + 120)) - 60
        ang = t * (1.8 + (i % 3) * 0.6) + seed
        sz = 11.0 + (i % 4) * 3.0
        ctx.save()
        ctx.translate(x, y)
        ctx.rotate(ang)
        ctx.move_to(-sz, 0)
        ctx.curve_to(-sz * 0.4, -sz * 0.65, sz * 0.4, -sz * 0.65, sz, 0)
        ctx.curve_to(sz * 0.4, sz * 0.65, -sz * 0.4, sz * 0.65, -sz, 0)
        ctx.close_path()
        ctx.set_source_rgba(*colors[i % len(colors)], 0.92)
        ctx.fill_preserve()
        ctx.set_source_rgba(*INK, 0.85)
        ctx.set_line_width(2.0)
        ctx.stroke()
        ctx.restore()


def draw_question_mark(ctx, cx, cy, scale=1.0, rot_deg=0.0):
    if scale <= 0.01:
        return
    ctx.save()
    ctx.translate(cx, cy)
    ctx.rotate(math.radians(rot_deg))
    ctx.scale(scale, scale)
    ctx.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(106)
    ext = ctx.text_extents("?")
    tx, ty = -ext.width / 2 - ext.x_bearing, -ext.height / 2 - ext.y_bearing
    ctx.move_to(tx + 5, ty + 6)
    ctx.text_path("?")
    ctx.set_source_rgba(0, 0, 0, 0.35)
    ctx.fill()
    ctx.move_to(tx, ty)
    ctx.text_path("?")
    ctx.set_source_rgb(*INK)
    ctx.set_line_width(14.0)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.stroke_preserve()
    ctx.set_source_rgb(1.0, 1.0, 1.0)
    ctx.fill()
    ctx.restore()
# ===================== V3.1 WATER SPLASH PARTICLES =====================
def draw_water_splash(dst_bgr, cx, water_y, t_since_hit, duration=0.85, scale=1.0,
                      count=28, color_rgb=(0.86, 0.95, 1.0), seed=19):
    """V3.1 comic-inked water splash crown + ballistic spray droplets for falling-into-water actions."""
    if t_since_hit < 0.0 or t_since_hit > duration:
        return dst_bgr
    p = clamp(t_since_hit / max(0.05, duration), 0.0, 1.0)
    fade = 1.0 - ease_in_out_cubic(clamp((p - 0.55) / 0.45, 0.0, 1.0))
    if fade <= 0.01:
        return dst_bgr

    h_img, w_img = dst_bgr.shape[:2]
    surf = bgr_to_cairo_surface(dst_bgr)
    ctx = cairo.Context(surf)
    r_c, g_c, b_c = color_rgb

    # 1. Expanding elliptical surface ripple + splash crown
    rip_rx = (65.0 + 210.0 * ease_out_cubic(p)) * scale
    rip_ry = rip_rx * 0.22
    ctx.save()
    ctx.translate(cx, water_y)
    ctx.scale(1.0, rip_ry / max(1.0, rip_rx))
    ctx.arc(0, 0, rip_rx, 0, 2 * math.pi)
    ctx.set_source_rgba(r_c, g_c, b_c, 0.72 * fade)
    ctx.set_line_width(7.0 * scale)
    ctx.stroke()
    ctx.restore()

    # Rising foam crown spikes in first 60% of splash
    if p < 0.65:
        crown_p = math.sin((p / 0.65) * math.pi)
        crown_h = 135.0 * scale * crown_p
        crown_w = (95.0 + 75.0 * p) * scale
        ctx.save()
        ctx.move_to(cx - crown_w, water_y)
        n_peaks = 7
        for i in range(n_peaks):
            u0 = -1.0 + (2.0 * i) / n_peaks
            u_mid = -1.0 + (2.0 * (i + 0.5)) / n_peaks
            u1 = -1.0 + (2.0 * (i + 1)) / n_peaks
            peak_mul = 0.72 + 0.38 * math.sin(i * 1.9 + seed)
            ctx.line_to(cx + u_mid * crown_w * 1.08, water_y - crown_h * peak_mul)
            ctx.line_to(cx + u1 * crown_w, water_y - crown_h * 0.28)
        ctx.close_path()
        ctx.set_source_rgba(r_c, g_c, b_c, 0.88 * fade)
        ctx.fill_preserve()
        ctx.set_source_rgba(*INK, 0.78 * fade)
        ctx.set_line_width(3.5 * scale)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.stroke()
        ctx.restore()

    # 2. Ballistic water droplets under gravity
    gravity = 1480.0 * scale
    for i in range(max(8, count)):
        ang_norm = ((i / float(max(1, count - 1))) - 0.5) * 2.0
        jitter = math.sin(i * 17.3 + seed * 3.1)
        vx = (ang_norm * 360.0 + jitter * 85.0) * scale
        vy = (430.0 + abs(math.cos(i * 9.7 + seed)) * 340.0) * scale
        px = cx + vx * t_since_hit
        py = water_y - vy * t_since_hit + 0.5 * gravity * (t_since_hit ** 2)
        if py > water_y + 35.0 * scale or px < -40 or px > w_img + 40 or py < -40 or py > h_img + 40:
            continue
        rad = (5.0 + (i % 5) * 2.8) * scale * (0.7 + 0.3 * fade)
        ctx.save()
        ctx.arc(px, py, rad, 0, 2 * math.pi)
        ctx.set_source_rgba(r_c, g_c, b_c, 0.92 * fade)
        ctx.fill_preserve()
        ctx.set_source_rgba(*INK, 0.75 * fade)
        ctx.set_line_width(max(1.5, 2.4 * scale))
        ctx.stroke()
        ctx.restore()

    dst_bgr[:] = cairo_surface_to_bgr(surf)
    return dst_bgr


# ===================== V3.1 6-FRAME MOTION-BLUR WHIP-PAN TRANSITION =====================
def whip_pan_progress(fi, cut_fi, total_frames=6):
    """Helper for 6-frame (0.20s at 30fps) whip-pan transitions centered on cut_fi.
    Returns (in_transition: bool, progress: float in [0.0, 1.0])."""
    half = total_frames // 2
    start_fi = cut_fi - half
    end_fi = start_fi + total_frames
    if start_fi <= fi < end_fi:
        prog = (fi - start_fi + 0.5) / float(max(1, total_frames))
        return True, clamp(prog, 0.0, 1.0)
    return False, 0.0


def whip_pan_transition(frame_a_bgr, frame_b_bgr, progress, direction="left", max_blur_px=96):
    """V3.1 6-frame high-velocity directional motion-blur Whip-Pan transition between two BGR frames."""
    p = clamp(progress, 0.0, 1.0)
    h, w = frame_a_bgr.shape[:2]
    if frame_b_bgr.shape[:2] != (h, w):
        frame_b_bgr = cv2.resize(frame_b_bgr, (w, h), interpolation=cv2.INTER_CUBIC)

    e = ease_in_out_cubic(p)
    if direction == "left":
        strip = np.hstack([frame_a_bgr, frame_b_bgr])
        x0 = int(round(e * w))
        out = strip[:, x0:x0 + w].copy()
        horizontal = True
    elif direction == "right":
        strip = np.hstack([frame_b_bgr, frame_a_bgr])
        x0 = int(round((1.0 - e) * w))
        out = strip[:, x0:x0 + w].copy()
        horizontal = True
    elif direction == "up":
        strip = np.vstack([frame_a_bgr, frame_b_bgr])
        y0 = int(round(e * h))
        out = strip[y0:y0 + h, :].copy()
        horizontal = False
    else:  # "down"
        strip = np.vstack([frame_b_bgr, frame_a_bgr])
        y0 = int(round((1.0 - e) * h))
        out = strip[y0:y0 + h, :].copy()
        horizontal = False

    # Directional 1D motion blur peaking sharply at midpoint
    blur_strength = math.sin(p * math.pi)
    k = int(round(blur_strength * max(3, int(max_blur_px))))
    if k >= 3:
        if k % 2 == 0:
            k += 1
        kernel = np.zeros((1, k), dtype=np.float32) if horizontal else np.zeros((k, 1), dtype=np.float32)
        kernel[:] = 1.0 / float(k)
        out = cv2.filter2D(out, -1, kernel, borderType=cv2.BORDER_REPLICATE)
    return out


# ===================== V3.1 STAGE 6: VIRAL SPLIT-SCREEN THUMBNAIL GENERATOR =====================
def draw_split_thumbnail(left_bg_bgr, right_bg_bgr,
                         left_char_bgra=None, right_char_bgra=None,
                         left_label="AGE 0", right_label="AGE 30",
                         vs_text="VS", title_text=None,
                         out_path=None, out_w=1280, out_h=720,
                         left_char_height=None, right_char_height=None):
    """V3.1 Stage 6 viral YouTube split-screen thumbnail ('AGE 0 vs Adult Villain').
    Combines warm innocent left panel + crimson/dark villain right panel, jagged comic divider, and bold mobile-legible badges."""
    # Resize and color-grade left (warm bright) and right (high-contrast dark crimson) plates
    left_panel = cv2.resize(left_bg_bgr, (out_w, out_h), interpolation=cv2.INTER_CUBIC).astype(np.float32)
    right_panel = cv2.resize(right_bg_bgr, (out_w, out_h), interpolation=cv2.INTER_CUBIC).astype(np.float32)

    # Subtle warm daylight lift on left, dramatic moody crimson contrast on right
    left_panel[:, :, 2] = np.clip(left_panel[:, :, 2] * 1.08 + 8.0, 0, 255)
    left_panel[:, :, 1] = np.clip(left_panel[:, :, 1] * 1.04 + 4.0, 0, 255)
    left_panel = left_panel.astype(np.uint8)

    right_panel[:, :, 2] = np.clip(right_panel[:, :, 2] * 1.12 + 10.0, 0, 255)
    right_panel[:, :, 1] = np.clip(right_panel[:, :, 1] * 0.86, 0, 255)
    right_panel[:, :, 0] = np.clip(right_panel[:, :, 0] * 0.84, 0, 255)
    right_panel = right_panel.astype(np.uint8)

    # Composite locked sprites onto their respective halves if supplied
    if left_char_bgra is not None:
        lh = float(left_char_height) if left_char_height else out_h * 0.86
        crop_l = left_char_bgra[:max(32, int(round(left_char_bgra.shape[0] * 0.78))), :, :]
        sl = lh / float(crop_l.shape[0])
        alpha_blend(left_panel, crop_l, out_w * 0.25, out_h + 18, scale_x=sl, scale_y=sl,
                    anchor="bottom_center", opacity=1.0)

    if right_char_bgra is not None:
        rh = float(right_char_height) if right_char_height else out_h * 0.94
        crop_r = right_char_bgra[:max(32, int(round(right_char_bgra.shape[0] * 0.65))), :, :]
        sr = rh / float(crop_r.shape[0])
        alpha_blend(right_panel, crop_r, out_w * 0.76, out_h + 24, scale_x=sr, scale_y=sr,
                    anchor="bottom_center", opacity=1.0)

    # Jagged comic lightning split mask down center
    cx = out_w * 0.50
    split_pts = [
        (cx + 26, 0),
        (cx - 18, out_h * 0.28),
        (cx + 24, out_h * 0.46),
        (cx - 26, out_h * 0.72),
        (cx + 14, out_h),
    ]
    left_poly = np.array([(0, 0)] + split_pts + [(0, out_h)], dtype=np.int32)
    mask_left = np.zeros((out_h, out_w), dtype=np.uint8)
    cv2.fillPoly(mask_left, [left_poly], 255)

    frame = np.where(mask_left[:, :, None] > 128, left_panel, right_panel)
    frame = apply_vignette(frame, 0.22)

    # Cairo vector finish: jagged comic divider, AGE badges, VS medallion, optional title
    surf = bgr_to_cairo_surface(frame)
    ctx = cairo.Context(surf)

    # Jagged divider (outer dark ink + inner bright gold-white bolt)
    ctx.save()
    ctx.move_to(split_pts[0][0], split_pts[0][1])
    for px, py in split_pts[1:]:
        ctx.line_to(px, py)
    ctx.set_source_rgb(*INK)
    ctx.set_line_width(24.0)
    ctx.set_line_join(cairo.LINE_JOIN_MITER)
    ctx.stroke_preserve()
    ctx.set_source_rgb(1.0, 0.95, 0.72)
    ctx.set_line_width(10.0)
    ctx.stroke()
    ctx.restore()

    def _draw_age_pill(text, bx, by, fill_rgb, text_rgb=WHITE):
        ctx.save()
        ctx.select_font_face("Nimbus Sans Narrow", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(64)
        ext = ctx.text_extents(text)
        pw, ph = ext.width + 58, 92
        rounded_rect(ctx, bx - pw / 2 + 6, by - ph / 2 + 7, pw, ph, 12)
        ctx.set_source_rgba(0, 0, 0, 0.48)
        ctx.fill()
        rounded_rect(ctx, bx - pw / 2, by - ph / 2, pw, ph, 12)
        ctx.set_source_rgb(*fill_rgb)
        ctx.fill_preserve()
        ctx.set_source_rgb(*INK)
        ctx.set_line_width(6.5)
        ctx.stroke()
        ctx.set_source_rgb(*text_rgb)
        ctx.move_to(bx - ext.width / 2 - ext.x_bearing, by - ext.height / 2 - ext.y_bearing)
        ctx.show_text(text)
        ctx.restore()

    if left_label:
        _draw_age_pill(left_label, out_w * 0.23, out_h - 76, fill_rgb=(0.98, 0.82, 0.22), text_rgb=INK)
    if right_label:
        _draw_age_pill(right_label, out_w * 0.77, out_h - 76, fill_rgb=STAMP_RED, text_rgb=CREAM)

    if vs_text:
        vx, vy = cx, out_h * 0.50
        ctx.save()
        ctx.arc(vx + 4, vy + 6, 56, 0, 2 * math.pi)
        ctx.set_source_rgba(0, 0, 0, 0.45)
        ctx.fill()
        ctx.arc(vx, vy, 56, 0, 2 * math.pi)
        ctx.set_source_rgb(0.09, 0.08, 0.09)
        ctx.fill_preserve()
        ctx.set_source_rgb(*GOLD_HI)
        ctx.set_line_width(7.0)
        ctx.stroke()
        ctx.select_font_face("Nimbus Sans Narrow", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(54)
        ext = ctx.text_extents(vs_text)
        ctx.set_source_rgb(*CREAM)
        ctx.move_to(vx - ext.width / 2 - ext.x_bearing, vy - ext.height / 2 - ext.y_bearing)
        ctx.show_text(vs_text)
        ctx.restore()

    if title_text:
        ctx.save()
        ctx.select_font_face("Nimbus Sans Narrow", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(78)
        ext = ctx.text_extents(title_text)
        tx = out_w * 0.50 - ext.width / 2 - ext.x_bearing
        ty = 86
        ctx.move_to(tx + 5, ty + 6)
        ctx.text_path(title_text)
        ctx.set_source_rgba(0, 0, 0, 0.55)
        ctx.fill()
        ctx.move_to(tx, ty)
        ctx.text_path(title_text)
        ctx.set_source_rgb(*INK)
        ctx.set_line_width(15.0)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.stroke_preserve()
        ctx.set_source_rgb(*CREAM)
        ctx.fill()
        ctx.restore()

    out_bgr = cairo_surface_to_bgr(surf)
    if out_path:
        os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
        cv2.imwrite(out_path, out_bgr)
    return out_bgr
