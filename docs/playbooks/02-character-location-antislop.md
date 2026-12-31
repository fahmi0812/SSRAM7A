# Playbook 02 — Character/Location Lock, Video/Voice ID & Anti-Slop QA
> **Synthesized from:** Higgsfield Master KB (`03-character-realism-antislop.txt`, `08-microdrama-antislop-shorts.txt`, `09-workshop-104-slides-breakdown.txt`, `01-workshops-masterclasses.txt`) — including *AI Filmmaking: The $2M Pipeline (104 Slides)*, *How to Make Ultra Realistic AI Videos (28 Best Tips)*, *How I Get Perfect AI Realism in Every Shot*, *Ultra Realistic AI Characters (Seedance 2.5 + Claude Fable 5.2)*, *AI Videos Look Bad? Here's Why*, and *Cinema Studio 2*.

---

## 1. The 70% Rule: Location Lock (4 Mandatory Checks)
Roughly **70% of final video quality comes from the location image**, not the video prompt. The video model never fixes a bad input — it multiplies bad textures, warped geometry, and flat lighting into every single frame.

Every location asset (`@loc_<name>_v1`) MUST pass **4 checks** before generating a single video frame:
1. **Motivated Light Source:** Visible, physically logical light source (window key, practical lamp, skylight, neon sign *only if story-motivated*). Reject omnidirectional/flat "lit from everywhere" AI lighting.
2. **One Large Anchor Object:** A prominent physical object (table, sofa, bar counter, desk, pillar) that grounds character blocking and camera perspective.
3. **3/4 Perspective Angle (Never Flat Front):** Shoot environments at a 3/4 diagonal angle to create foreground/midground/background depth. Flat head-on walls scream cheap AI.
4. **180° Reverse Angle Ready:** Generate and lock the **reverse 180° angle** of the same room before shooting dialogue so shot/reverse-shot cuts keep identical lighting, color palette, and background architecture.

### Surgical Image Fixes (Never Regenerate the Whole Room)
- If a location is 95% great except an unreadable sign or ugly monitor, attach the image and ask to **fix only that specific element** (e.g., *"make the WC sign readable, keep everything else identical"*). Never throw away a locked location over a 5% flaw.

---

## 2. Character Lock: 3-Panel Sheet, Neck-Crop Hack & Video/Voice ID
### 2.1 The 3-Panel Character Sheet (Exact Rules)
Do **not** pack 20 tiny turnaround thumbnails into one sheet (low pixel density destroys face fidelity). Build a crisp **4K 3-panel character sheet** with these exact rules:
1. **Plain Neutral Dark/Medium Gray Background:** Never pure white or pure black — gray eliminates background color bleed and visual noise so skin tone, hair, and fabric stay clean.
2. **Exactly 3 Views:**
   - Panel 1: **Close-up Face Portrait** (high-resolution pores, eyes, hair, accessories).
   - Panel 2: **Full-Body Front View** (complete silhouette & outfit).
   - Panel 3: **Full-Body Back View** (prevents the video model from guessing/hallucinating the outfit when the character turns around).
3. **The Neck-Crop / Face-Erase Hack:** **Crop or erase the tiny face on the Full-Body Front View** (cut at the neck). Why? If a tiny low-res face appears on the full-body panel, the video model sometimes samples *that* tiny face instead of the 4K close-up portrait, causing face drift!

### 2.2 Multi-Reference Texture Cleanup ("Sheet Dream" Method)
When a generated actor has waxy/plastic skin or dead hair, feed the character sheet plus targeted micro-references and **explicitly assign what to pull from each image**:
- Ref 1 -> character identity / model sheet
- Ref 2 -> natural hair strand texture
- Ref 3 -> real human skin pores & micro-imperfections
- Ref 4 -> fabric weave / background lighting

### 2.3 Video Turnaround & Video/Voice ID
- **Video Turnaround (MAGI-2 / Seedance):** For complex characters, armor, or props (e.g., a robot or distinctive outfit), generate a **short rotating turnaround clip in a gray studio** and pass that *video* as reference instead of a static image.
- **10-Second Video ID Clip:** Lock a 10-second reference clip per main character so face, body language, and **voice** stay consistent across episodes (*"Voice is a reference, not a lottery"*).
- **Performance First, Voice Last:** Direct the acting, subtext, and physical delivery first; lock/swap final voice timbre last so vocal performance never handcuffs visual acting.

### 2.4 Multi-Episode Character Hygiene (Swatch Lock, Modular Refs & Prop Strip)
Keep serialized characters consistent across episodes and costume swaps without blowing the 6-ref `MICRODRAMA-02` cap:
- **4–6 Hex Color Swatch Lock (`color_swatches`):** Lock **4 to 6 exact `#RRGGBB` hex swatches** per character in the cast manifest / series bible (skin undertone, hair, primary garment, secondary garment, accent/footwear) so skin tone and wardrobe colors never drift across episodes or lighting shifts.
- **Modular Base vs. Wardrobe/Hair Split:** Keep the identity anchor (`character_base` 3-panel sheet) separate from neutral-background `outfit_ref` and `hair_ref` assets. For costume or hairstyle changes in Google Flow / Google Vids, swap only the wardrobe/hair `Bahan` slot instead of regenerating the actor — staying strictly within `<= 6` `omni_ref_images` per shot.
- **Incidental Handheld Prop Hygiene:** Strip incidental handheld items (phone/smartphone, lanyard, ID badge, coffee cup/mug, tote bag/handbag) from character base sheets and wardrobe assets unless the reference is explicitly a selfie pose. Stray handheld objects baked into a base sheet cause video models to hallucinate or melt phantom props in non-prop shots.
- **Still and outfit poses:** Write stance, crop, and hand contact with [`packs/creator/skills/portrait-pose-spec/SKILL.md`](../../packs/creator/skills/portrait-pose-spec/SKILL.md). Use picture-left/picture-right, body landmarks, and head tilt in degrees. If a limb is outside the crop, write `not visible`.

---

## 3. The `> 2 Shot` Asset Rule & Single-Pass Edit Discipline
- **`> 2 Shot` Prop Rule:** Any prop appearing in **more than 2 shots** (glasses, contract folder, coffee cup, headphones, lipstick, weapon) MUST have its own locked asset image (`@prop_<name>_v1`). Otherwise it morphs shape/color between cuts.
- **Single-Pass Edit Rule (Stop Stacking Edits!):** Never iterate 4–5 edits on top of an already-edited image (e.g., edit 1 add glasses -> edit 2 change shirt -> edit 3 tweak face). After 5 stacked passes, skin pores turn into waxy, muddy **AI slop** that breaks shot-to-shot consistency. **Always branch every new edit directly from the clean original master image in a single pass.**

---

## 4. Directing & Prompting Rules (Anti-Vague, Anti-Slop)
### 4.1 Line 1 Formula & The 5 Decisions
Never prompt *"a cinematic cool shot."* Before writing a prompt, decide **5 explicit facts**: `Who + Where + What's happening + What camera move + What mood`.
- **Line 1 of every shot prompt:** `Shot Size + Camera Angle + Focal Length` (e.g., `50mm MCU, three-quarter angle, eye-level`).

### 4.2 Emotional Context Prompting (Subtext > Facial Muscle Micromanagement)
- **WRONG (produces robotic grimaces):** *"furrowed eyebrows, left lip twitching, eyes wide 20%, slight frown."*
- **RIGHT (produces cinema acting):** Describe the **internal psychological context and objective** — e.g., *"He just got fired ten minutes ago and is desperately trying to hide his panic while convincing the interviewer everything is fine."*

### 4.3 Spatial Control Hacks When Text Fails
1. **Top-Down Map + Clock Positions:** Drop your location image into Claude -> generate a simple top-down floorplan with a colored anchor box -> prompt camera paths by clock face (*"Camera starts at 5:00, orbits behind the red box, looks into the center"*). Solved a shot that failed 40 text-only tries.
2. **Terrible Stick-Figure Sketch:** Draw a rough 10-second color-coded sketch (e.g., blue = keeper, yellow = coach, arrows = facing direction) and attach it as reference to fix placement instantly.
3. **Self-Filmed Motion Reference:** Shoot a 5-second clip on your phone performing the exact walk/gesture/handheld shake, attach it with the character sheet & location, and instruct: *"Extract ONLY the movement rhythm and camera motion from this clip."*
4. **Grey-Box Blender Previs (+ Phone-to-Blender Camera):** Block complex orbits or handheld moves with simple grey boxes in Blender (or stream phone gyro into Blender) and feed the grey-box render as motion input.

---

## 5. The 3-Level Anti-Slop Audit Hierarchy
Audit every generated still and video clip **from bottom to top** — never polish Level 3 Cinema if Level 1 Integrity is broken:

| Level | Audit Focus | Common AI Slop Failure Modes | Fix |
| :--- | :--- | :--- | :--- |
| **Level 1: Integrity** *(Fix First)* | Physics, anatomy, identity lock | Morphing fingers/limbs, melting props, floating objects, jumping birthmarks, face shifting when turning head, waxy/plastic skin from multi-pass edits. | Fix source keyframe first (single-pass from master), use 3-panel sheet w/ neck crop, switch to Video Turnaround or motion ref. |
| **Level 2: Logic** *(Fix Second)* | Continuity & spatial truth | Wrong seat/blocking, eyeline mismatch across cuts, prop disappearing/changing, accent drift, illogical background details (assistant's photo in model pile), empty-room syndrome. | Wide master establishing shot, top-down clock map, explicit `>2 shot` prop `@tags`, 180° reverse-angle room lock. |
| **Level 3: Cinema** *(Polish Last)* | Optics, light, composition, taste | Dead-center passport framing, generic neon/cyberpunk purple-teal slop, flat omnidirectional lighting, dead static hair, lifeless entrances, mismatched color grades across clips. | 3/4 angles, foreground/midground/background depth, motivated single key light, natural skin pores, dialogue starting mid-motion, **1 uniform Film LUT** across the final edit. |
