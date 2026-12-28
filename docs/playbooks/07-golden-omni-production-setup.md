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

Finish picture through `ssram render --combo|--look` so the look grade, loudness, and receipt stay on the official path. Gate the episode with `ssram drama lint episode.json` before burning Omni quota.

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
