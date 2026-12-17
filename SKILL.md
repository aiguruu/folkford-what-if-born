---
name: folkford-what-if-born
description: 'Folkford What If You Were Born — by Folkford. V3.1 end-to-end 16:9 1080p 30fps "What If You Were Born as ___?" animated life-story video engine combining a Folkford 10-chapter viral script engine (Prologue + Chapter I-IX, 0-15s 4-step cold open, 1:00-1:30 time-skip, 3-4 "Remember that ___" callbacks, 35-40% 8s mid-roll CTA, 2nd-person present tense deadpan lines + canon easter eggs, 3-part "Not bad for a..." outro) with AI 2D comic art and a 2.5D compositor: 3s hook title cards, natural auto-blink & micro-bounce (zero procedural oval mouths), waist-up walking, voyeuristic-only window_frame, single-side locked bio cards, scale>=1.15 pans, infant birth scenes, water splash, 6-frame Whip-Pan transitions, Stage 6 "AGE 0 vs Adult Villain" split thumbnails, mirror/mist/candlelight FX, and ffmpeg sidechain ducking. Use for "What If You Were Born as" videos or folkford-what-if-born.'
---
# folkford-what-if-born (V3.1)

**LANGUAGE RULE (Folkford = English):** This is the Folkford version. Narration, on-screen text, title, description, and thumbnail text are ALWAYS in English unless the user explicitly asks for another language in that request. Never switch to Bosnian or any other language on your own, even if the user writes to you in Bosnian. Reply to the user in the language he used, but the video itself stays English.


**ASK THE USER FIRST — ONE SHORT SET OF CHOICES:** When the user gives a topic, before making anything, ask him ONE short message with these choices and wait for his answer: (1) Colors/look — e.g. warm sunset, cold blue, dark moody, bright colorful, or your choice? (2) Pacing — fast cuts, medium, or slow and calm? (3) Camera/editing style — lots of zoom and movement, or calmer? He answers in his own words (for example "this color, that pacing") and the skill follows exactly what he picked for this video. If he says "you choose" or gives no preference, the skill picks a fresh combination itself under the AUTOMATIC VARIATION rule. Ask this only once at the start; after he answers, never ask "continue" or stage questions again — run everything to completion. Every video, ask again, so each video gets his fresh choices and never repeats the last one.

**AUTOMATIC VARIATION — EDITED INTO THIS SKILL (the user never edits this by hand):** Every video this skill makes MUST look and move differently from the previous one, automatically, without the user asking or editing anything manually. Before rendering, the skill itself chooses a fresh combination for THIS video and applies it: (1) camera movement — vary push-ins, pull-outs, pans left/right, tilts, static locked shots, and their speeds; never the same camera pattern video to video; (2) zoom — vary zoom direction, zoom amount, and which beats get close-ups vs wide shots; (3) pacing — vary shot lengths, cut rhythm, chapter lengths, where the time-skip and callbacks land, and hook structure; (4) editing — vary transition types and placement, title-card style, overlay/UI placement, and outro wording; (5) look — vary backgrounds/settings, character poses and sprites, scene layouts, color palette and grading mood, lighting, thumbnail composition, and title phrasing. No background, pose, layout, camera move, zoom pattern, pacing pattern, color scheme, or editing pattern may repeat unchanged from a previous video; if any element would repeat, change at least two of them before rendering. The channel stays recognizable, but no two videos may look, sound, or move like copies of each other — this is how the videos stay original and avoid YouTube's repetitive/templated-content flag. The user only gives the topic; all variation decisions are the skill's job.

Build broadcast-grade 16:9 1080p 30fps "What If You Were Born as ___?" animated life-story videos using a hybrid pipeline: a **Folkford 10-chapter viral script engine** paired with style-locked AI layered 2D comic art driven by a deterministic Python 2.5D camera, anchor-locked UI, spatial-physics, atmospheric FX, 6-frame Whip-Pan transitions, real sidechain audio compositing, and Stage 6 viral split-screen thumbnail generation (`scripts/`).

## When to Use

- Creating "What If You Were Born as [Icon / Horror Villain / Historical Figure]?" YouTube long-form (8-12 min) or short-form videos.
- Replicating modern illustrated 2D biography channels (Folkford 10-chapter storytelling structure, clean `#1C1616` dark ink outlines, soft airbrush cel-shading, 3-second high-retention hook title cards, 6-frame Whip-Pan transitions, nested frame zooms, 3D door reveals, rack-focus close-ups, dossier counters, silhouette impact bursts, atmospheric mist/candlelight/mirror/water-splash shots, deadpan second-person narration, and "AGE 0 vs Adult Villain" split-screen thumbnails).
- Planning, scripting, generating layered art sheets, rendering chapter-by-chapter 1080p MP4 episodes, and generating viral YouTube thumbnails in Gemini Neon.

## V3.1 Iron Laws (Zero-Artifact Benchmark Fidelity)

Follow all thirteen architectural rules on every chapter so output never degrades into a static slideshow, floating-cutout animation, ugly procedural mouth-oval smear, foot-sliding pan, black-bordered pan, age-mismatched birth shot, or flat audio mix:

1. **Opening 3-Second Strong Hook Title Card (Frame-1 Motion)**: Every episode or standalone chapter MUST open with a 3.0-second high-retention hook title card rendered via `draw_hook_title_card()` combining: (a) bold stacked comic title typography, (b) dramatic hero close-up, (c) layered `embers`, `fire`, `sparks`, or `rain` night particles, and (d) active camera push-in starting on **Frame 1 (`t=0.0`)** with background-to-hero 2.5D parallax (zero static opening frames).
2. **Natural Auto-Blink & Speaking Micro-Bounce ONLY (Zero Procedural Oval Mouths)**: NEVER draw procedural black oval mouth patches on character faces (`lip_sync` oval drawing is permanently removed in V3.1). Extract per-frame vocal energy via `extract_rms_envelope(vo_path, fps=30)` and pass `rms=get_frame_rms(rms_env, fi)` into `place_character(..., auto_blink=True)` or `place_walking_character(..., auto_blink=True)` for natural pause-timed blinking (`is_auto_blink`) and subtle speaking torso micro-bounce.
   - **Narration Default**: During voiceover narration, characters keep their mouths closed on the base sprite.
   - **Close-Up Dialogue Mouth Cuts**: Only when a close-up character directly speaks on-camera, generate a face-locked open-mouth variant via `image_references` and pass `sprite_open_bgra=...` into `place_character()` / `place_walking_character()` to cleanly cut between closed and open art frames on vocal peaks.
3. **Waist-Up Medium Close-Up Walking Default (Zero Foot-Sliding)**: All walking or moving character shots MUST default to waist-up medium close-ups via `place_walking_character()` (cropping at `waist_crop_ratio=0.56` flush to the bottom frame edge or behind a foreground occluder, with natural stride bob and torso sway). NEVER horizontally slide a full-body static sprite across a floor (foot-sliding), unless using dedicated multi-frame walk-cycle sprites.
4. **Atmospheric Depth, Strict Occluder Discipline, Mirror Reflections, Mist, Candlelight & Water Splash**:
   - `draw_foreground_occluder()` (`"railing"`, `"window_frame"`, `"door_jamb"`, `"bars"`): **STRICTLY FORBIDDEN** to overlay `"window_frame"` cross-mullions onto standard interior two-person dialogue shots. Reserve `style="window_frame"` ONLY for true exterior-to-interior voyeuristic compositions peeking through a window from outside.
   - `draw_mirror_reflection()` for vanity/bathroom mirrors (real-time clipped reflection with glass tint and specular sheen; supports `flip_x=False` for uncanny horror twists).
   - `draw_mist_layer()` for drifting multi-layer low-lying fog/mist across streets, porches, or hallways.
   - `draw_candlelight_fx()` for warm flickering radial candlelight glow and optional comic flame in dark interiors.
   - `draw_water_splash()` (+ `sfx_water_splash()` from `audio_pipeline.py`) for ANY falling-into-water or splash action (pool, tub, lake, river, ocean) so water impact always emits a comic-inked foam crown and ballistic spray droplets.
5. **Single-Side Locked, Collision-Free Bio Cards & Borderless Background Pans (`scale >= 1.15`)**:
   - In ANY moving or walking shot, ALWAYS lock `attach_bio_card()` to a single side via `side="left"` / `side="right"` (or `lock_side="left"/"right"` or `ref_cx=start_cx`) so the card NEVER flips across the screen midline when the character walks past `x = W * 0.5`.
   - In two-person scenes, ALWAYS pass `avoid_anchors=[other_anchor]` into `attach_bio_card()` so the card automatically lifts clear of secondary characters' faces/chins.
   - Every horizontal background pan (`draw_horizontal_pan()`) MUST enforce `scale >= 1.15` (auto-clamped in V3.1 with `BORDER_REPLICATE`) to guarantee zero left/right black borders on every frame.
6. **Action-Accurate & Age-Accurate Dedicated Plates (Visual-Script Consistency)**:
   - Every birth, hospital nursery, or "AGE 0" beat MUST depict an actual newborn/infant inside a hospital bassinet or crib (NEVER an 8-year-old child sprite).
   - For key scripted poses or interactions (e.g., sitting in a chair staring at a wall, climbing a staircase, grabbing a prop), generate a **dedicated pose or scene plate** matching the narration rather than pasting a generic front-facing standing sprite next to an empty prop or reusing the same hallway/street plate on consecutive shots.
7. **6-Frame Motion-Blur Whip-Pan Transitions**: Use `whip_pan_transition()` (6 frames = 0.20s at 30fps, paired with `whip_pan_progress()` and `sfx_whip_pan()`) on energetic time-jumps, location cuts, or punchline pivots to keep pacing snappy without relying solely on hard cuts or dissolves.
8. **Real FFmpeg Sidechain Audio Ducking + Grounded Foley SFX**: Always mix narration, BGM, and event-synced SFX through `mix_vo_bgm_sfx(..., use_sidechain=True)` in `scripts/audio_pipeline.py`. Layer scene-specific Foley cues (`sfx_wood_step()`, `sfx_drawer_slide()`, `sfx_rain_bed()`, `sfx_water_splash()`, `sfx_whip_pan()`) alongside UI/impact SFX so walking, stairs, drawers, and weather feel physically grounded.
9. **Shot Density Quota (Zero Slideshow Drag)**: Every 60-90 second chapter MUST contain at least 10-12 distinct visual shots or framings. Never hold a single background plate longer than 6 seconds without cutting to a new interior, close-up insert, or specialty graphic. Never reuse the same exterior background more than twice in a chapter.
10. **Four Visual Modes Per Chapter**: Rotate continuously across at least 4 modes every chapter: (a) layered living scene with grounded characters or context-appropriate foreground occluders, (b) close-up / rack-focus / mirror / prop insert (e.g., newborn in hospital bassinet, vanity mirror, kitchen drawer, mask reveal), (c) specialty graphic cutaway (`draw_hook_title_card`, `draw_silhouette_impact_frame`, `draw_dossier_counter`), and (d) signature camera move (6-frame `whip_pan_transition`, nested frame zoom, >2.2x `optical_zoom_crossfade`, `draw_horizontal_pan` with `scale >= 1.15`, or 3D `warp_door_swing`).
11. **Ground-Plane Physics & Doorway Causality**: For every room or exterior background, record `ground_y` and `forbidden_x_ranges` (furniture, windows). Render standing full-body characters via `place_character()` so feet lock to `ground_y` with a contact shadow. Entering or exiting a door or closet MUST follow physical causality: open door (`warp_door_swing`) -> move character into doorway clipped by `place_character_through_doorway()` -> close door. Never fade a character out in front of a closed door.
12. **Anchor-Locked UI & Multi-Pose Character Acting**: Never hardcode raw `(x, y)` arrow or bubble tail targets; capture `CharacterAnchor` from `place_character()` / `place_walking_character()` and pass it to `attach_bio_card()` and `attach_speech_bubble()`. Generate at least 2-3 expression or pose variants per key character using `image_references` face lock (plus an optional open-mouth variant for close-up spoken dialogue) on pure `#FF00FF` magenta backgrounds.
13. **Signature Style, Never the Same Frame Twice (Anti-Template Variation)**: Keep the channel's signature style — ink outlines, cel-shading, color palette, typography, and pacing — but vary what is happening inside every frame, in every video. NEVER reuse the exact same backgrounds, character poses, sprites, scene layouts, or camera angles from a previous video, and never repeat the same combination within one video. For each new video generate unique settings matched to that story's places and era, swap in new character sprites and pose/expression variants, and change camera angles and framings shot to shot (wide, waist-up, close-up insert, over-shoulder, low/high angle, rack-focus, specialty graphic). Before rendering, run a variation pass over the shot table: if two shots share the same background + pose + layout + angle, change at least two of the four. Vary more than the frames: pacing (shot lengths, chapter lengths, where the time-skip and callbacks land), hook wording and structure, chapter order emphasis, color grading mood, thumbnail composition, title phrasing, and outro wording must differ from the previous video. Write every script from scratch for its own topic and emotion — never reuse a script prompt, never reword a competitor's script, never repeat the same sentence patterns video to video. Add one original angle or fact the audience has not seen in this format, vary the title and description wording, and remind the user in the final delivery to keep the AI/altered-content disclosure set to Yes. The result must stay instantly recognizable as this channel while every video looks, sounds, and moves fresh and distinct — never a re-skinned copy of the last one, and never templated mass-produced content.

## Stage-by-Stage Production Workflow

Follow these 6 stages in order WITHOUT pausing. Never ask the user to say continue, approve a stage, or confirm the next step. If the user gave a topic, skip Stage 1 selection. If no duration was given, use 8-10 minutes for long-form. Ask at most ONE question at the very start, only if the topic itself is missing; after that, run every stage to completion in one go and deliver the finished result.

### Stage 1: Story Ideas & Hook Selection

If the user already named the character/topic, use it immediately and do not present a list. Only if no topic was given, present 12 numbered titles with a 1-line cold-open hook each and wait for the pick — that is the single allowed question.

### Stage 2: Target Duration & 10-Chapter Plan

Use the length the user gave (1 min ~180 words, 3 min ~540, 8 min ~1,440, 10 min ~1,800). If none was given, default to 8-10 minutes without asking. For standard long-form episodes (8-12 min), lock the structure to the **10-Chapter Folkford Blueprint** (`Prologue` + `Chapter I` through `Chapter IX`) so each chapter renders cleanly in 45-90s blocks.

### Stage 3: Folkford Viral Script Engine & Dual Script Delivery

Stage 3 **MUST** enforce the **10-Chapter Fixed Structure (`Prologue` + `Chapter I–IX`)** and all six viral retention rules below on every full episode (and condense proportionally onto the same beat architecture for short-form cuts):

#### Mandatory 10-Chapter Blueprint (`Prologue` + `Chapter I–IX`)

| Chapter | Target Window (8–10m) | Narrative Function & Required Viral Beats |
| :--- | :--- | :--- |
| **Prologue** | `0:00–0:15` | **4-Step Cold Open** (paired with 3.0s `draw_hook_title_card` + rapid montage). |
| **Chapter I** | `0:15–1:05` | **AGE 0 Birth & Origin**: Actual newborn in bassinet/crib; set era/family; plant **Callback #1**. |
| **Chapter II** | `1:05–2:00` | **Early Childhood & Time-Skip Pivot**: Hit mandatory `1:00–1:30` time-skip line; plant **Callback #2**. |
| **Chapter III** | `2:00–3:10` | **First Fracture / Awakening**: First dark turn or defining incident; plant **Callback #3** + **Canon Line #1**. |
| **Chapter IV** | `3:10–4:15` | **Escalation & Mid-Roll Engagement**: Rising stakes; plant **Callback #4** (if 4 callbacks); insert **8s Mid-Roll CTA at 35%–40%**. |
| **Chapter V** | `4:15–5:20` | **Transformation / Point of No Return**: Iconic persona/look locks in; pay off **Callback #1** (`"Remember that ___?"`). |
| **Chapter VI** | `5:20–6:25` | **Peak Infamy / Reign**: Signature exploits, dossier counter/montage; pay off **Callback #2** + **Canon Line #2**. |
| **Chapter VII** | `6:25–7:25` | **Cracks & Rivals / Hunters**: Opposition closes in; pay off **Callback #3**. |
| **Chapter VIII** | `7:25–8:30` | **Climax & Tragic Fall / Twist**: Peak confrontation, silhouette impact burst; pay off **Callback #4** + **Canon Line #3**. |
| **Chapter IX** | `8:30–9:30` | **Aftermath, Legacy & 3-Part Viral Outro**: `"Not bad for a..."` + **Triple-Beat Life Summary** + `"So tell me, would you...?"`. |

#### Six Mandatory Script Engine Rules (Folkford Retention Formula)

1. **0:00–0:15 Four-Step Cold Open (Prologue)**:
   - **Step 1 — 3 Iconic Feats**: Open with 3 rapid-fire achievements or infamous deeds the viewer will pull off.
   - **Step 2 — Tragic / Ironic Twist Hook**: Undercut the glory with 1 sharp ironic gut-punch or tragic reversal.
   - **Step 3 — Time-Snap Line**: Snap straight back to AGE 0 with the exact cadence: **`"But right now, you're a baby."`**
   - **Step 4 — Stripped-Down Negation Rhythm (`No X. No Y.`)**: Strip away every future weapon, title, or power in 2–3 punchy fragments (e.g., `"No mask. No knife. Just a crib."`).
2. **1:00–1:30 Mandatory Time-Skip Line**:
   - Between `1:00` and `1:30`, pivot out of early childhood using the exact signature line: **`"Years pass, and the cute kid? Gone."`**
3. **3–4 Planted & Paid-Off `"Remember that ___"` Callbacks**:
   - Plant **3–4** specific minor props, people, habits, or rules in Chapters I–IV, then explicitly pay each one off in Chapters V–VIII using the exact trigger phrase **`"Remember that ___?"`** (mark `[PLANT #1–4]` and `[PAYOFF #1–4]` in Part A so the visual table calls back the exact matching prop/character plate).
4. **35%–40% Frictionless 8-Second Mid-Roll CTA**:
   - At the **35%–40% runtime mark** (Chapter III/IV boundary), insert an **8-second (~20–25 words)** deadpan engagement pause that never breaks momentum, using the exact hook **`"most liked comment gets born next"`** (e.g., `"Quick pause. Drop who you want to be born as next in the comments. Most liked comment gets born next. Now back to your bad decisions."`).
5. **Mandatory Voice, Cadence & Canon Easter Eggs**:
   - **Second-Person Present Tense** strictly from first word to last (`"You cry."`, `"You grab the knife."`, `"You don't blink."`).
   - **7–10 Word Short Sentences** (~175 WPM), punctuated by crisp 2–4 word deadpan stingers.
   - **Deadpan Dry Humor**: Understated, matter-of-fact irony contrasting horrifying, tragic, or absurd moments.
   - **2–3 Iconic Canon Line Easter Eggs**: Weave **2–3** recognizable quotes or signature phrases from the source lore naturally into narration or on-screen speech bubbles so fans immediately recognize the wink.
6. **Mandatory 3-Part Ending (Chapter IX)**:
   - **Origin Callback**: **`"Not bad for a..."`** echoing the helpless AGE 0 / humble start from Prologue/Chapter I.
   - **Triple-Beat Life Summary**: 3 crisp parallel summary beats recapping the character's entire life arc.
   - **Closing Engagement Question**: **`"So tell me, would you...?"`** (e.g., `"So tell me, would you survive being born as [Character], or tap out before Chapter Three?"`).

#### Dual Script Output Format

Deliver two clearly separated sections:

- **Part A (Visual Shot Table)**: Chapter-by-chapter (`Prologue` + `Chapter I–IX`), shot-by-shot beats (2.0-5.5s each, minimum 10-12 shots per 60-90s chapter, starting with Shot 1 = 3.0s `draw_hook_title_card`) specifying visual mode, background plate, age-accurate character pose variant (newborn in crib for AGE 0 birth beats; open-mouth variant only for close-up dialogue), ground/waist-up walking/doorway blocking, occluder/mirror/mist/candlelight/water-splash FX (strictly no `window_frame` on normal interior dialogue), Whip-Pan cut points, single-side locked UI overlay, `[PLANT #N]` / `[PAYOFF #N]` visual callbacks, and SFX cue. End Part A with the Iron Law 13 variation pass: confirm no two shots repeat the same background + pose + layout + camera angle, and no background, sprite, or layout is carried over unchanged from a previous video.
- **Part B (Clean Voice-Over Script)**: Pure narration organized by `Prologue` + `Chapter I–IX` with zero stage directions or brackets so it is ready for direct recording or TTS, verifying all 6 Folkford script rules above. If the user uploaded narration, use it. If not, generate AI narration via `text_to_speech` without asking, and note in the final delivery that the voice can be swapped for the user's own recording.

### Stage 4: Audio Sync & Layered Asset Pack (Per Chapter)

1. Run `probe_audio_and_silences()` and `extract_rms_envelope(vo_path, fps=30)` from `scripts/audio_pipeline.py` to map every spoken phrase, pause timestamp, and per-frame vocal RMS curve.
2. Generate a Character Reference Sheet first, then pass its reference ID in `image_references` for all age/pose/expression variants on pure `#FF00FF` magenta backgrounds (zero shadows, wide gaps between characters). Always include an actual **AGE 0 newborn/infant** asset if the chapter has a birth/crib scene, and generate a face-locked **open-mouth variant** only for characters with close-up spoken dialogue lines.
3. Generate all distinct 16:9 orthographic backgrounds needed to hit the 10-12 shot quota (including hook card backdrop, hospital nursery crib interior, vanity mirror/close-up plates for >2.2x zooms, and interior plates for 3D door reveals).
4. Generate 2 contrasting instrumental BGM tracks with `music_gen` (warm era theme + dark suspense theme) or use user-supplied Drive BGM/SFX.

### Stage 5: 1080p 30fps Render & Mandatory V3.1 Visual QA Gate

1. Mix VO + sidechain-ducked BGM + event-synced SFX (including `sfx_whip_pan()` and `sfx_water_splash()` where used) via `mix_vo_bgm_sfx(..., use_sidechain=True)` in `scripts/audio_pipeline.py`.
2. Render the chapter at 1920x1080 30fps (`libx264`, `-crf 18`, `yuv420p`, `+faststart`) using `scripts/render_runner.py`, which automatically generates a 4x4 16-frame `qa_contact_sheet.png`.
3. Inspect `qa_contact_sheet.png` with `view_file` BEFORE showing the MP4. Verify every single item on this checklist:

- Frame 1 (`t=0.00s`) opens directly on the 3-second strong Hook title card with crisp stacked title, hero close-up, active particles, and visible push-in motion.
- **Zero procedural black oval mouth patches** on any face; characters keep closed mouths during narration, blink naturally, and use face-locked open-mouth art cuts only for close-up dialogue.
- **Zero forced `window_frame` cross-mullions** on normal interior two-person dialogue shots (`window_frame` appears only on genuine exterior-looking-in compositions).
- **Zero mid-shot `attach_bio_card` jumps** across screen center in moving shots, and **zero left/right black borders** on horizontal pans (`scale >= 1.15`).
- **Birth / AGE 0 scenes show an actual infant inside a crib/bassinet** (never an 8-year-old child sprite), and any falling-into-water beat displays crisp `draw_water_splash()` particles.
- All standing full-body character feet sit on `ground_y` with contact shadows and zero furniture/window overlap; all walking shots use waist-up medium close-up framing (`place_walking_character`) with zero foot-sliding.
- 6-frame `whip_pan_transition` cuts smear smoothly without black gaps, and every door/closet entry opens before the character passes through.
- Zero magenta edge spill, zero double-limb overlaps, and legible grunge stamps not blocking faces.

Fix any failure in one pass, re-verify the contact sheet, then deliver the MP4 via `google:show_file`.

### Stage 6: Viral Split-Screen Thumbnail Auto-Generation ("AGE 0 vs Adult Villain")

Immediately after Stage 5 QA passes (or whenever the user requests the episode thumbnail), automatically generate the high-CTR **"AGE 0 vs Adult Villain"** 16:9 split-screen YouTube thumbnail (`1280x720` PNG) using the episode's locked character assets:

1. **Automated Deterministic Compositor Path (Default — Zero Face Drift)**:
   - Call `draw_split_thumbnail()` in `scripts/compositor_25d.py` with:
     - `left_bg_bgr` = warm bright nursery/hospital crib backdrop + `left_char_bgra` = locked **AGE 0 newborn/infant** asset (or a dedicated AGE 0 baby-in-crib plate with `left_char_bgra=None`),
     - `right_bg_bgr` = dark fiery/crimson horror night backdrop + `right_char_bgra` = locked **Adult Villain** menacing close-up sprite (or dramatic adult villain plate),
     - `left_label="AGE 0"`, `right_label="AGE [XX]"` (or villain age/title, e.g., `"AGE 30"` / `"THE KILLER"`), `vs_text="VS"`, and optional bold top hook `title_text` (short 2-3 words max, or `None` for ultra-clean YouTube mobile readability).
   - Output to `artifacts/file_generation/ttl=63d/output/thumbnail_age0_vs_adult.png`.
2. **Optional AI-Enhanced Split Variant (`image_gen`)**:
   - If the user also wants a painted A/B test cover, call `image_gen` with `aspect_ratio="16:9"` passing the episode's Character Reference Sheet + Age 0 & Adult Villain references in `image_references`, using the Locked Art-Style Prompt Formula + split-screen composition ("Left half: innocent newborn baby in warm pastel nursery crib; Right half: menacing adult villain close-up in dark crimson firelight; bold jagged comic split line down the center; no text"), then overlay crisp `"AGE 0"` vs `"AGE [XX]"` badges via `draw_split_thumbnail()` or deliver directly.
3. Inspect `thumbnail_age0_vs_adult.png` with `view_file` to verify high contrast, legible badges at mobile thumbnail size, and exact character face lock, then present it alongside the MP4 via `google:show_file`.

## Locked Art-Style Prompt Formula

Reuse this exact style prefix across every `image_gen` call in an episode:

```text
2D adult-animation cartoon illustration in the style of modern YouTube animated biography channels: clean uniform dark brown-black ink outlines (#1C1616), warm vintage [ERA] palette, subtle soft airbrush cel-shading and rich surface textures. Flat orthographic straight-on composition. No text, no watermarks, no speech bubbles.
```

For character sheets, append:

```text
Isolated on a completely flat, solid, uniform bright magenta background (#FF00FF) with zero shadows and zero ground plane. Wide empty magenta space between characters.
```

## Bundled Scripts (`scripts/`)

- `scripts/compositor_25d.py`: V3.1 engine preserving all V2/V3 APIs (`CharacterAnchor`, `place_character`, `place_character_through_doorway`, `attach_bio_card`, `attach_speech_bubble`, `draw_silhouette_impact_frame`, `draw_dossier_counter`, `draw_horizontal_pan`, `optical_zoom_crossfade`, `warp_door_swing`, `apply_rack_focus`, `draw_grunge_stamp`, zero-halo `key_magenta`, `split_character_sheet`, `draw_hook_title_card`, `draw_particle_overlay`, `is_auto_blink`, `draw_facial_micro_overlays`, `place_walking_character`, `draw_foreground_occluder`, `draw_mirror_reflection`, `draw_mist_layer`, `draw_candlelight_fx`) plus V3.1 upgrades:
  - Procedural oval mouth patch removed from `draw_facial_micro_overlays` (auto-blink only); `sprite_open_bgra` support added to `place_character` / `place_walking_character` for face-locked dialogue cuts.
  - `attach_bio_card` single-side locking (`lock_side`, `ref_cx`) + multi-character face collision avoidance (`avoid_anchors`), and `draw_horizontal_pan` enforced `scale >= 1.15` + `BORDER_REPLICATE` in `camera_crop`.
  - `draw_water_splash` for falling-into-water spray & foam crown particles.
  - `whip_pan_transition` + `whip_pan_progress` for 6-frame directional motion-blur Whip-Pan cuts.
  - `draw_split_thumbnail` for Stage 6 "AGE 0 vs Adult Villain" viral split-screen thumbnail auto-generation.
- `scripts/audio_pipeline.py`: `ffprobe` + `silencedetect` beat analyzer, `extract_rms_envelope` + `get_frame_rms` per-frame vocal envelope extractor, procedural UI/impact/water/transition SFX synthesizers (`sfx_whoosh`, `sfx_pop`, `sfx_door_creak`, `sfx_stamp_thud`, `sfx_eerie_boom`, `sfx_counter_tick`, plus V3.1 `sfx_water_splash`, `sfx_whip_pan`, `sfx_wood_step`, `sfx_drawer_slide`, and `sfx_rain_bed`), and `ffmpeg` `sidechaincompress` real sidechain-ducked broadcast mixer (`mix_vo_bgm_sfx`).
- `scripts/render_runner.py`: Multiprocessing frame renderer piping raw BGR24 frames into `ffmpeg` H.264 MP4 + automatic 4x4 Visual QA contact sheet builder.

## Gotchas

- **Never key on green (`#00FF00`)** if characters wear green, teal, or yellow-green outfits; `#FF00FF` magenta is mathematically safe for skin, suits, denim, and green fabrics.
- **Never draw procedural black oval mouths on faces**: keep mouths closed during narration and use a reference-locked `sprite_open_bgra` cut only for close-up dialogue.
- **Never slap `window_frame` on normal interior dialogue shots**: use `window_frame` strictly when the camera peers in from outside a window.
- **Never leave `attach_bio_card` unlocked (`side="auto"` without `ref_cx`) on a character crossing screen center**: always pass `side="left"` / `side="right"` or `lock_side`.
- **Never put an older child sprite in a birth/newborn scene**: always render an actual infant inside a crib/bassinet.
- **Never horizontally slide full-body sprites across floors**: use `place_walking_character()` waist-up framing (optionally behind `draw_foreground_occluder(style="railing")`).
- **Render long-form episodes chapter by chapter**: render 60-90s chapters and concatenate with `ffmpeg -f concat -safe 0 -c copy`.
