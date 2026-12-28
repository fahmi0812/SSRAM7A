# Camera and prompt vault

Copy-ready tables from the Higgsfield Academy shot-size, prompting, and anti-slop notes. Use with `ssram drama lint` gates `PROMPT-01`, `OPTICS-01..04`, and `LOC-01`.

## Shot size and angle cheat sheet

| Code | Name | Use |
| :--- | :--- | :--- |
| EWS | Extreme wide | Geography, isolation, the room as antagonist |
| WS | Wide shot | Full body + location; keep a three-quarter angle |
| MS | Medium shot | Waist-up coverage, wardrobe readable |
| MCU | Medium close-up | Chest-up dialogue; default solo coverage |
| CU | Close-up | Face and eyes; solo_closeup floor |
| ECU | Extreme close-up | Eyes, jewelry, a clause on paper |

| Angle | Use |
| :--- | :--- |
| Three-quarter | Default for depth. Avoid flat head-on walls. |
| Eye-level | Dialogue default. Horizon sits on the eyes. |
| Low | Power, threat, architecture looming |
| High | Vulnerability, surveillance, isolation |
| Long lens | Compress space; 85mm portrait, shallow DOF |
| Dutch | Unease only. Keep a readable horizon; do not split it. |
| OTS / over-the-shoulder | Two-character geography without a third face |

Line-1 of every shot prompt: `Size + Angle + Lens`, e.g. `50mm MCU, three-quarter, eye-level`.

## Camera movements

Change **1 variable at a time**. Compare dolly vs zoom before you generate.

| Move | What changes | Notes |
| :--- | :--- | :--- |
| Static | Nothing | Locked tripod. Default for reaction CUs. |
| Dolly-in | Camera body moves closer | Perspective shifts. Prefer this over a zoom. |
| Handheld drift | Micro-breathe only | Subtle, never a second axis |
| Whip pan | Fast yaw | One axis; ease in and settle |
| Roll | Horizon rotation | Rare. Do not combine with pan or dolly. |

OPTICS-04 still allows only one axis per Omni clip: locked tripod, straight dolly-in, gentle pan, or subtle handheld micro-breathe. No 360 orbit, swooping drone, free 3D camera, constant speed, or linear pan.

Dolly vs zoom: a dolly changes perspective and background scale; a zoom only magnifies. If the prompt says both, pick one.

## Scene prompt template

From Academy `shot-sizes-and-prompting` scene block. Bind elements first.

```
@character_1  Elara — black silk column gown, gold ear cuff. 3-panel dark-gray sheet, neck-crop full-body, 10s Video/Voice ID.
@character_2  Julian — midnight tuxedo, loosened black tie.
@prop_1       crystal champagne flute — owner: Vivienne. Hold by the stem, bowl upright. Recurs in s03/s06/s10; locked still required.
@location_1   hotel ballroom — three-quarter, chandelier key from upper-left, champagne service table as anchor, 180 reverse locked.

[0.0-3.0s] 50mm WS, three-quarter, eye-level. Elara pauses at the threshold. Continuity: gown + ear cuff. Sound: room tone hold.
[3.0-8.0s] 50mm MCU, eye-level. Elara hears the clause. emotional_subtext: hides the sting of being named a clause, not a guest. Sound: hold, no music swell yet.
[8.0-16.0s] 50mm MS, three-quarter. Vivienne lifts @prop_1, smile too precise. Continuity: flute stays in her right hand.
```

Rules:

- Restate character, wardrobe, lens, light, and location in every clip. Do not rely on the previous shot.
- Direct faces with what just happened and what the character is hiding. Never write furrowed brow, left lip twitch, eyebrow twitch, mouth corners up, nostrils flare, widen eyes, or clenched eyelids.
- Hold continuity and room tone across the cut. Name the owner and orientation of every recurring prop.

## Prompt repair request template

Paste this after a failed 480p draft. Ask for a full rewrite, not a patch note.

```
Tested prompt:
<paste the exact prompt that ran>

What went wrong:
<integrity / logic / cinema — pick the lowest broken level first>

What I want instead:
<one concrete correction: size, angle, lens, light, eyeline, prop hand, or subtext>

Return:
1. The full revised prompt, ready to paste.
2. A change list of every token you added, removed, or reordered.
```

Repair bottom-up: Integrity (physics/morphing) -> Logic (continuity/injuries/eyelines/props) -> Cinema (acting/framing/lighting/lens).

## 6 image slop tells

| Tell | What you see | Replace with |
| :--- | :--- | :--- |
| Flat fill | No motivated key; light from all sides | One chandelier/window/lamp key + matching shadow vector |
| Waxy / plasticky skin | Poreless, doll-like faces | Soul Cinema / Seedream 5.5 natural skin pores |
| Oversharpening | Crunchy edges, haloed hair | Natural acutance, no oversharpened pass |
| Mush | Melted jewelry, unreadable fabric, smeared hands | Lock wardrobe anchors and prop stills |
| Deep focus | Everything sharp, postcard background | f/1.8–f/2.8 shallow DOF |
| CG / game look | Plastic speculars, neon cyberpunk default | Motivated practicals, one film LUT in post |

`ssram drama lint` fail-closes `PROMPT-01` on: `flat fill`, `waxy skin`, `plasticky skin`, `oversharpened`, `deep focus`, `cyberpunk neon`, `neon cyberpunk`.

## Model and credit matrix

Name the cost class before any paid job: `Gratis Lokal` | `Gratis Kuota Harian/Promo` | `Gratis Kuota Harian/Promo (Browser)` | `Kredit API`.

| Model | Job | Notes |
| :--- | :--- | :--- |
| Soul Cinema | Photoreal stills, skin, cinema lighting | Prefer for character sheets and location 4-checks |
| Seedream 5.5 | Natural pores, product + face stills | Pair with locked refs; do not redesign the product |
| HappyWAN | Fast draft motion | 480p draft takes only |
| Seedance 2.5 | Dialogue / performance clips | Keep max 2 faces; Line-1 camera |
| Kling 4.5 | Hero motion, fabric, camera weight | One axis, slow-in/slow-out |
| Meta Muse Video 2 | Alternate video draft | Same anti-slop optics |
| MAGI-2 | Stylized or coverage experiments | Do not mix into a locked photoreal episode without a new sheet |
| Seed Audio 1.5 | Dialogue / VO / room tone | Real audio required before `ssram render` |
| Google Vids Omni | `@studiozxz` clip path | Bahan: max 6 refs, 9:16, 10s. Never Buat gambar for face lock. |

Draft at 480p. Upscale to 1080p/4K only after Integrity, Logic, and Cinema pass.
