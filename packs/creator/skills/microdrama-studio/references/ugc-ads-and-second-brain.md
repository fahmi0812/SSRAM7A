# UGC ads and second brain

Copy-ready workflows from Academy product-image, second-brain, and state-of-AI-video notes. Use these when a microdrama beat has to carry a product, or when `@studiozxz` needs a Drama Ad.

## 4-part brief framework

Write the brief before any generation. Ask before generating.

```
I AM:     <who is speaking / which locked character sheet>
I NEED:   <the job of this clip: hook, proof, demo, cliffhanger>
DO:       <the visible action that must match the spoken line>
FORMAT:   <9:16 or 16:9, duration, platform, subtitle mode>
```

**Ask before generating:** the LLM pre-production pass must ask for missing product photos, owner/orientation, location 4-check, and disclosure before it writes prompts or spends quota.

## Product reference integrity rule

Removing a background is not permission to redesign the product.

After every still or clip, verify against the original photo:

- Outline and silhouette
- Bridge, hinge, or structural join
- Logos and wordmarks
- Lens, glass, metal, and material reflections

If any of those drifted, reject the take. Do not "fix" a logo with a new generation that invents a cleaner mark.

## 2-photo selfie UGC and Drama Ads recipe

Inputs:

1. Real product photo (locked outline, logo, materials).
2. Locked creator sheet (3-panel, neck-crop full-body, 10s Video/Voice ID).

Steps:

1. Write a casual spoken action whose hand and product motion are visible in frame.
2. Keep the product in the same hand, same orientation, same scale as the reference photo.
3. Script like a person talking, then match the mouth and the hand to that line.
4. For `@studiozxz` monetization, use **Drama Ads**: open on a sinetron / microdrama hook, then place the product as an organic beat inside the scene. Do not cut to a hard sell before the hook lands.
5. Run `ssram drama lint` on the episode manifest. Product props that appear in more than 2 shots need `props[]` with `ref_image` and `owner`.

Drama Ad spine:

- Hook: the relationship or status threat (0-3s).
- Context: why this room, this clause, this product is in play.
- Escalation: the product is used, noticed, or withheld.
- Cliffhanger: the next episode still owes an answer.
- Music dead-stop on the reaction that sells the turn, not on a logo sting.

## 4-framing luxury campaign pitch

Start from a 16:9 character sheet, then shoot vertical 9:16 campaign stills across four framings:

| Framing | Shot | Job |
| :--- | :--- | :--- |
| Hero Establishing | WS / EWS, three-quarter | Character + world; location 4-check visible |
| Product Macro | ECU / CU | Outline, logo, material reflections locked to the real photo |
| Lifestyle Medium | MS | Product in use; owner and hand orientation consistent |
| Reaction Close-Up | MCU / CU | Face + subtext; no facial-muscle micromanagement |

Keep one motivated key, shallow DOF, and the same wardrobe anchor across all four. Do not invent a fifth "beauty" grade that changes skin or product color.

## Second-brain pre-production loop

1. Capture the brief (`I AM / I NEED / DO / FORMAT`).
2. Ask the missing questions. Do not generate on a guess.
3. Lock assets: location 4-check, character sheet, recurring props.
4. Write Line-1 shot prompts and the 4-part drama arc.
5. Draft 480p, repair with the prompt-repair template, then post: SFX -> music with dead-stop -> 1 film LUT -> selective upscale.
6. Disclose photoreal AI (`ai_disclosure_required: true` + Instagram AI Info).
