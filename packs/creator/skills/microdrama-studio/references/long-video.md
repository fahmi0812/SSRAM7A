# Long-video assembly

Lock one character sheet first: near-frontal face, simple outfit and background, style fixed once.

Split into ~10 s segments. One scene and one action chain each. End on a stable tail frame.

Prompt formula: consistency statement + scene + action chain (3-4 verbs + ending pose) + camera + style/light + sound + negatives (no text, subtitles, watermark, outfit change, scene change). Describe state change.

Generate one segment at a time. Check face, hands/action, style, ending. Reuse the approved previous segment as an extra reference.

Reorder after generation along time, space, and emotion. Then make 4-5 s transition clips: first frame matches previous tail, last frame matches next head, both clips as reference. Fallback: group nearby spaces, or show time passing with light.

Segments keep light ambience only. One BGM across all, 2 s fade-in, 3 s fade-out. Assemble with 0.3-0.5 s crossfade. Unify resolution, fps, and aspect. Repair only the bad segment.

Minimum viable: 1 sheet, 3x10 s, 2 transitions. Plan all prompts first.

## Sources

- https://x.com/GaryLee1314/status/2133484738983944692
- quoted method: https://x.com/GaryLee1314/status/2133473158682366271
- segment split at cuts: https://x.com/lucky46017/status/2138542976951566524
