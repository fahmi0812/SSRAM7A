# Playbook 04 — Anime, Stylized Animation & Manga Workflows
> **Synthesized from:** Higgsfield Master KB (`06-anime-animation-manga.txt`) — including *How To Make Insane AI Anime Using Kling 4.5 (ITOKIRI Breakdown)*, *Below The Surface Scene Breakdown*, *How To Animate a Short Film with Blender + Higgsfield (Passport Rush)*, *Viral AI Animation Using Claude (FREE Skill)*, *Higgsfield Anime Studio*, *Sora 2 Sketch-to-Video*, *MAGI-2 Cartoons*, and *Higgsfield Mangaka*.

---

## 1. AI Anime Production with Kling 4.5 (*ITOKIRI* Full Breakdown)
AI anime has crossed **2B+ views** across social feeds. Higgsfield's flagship anime short *ITOKIRI* was built inside **one ChatGPT chat + Higgsfield MCP + Kling 4.5**:
- **Cost & Hit Rate:** Full short film cost **4,282 credits total**, with a **~70% usable take rate** (7 out of 10 generations usable).
- **Start Frame + End Frame Lock (Key Action Control):** For fast anime action (e.g., needle striking a shoulder, sword slashes, dynamic poses), supply **both a Start Frame and an End Frame**. Kling 4.5 interpolates dynamic camera angles while landing on the **exact head angle, hand position, and pose** of your End Frame.
- **Asset Reuse Economy:** Once core character sheets are locked, new scenes only require **1–2 new environment/prop assets** (e.g., barn interior + close-up lantern) while reusing the exact same locked family characters from Scene 1.
- **Silent Emotional Acting:** Kling 4.5 handles subtle anime micro-acting (looking up at falling paper petals, a slow bow) without needing dialogue on every shot.
- **Up to 6 References (Kling 4.5) & Anime Studio:** For rapid character-in-any-universe anime clips, use **Higgsfield Anime Studio**: upload photo -> pick character & personality -> choose style, speed, color, scene -> generate.

---

## 2. Stylized Anti-Generic Animation (*Below The Surface* Pipeline)
To escape generic glossy "AI animation" and preserve genuine artistic craft, Higgsfield Animation uses a **5-stage Hybrid Craft Pipeline**:
1. **Base Concept Generation:** Generate initial character & environment art in **Soul 2.0**.
2. **Human Paint-Over Pass:** Artists **paint over the AI stills by hand** (refining cave silhouettes, lighting darkness, character proportions, and brushwork) so the film has an unmistakable handmade art direction.
3. **Video Reference Lock:** Create short **Seedance 2.5 video references** for main characters and mechs before shooting story scenes.
4. **480p Draft Pacing + Acting Iteration:** Build the entire dialogue/action sequence in **480p draft first** (massive credit savings), feeding Claude the script + **acting subtext notes** (*"Jennie is nervous and keeps explaining herself; Emily is tired but needs her sister to listen"*). Test voices and hit **Recreate** to nail emotional delivery.
5. **Selective 1080p Final Render:** Render ONLY the final approved timeline shots in **1080p** and assemble.

---

## 3. Blender + Higgsfield Hybrid 3D/2D Workflow (*Passport Rush* — 18 Scenes in 3 Days)
For fast-paced action-comedy animation where pure text prompts fail on complex camera choreography:
1. **Prompt -> Hand Edit / Seedream 5.0 Pro:** Generate initial designs, then use **Seedream 5.0 Pro** for surgical angle/interior edits (e.g., attaching the main car exterior design to generate a matching backseat interior).
2. **3D Grey-Box Previs in Blender:** Block all camera moves, vehicle speed, and character trajectories in Blender first, then pass the previs into Higgsfield AI video generation.
3. **Smart Prop Budgeting (Recurring-Only Rule):** **Do NOT build prop sheets for everything.** Only build locked prop sheets for objects that reappear across multiple shots (e.g., 3 recurring highway trucks). Brief background vehicles/props stay loose watercolor/painterly to save days of work.

---

## 4. Stylized Cartoons, Sketch-to-Video & Code-Driven 2D-in-3D
- **2-Picture Cartoon Gags (MAGI-2):** Feed just **2 pictures** (character + prop/fruit). MAGI-2 nails authentic **hand-animated "snap-and-hold" cartoon timing** (snapping between poses and holding for comedic beats rather than floaty AI morphing, including classic squash-and-stretch gags like coiled necks and popping eyes).
- **Sketch-to-Video Storyboards (Sora 2):** Turn hand-drawn kid/artist pencil sketches into a unified storyboard and animate directly into a stylized short film.
- **Flat 2D Characters in 3D Worlds (Claude FREE Skill — No 3D Software Needed):**
  - Generate 3D environment assets in Higgsfield, then let **Claude animate characters & camera via code**.
  - **Crucial Style-Rule Prompting:** Never just say *"stickmen in 3D world."* Write explicit visual laws: *"Characters stay flat 2D and always face the camera; everything else is real 3D; real 3D light, shadows, and depth-of-field blur hit the 2D characters."*
  - **Channel Launch Rule:** Judge a new animated Shorts channel by **10 videos, not 1**, and cross-post every finished video across **YouTube Shorts, TikTok, Instagram Reels, and Facebook**.
- **Manga Production (Higgsfield Mangaka):** Turn a single story concept into a multi-panel manga sequence with speech bubbles, dramatic speedlines, and action pacing ready for voice-comic/motion-manga adaptation.

---

## 5. Open-Source Indie 3D & Film Companion Stack (License-Checked)
When a 3D or hybrid animated film needs capabilities beyond standard AI video clips, pick verified open-source tools by pipeline stage. Keep copyleft tools (`GPL`/`AGPL`) as external CLI/Blender apps — never vendor copyleft code into MIT/commercial SSRAM7A packages.

| Film Stage | Open-Source Tool | Verified License | Role in SSRAM7A Workflow |
| :--- | :--- | :--- | :--- |
| **3D Scene & Modeling** | `ahujasid/blender-mcp` (`rust-blender-mcp` pinned in `registry/mcp_manifest.json`) | GPL-3.0 / MIT (Rust MCP) | Agent-driven Blender scene blockout, grey-box previs, lighting, and renders. |
| **Scene Interchange** | `PixarAnimationStudios/OpenUSD` | Modified Apache-2.0 (`NOASSERTION` on GH) | Multi-tool scene assembly and lookdev interchange. |
| **Procedural Sets** | `princeton-vl/infinigen` | BSD-3-Clause | Procedural 3D environments and indoor/outdoor backgrounds. |
| **Real-World Locations** | `domlysz/BlenderGIS` | GPL-3.0 | Real terrain/city blockout for aerials and location establishing shots. |
| **Camera / Depth Est.** | `microsoft/MoGe` | MIT (verify repo LICENSE) | Monocular geometry/depth estimation for matching reference camera angles. |
| **Handheld Camera** | `EatTheFuture/camera_shakify` | GPL (Blender add-on) | Authentic physical handheld camera shake inside Blender previs. |
| **Base Humans** | `makehumancommunity/mpfb2` | AGPL-3.0 / CC0 assets | Parametric human mannequins/base meshes for grey-box or white-mannequin motion refs. |
| **Markerless Mocap** | `freemocap/freemocap` | AGPL-3.0 | Multi-camera free motion capture driving Blender white-mannequin refs. |
| **Video-to-Foley Audio** | `hkchengrex/MMAudio` | MIT | Synchronized foley/SFX synthesis directly from rendered picture (footsteps, cloth, impacts). |
| **Code-Driven Edit** | `heygen-com/hyperframes` | Apache-2.0 | HTML/code-driven compositing and MP4 rendering (`workers/html-motion/` companion). |
