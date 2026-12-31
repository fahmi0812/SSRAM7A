# Playbook 06 — 5x Credit-Saving Economics, Academy Field Guide & SSRAM7A v2 Upgrade Blueprint
> **Synthesized from:** Higgsfield Master KB and academy/workshop notes (those source transcripts are not stored in this repository) + direct audit of this repository. Current roster: [`docs/grokbot-wiring-blueprint.md`](../grokbot-wiring-blueprint.md). Content production: Persona Studio. Repo and infra upgrades: Stack Engineer.

---

## 1. The 5x–10x Credit-Saving Playbook (Workshop + Academy Field Guide)
Higgsfield's production teams rely on **6 structural habits** to cut credit burn by **5x–10x** while eliminating AI slop:

1. **480p Draft First, Selective 1080p/4K Final Only:**
   - Never burn 1080p/4K credits while testing acting, pacing, or blocking.
   - **Exact Field Guide Benchmark:** Seedance 2.5 480p draft = **90 cr** vs 1080p upscale = **480 cr** (>5x cheaper). HappyWAN 30s at 480p = **30 cr** vs 1080p = **120 cr** (4x cheaper).
2. **Decide Everything as a Still First (Soul Cinema -> Seedream 5.5, Single-Pass Edits):**
   - **~70% of video quality comes from the location still.** Bad input = bad video.
   - Iterate fast in **Soul Cinema / Soul 2** (~0.125 cr/image; 8 images = 1 credit) for organic textures & unique faces, then do surgical **Single-Pass Edits** and 4K sheets in **Seedream 5.5**.
   - **Avoid marketing models for film stills:** GPT Image oversharpens (compounding on repeated edits -> ruins video); Nano Banana produces waxy/plasticky skin & symmetrical head-on faces.
3. **Save Assets as `@Elements` & Version Explicitly:**
   - Never re-upload or re-describe. Name assets like a real production (`Leo_original`, `Roko_V8`) and assign clear reference roles (`@character_1`, `@prop_1` + owner/orientation, `@location_1`).
4. **3D Grey-Box Previs in Blender (Free Higgsfield Blender Plugin):**
   - Prompt-only multi-character seating/180° shots burned ~5,000 credits and still swapped seats; grey-box blocking nailed it in 3 iterations.
5. **Prompt Repair Request Loop (Instead of Blind Re-Rolling):**
   - Save tested prompt + take, write errors in plain language (`What went wrong -> What I want instead`), have Claude/LLM revise every affected line consistently, and change **one camera/blocking variable at a time**.
6. **Right-Sized Model & Credit Selection Matrix (Verified from Field Guide + State of AI Video Report):**

| Use Case | Best Model / Tool | Verified Cost / Limit | Why Use It |
| :--- | :--- | :--- | :--- |
| **First-Look Stills & Texture Swatches** | **Soul Cinema / Soul 2** | **~0.125 cr/img** (8 imgs = 1 cr) | Organic cinema textures, non-generic faces, zero plasticky sheen. |
| **4K Character Sheets & Surgical Edits** | **Seedream 5.5** | Higher cr/img (run fewer iters) | Preserves Soul's natural skin/film texture during single-pass edits. |
| **Fast 45s Multi-Shot Short Drama** | **HappyWAN** | Up to **45s** · 30s 480p = **30 cr** · 1080p = **120 cr** | Dynamic camera work, strong acting/emotion, usable native voices. |
| **Flagship 4K Photoreal Drama / Commercials** | **Seedance 2.5** | Up to **30s** · 480p = **90 cr** · 1080p = **480 cr** | Flagship realism for festival/brand hero pieces (watch for unrequested BGM). |
| **Balanced Brand/UGC/Cinematic & Anime Lock** | **Kling 4.5** | ~70% usable takes (Start+End frame) | Most balanced model in Higgsfield 2026 data: 33% Brand, 32% UGC, 16% Cinema. |
| **Contextual Text/Subtitles & Minimal Assets** | **Meta Muse Video 2** | — | Strong contextual reasoning; short prompts; keeps on-screen text/subtitles clean. |
| **Cheapest Narrative / K-Drama / Selfie UGC** | **MAGI-2** | **$0.08/sec** | Extreme face & product-logo lock from 1–2 photos; dramatic audio drops. |
| **Voices from Scratch** | **Seed Audio 1.5** | — | Top workshop pick for locking character Voice IDs ("Voice is a reference, not a lottery"). |
| **Zero-Cost `@studiozxz` Pilot & Season 1** | **Google Vids Omni Bahan** | **$0** (~480s promo quota; 10s, max 6 refs) | Best free execution engine when fed Higgsfield-grade 4-check locked stills. |

---

## 2. Market Validation from *The State of AI Video Report (First Edition, 2026)*
Survey of **4,214 working creators across 125 countries** + **800M+ AI media generations (Jan–Jun 2026)**:
- **Commercial dominance:** **~70–85%** of platform activity is commercial/advertising work; **590 Fortune 500** / 170,000+ corporate accounts use Higgsfield.
- **Clients want AI & pay MORE, not less:** **42.5%** of in-house brand teams & **39.3%** of agencies say clients actively expect AI; **32%** of client-facing creators are **charging more** since adopting AI seriously (only 15% lowered rates), with emerging markets seeing the biggest leverage jump (e.g., Nigeria **61.3%** charging more).
- **Agentic production is the blue ocean:** Only **4%** of active paying creators use end-to-end agentic production regularly (**59%** curious, **15%** didn't know it existed) — meaning this repository plus Persona Studio for content and Stack Engineer for repo/infra puts us in the top 4% globally.
- **Human craft + authenticity win:** **71.9%** say the best work combines human creative direction with AI execution; **72.7%** of influencers are positive on AI because audiences connect with perspective & story, not raw production cost.

---

## 3. Concrete `SSRAM7A` v2 Upgrade Blueprint (Summary)
The separate upgrade spec that used to sit outside this repository is not in the clone, so this section is the in-repo blueprint. The lint gates below are implemented in [`internal/microdrama/lint.go`](../../internal/microdrama/lint.go). Repo and infra changes from this blueprint go to Stack Engineer. Finished content still goes through Persona Studio.
- **Expand `ssram drama lint` from 7 -> 11 deterministic gates:**
  - Keep existing `OPTICS-01..04` + `MICRODRAMA-01..03`.
  - Add **`LOC-01`** (4-check Location Lock: motivated light, anchor object, 3/4 angle, 180° reverse ref).
  - Add **`ASSET-01`** (>2-shot recurring prop lock with ref + owner; character sheet hygiene).
  - Add **`PROMPT-01`** (Line-1 `Size + Angle + Lens` clause, ban facial-muscle micromanagement in favor of emotional subtext, ban 6 image slop tells).
  - Add **`DRAMA-04`** (4-part viral drama arc: Hook Peak -> Context Trope -> Escalation/Twist -> Cliffhanger + K-drama `music_dead_stop_shot` cue).
- **Backward compatible:** Legacy `episode.json` files without v2 optional fields emit non-breaking `warn` messages (unless `strict_v2: true` or explicit anti-pattern detected); `ValidEpisode1()` passes all **11/11 gates** with 0 warnings.
- **Skill files in this repository:** [`packs/creator/skills/microdrama-studio/SKILL.md`](../../packs/creator/skills/microdrama-studio/SKILL.md), [`packs/creator/skills/microdrama-studio/references/camera-and-prompt-vault.md`](../../packs/creator/skills/microdrama-studio/references/camera-and-prompt-vault.md), and [`packs/creator/skills/microdrama-studio/references/ugc-ads-and-second-brain.md`](../../packs/creator/skills/microdrama-studio/references/ugc-ads-and-second-brain.md).
