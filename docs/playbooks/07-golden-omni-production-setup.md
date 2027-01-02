# Playbook 07 — Golden Google Vids Omni Production Setup
> **Synthesized from:** live multi-episode Google Vids Omni R&D. Portable and brand-agnostic. Use this as the default finishing contract for `Klip video AI -> Bahan` (Omni) microdrama, UGC, and drama-ad episodes.

---

## 1. Golden Engine & Master Spec

Lock the engine before writing a single Omni prompt.

| Lock | Contract |
| :--- | :--- |
| **Engine** | Google Vids `Klip video AI -> Bahan` (Omni). Native clip audio. |
| **Voice** | Omni native dialogue and room tone. Do **not** run a separate TTS or lip-sync pass. |
| **Aspect / raster** | Native `9:16` `1080p` export. |
| **Loudness** | Two-pass FFmpeg `loudnorm` to **`-16.0 LUFS`**, true peak **`TP <= -1.5 dBFS`**. |
| **Pixel format** | `yuv420p` |
| **Container** | `+faststart` so the MP4 plays before the full download finishes. |
| **Subtitles** | Synced verbatim English, **`<=2` lines**, lower-third. |
| **Hook title** | Burn a `0–2.6s` hook title over the opening. |
| **Watermark** | Hold the watermark on the last **`2.2s`**. |

Finish picture through `ssram render --engine ai-video --combo|--look` so the assembler uses every clip in `clips/` (or `edit.json`), keeps native clip audio when there is no mix track, burns `--subtitles`, and writes `render.otio` for Kdenlive or DaVinci Resolve. Delivery masters are `1080x1920`, `30 fps`, AAC `48 kHz`. Gate the episode with `ssram drama lint episode.json` before burning Omni quota.

Suggested two-pass loudnorm (measure, then apply):

```bash
ffmpeg -i mix.wav -af loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json -f null -
ffmpeg -i picture.mp4 -i mix.wav -c:v libx264 -pix_fmt yuv420p -c:a aac \
  -af loudnorm=I=-16:TP=-1.5:LRA=11:measured_I=...:measured_TP=...:measured_LRA=...:measured_thresh=...:offset=...:linear=true \
  -movflags +faststart -shortest out.mp4
```

---

## 2. Borderless Omni Prompt Guardrail

Literal physical film-stock **print** phrases in an Omni video prompt cause the model to draw fake black film borders and sprocket holes around the frame.

**Never put these in an Omni prompt:**

- `Kodak Gold 200 print`
- `Kodak print`
- `film print border`
- `sprocket holes` (unless negated)
- `polaroid frame`

**Always include:**

```
full-bleed borderless frame, no film borders or sprocket holes
```

Keep the actual film-stock color grade in post. Describe only color and light in the Omni prompt (`warm gold-amber grade, honey skin, slightly faded cyan shadows`). Apply the look with `ssram render --combo|--look` so `ffmpeg_vf` carries the grade.

`ssram drama lint` `PROMPT-01` fails closed on un-negated print-border triggers. Remediation: *Use full-bleed borderless frame, no film borders or sprocket holes in Omni prompts and apply film-stock grade in FFmpeg post.*

---

## 3. Verified Blocking & Multi-Character Rules

### 3.1 Default coverage

- Solo MCU / CU on `50mm–85mm`.
- Real OTS via `50mm-ots-intimate`: blurred foreground shoulder, **no second face**.
- Keep solo close-up + solo medium coverage at **>=70%** of character shots (`MICRODRAMA-02`).

### 3.2 Wide / multi-character shots

- Cap at a **2-person medium-wide (`35mm`)**.
- Optional: a **blurred foreground shoulder of a 3rd person**.
- Never stage a 3-person wide row.
- **Strictly 1 speaker per multi-character shot.** The listener reacts; they do not talk over the line.
- `MICRODRAMA-02` already fails `characters > 2` on an Omni shot. Lint also warns when a multi-character prompt implies a 3-person wide row or simultaneous speakers.

### 3.3 Omni reference policy

Google Vids Omni accepts at most **6** reference images.

| Shot type | Attach | Do not attach |
| :--- | :--- | :--- |
| Solo / OTS | **single-face ref + Location + Prop** | extra faces |
| Wide / male | **zero-people Location + Prop refs + contrasting wardrobe anchors** | multi-face Composite Keyframes; policy-blocked male face refs (HTTP 400) |

Never attach a multi-face Composite Keyframe. If a male face ref is policy-blocked, drop the face ref and lock identity with wardrobe, location, and props.

### 3.4 Anti-anomaly props

Avoid high-anomaly hand-to-mouth and dual-screen interactions:

- `two-sided smartphone`
- `phone screen facing both`
- `eating near mouth`
- `drinking from glass`
- `sipping cup`

Anchor hands firmly to simple single-geometry props (a closed phone face-down, a cup held at rest below the chin, a folder, a key). `ASSET-01` emits a warning on these phrases so legacy manifests stay valid.

---

## 4. Mandatory Post QA Pipeline

Do not grade or burn subtitles until picture QA is clean.

1. **`videoReview` pass** on every Omni take. Watch the full clip, not a thumbnail.
2. **Surgical trims BEFORE the final FFmpeg look grade and subtitle burn:**
   - Cut the **1–1.5s opening dead stare**.
   - Cut a **closed-mouth audio lead** (voice starts while the mouth is still shut).
   - Cut a **late-clip hand melt**.
3. **Then** apply the look grade (`ssram render --combo|--look`), two-pass `loudnorm`, `yuv420p`, `+faststart`, synced `<=2`-line EN subtitles, `0–2.6s` hook title, and last-`2.2s` watermark.

If a take fails Level-1 integrity (hands, face, borders, extra people), regenerate or trim. Do not hide a bad Omni frame under a heavier grade.

### 4.1 High-Motion Take Finishing (Silent Motion-Ref Prep + 2K/60fps Upscale)
Fast spins, hair whips, or dance takes generated at `720p/24fps` often soften or stutter on peak motion. Run this local finishing chain when native output is low-fps or driven by a 3D white-mannequin/phone motion reference:
1. **Before generation — strip reference audio:** `ffmpeg -i motion_ref.mp4 -an -c:v copy motion_ref_silent.mp4` so reference sound never interferes with motion transfer.
2. **Local 2x AI upscale + optical-flow interpolation (when local GPU models are installed):**
   - Upscale `720x1280` -> `1440x2560` (vertical 2K) with `2xNomosUni` (or `ffmpeg` `zscale=1440:2560:filter=lanczos` + mild `unsharp` fallback).
   - Interpolate `24fps` -> `60fps` with `RIFE v4.25` (keeps fast cloth/hair trajectories smooth; avoid heavy FFmpeg `minterpolate` on chaotic backgrounds where it warps straight lines).
3. **Lossless audio re-mux:** mux the original/licensed music track plus cloth/footstep foley back onto the upscaled picture (`-map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k -movflags +faststart -shortest`) and run two-pass `-16 LUFS` loudnorm.
---

## 5. Google Flow (`flow.google.com`) Verified Browser Playbook & Auto-Fallback (Dec 2026)

Google Flow runs on a **separate credit pool** from Google Vids (Google AI Pro = `1,000 credits/mo`, resets monthly; cannot top up Google Vids). Use Google Flow as the **auto-fallback** when Google Vids promo quota hits `0s`, before falling back to paid APIs.

| Setting | Verified Contract (Dec 2026) |
| :--- | :--- |
| **UI mode** | Chat-agent driven (`Setelan agen -> Default video`), replacing the legacy direct prompt box. |
| **Reference upload** | Click `+` (`"Tambahkan bahan ke kotak perintah"`) -> `Upload media` -> select character cast sheet / prop asset -> `Tambahkan ke perintah`. Zero policy refusal on verified character/prop refs. |
| **Models** | `Omni 1.2 Flash` (default, `9:16` / `16:9`, native audio) and `Veo 3.1 - Lite`. |
| **Verified pricing (`Omni 1.2 Flash`)** | `3 credits/sec` -> `4s = 12 credits`, `8s = 24 credits` (`8s` max per clip; `10s` not offered). |
| **Credit confirmation** | Agent prompts `Apakah Anda ingin mulai membuat 1 video ini menggunakan X kredit?` -> click `Setujui`. |
| **Free `1080p` download** | Editor download menu -> `1080p (Resolusi ditingkatkan)` (~1 min upscale, `0` extra credits). |
| **Borderless prompt guard** | Always include `"full-bleed borderless frame, no film borders"`. |

**Why the borderless guard matters on Flow:** writing `"35mm film grain"` alone without a borderless guard can trigger a fake `50mm` top film border in Google Flow / Vids Omni. `ssram drama lint` `PROMPT-01` emits a warning when an `omni_video` shot contains bare `"35mm film grain"`, `"35mm grain"`, or `"film grain"` without `"borderless"` or `"no film border"`. Keep film grain in FFmpeg post.

---

## 6. Global 2026 Retention & Publishing Standards (Reels / TikTok / Shorts)

- **Zero-outro rule:** Hard-cut `0.5–0.8s` after the emotional payoff + subtle `@brand` tail watermark. Do **not** append `"like & follow"` outro cards — they trigger pre-ending retention cliffs and engagement-bait throttling. Put discussion or DM-share questions in captions or pinned comments instead.
- **Global English prime-time overlap:** `04:30 WIB` (`16:30 EST` / `21:30 GMT`) hits US East/West, UK/EU, and Australia simultaneously.
