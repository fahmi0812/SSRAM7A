"""Per-panel image prompts for the bot. Does not call any image API."""
from typing import Any, Dict, List

STYLE_PROMPT = {
    "color": "full color comic panel, clean shapes, readable staging, no text, no letters, no speech balloons, no captions",
    "bw_line": "black and white comic line art, clean ink lines, no gray wash, no screentone, no text, no speech balloons",
    "manga_tone": "black and white manga panel, ink line art, leave flat gray areas for screentone, no text, no speech balloons",
}


def character_clause(library: Dict[str, Dict[str, Any]], ids: List[str]) -> str:
    bits = []
    for cid in ids:
        ch = library[cid]
        ref = f", reference sheet {ch['ref']}" if ch.get("ref") else ""
        pal = f", palette {ch['palette']}" if ch.get("palette") else ""
        bits.append(f"{ch['name']}: {ch['look']}{pal}{ref}")
    return "; ".join(bits)


def panel_prompt(project: Dict[str, Any], panel: Dict[str, Any], style: str) -> str:
    chars = [str(c) for c in (panel.get("characters") or [])]
    scene = str(panel.get("scene_prompt") or panel.get("scene") or "comic panel")
    camera = str(panel.get("camera") or "medium shot")
    leave = "leave clear empty space in the upper third for lettering"
    style_bit = STYLE_PROMPT[style]
    who = character_clause(project["library"], chars) if chars else "no named character"
    return (
        f"{style_bit}. {camera}. Scene: {scene}. Characters: {who}. {leave}. "
        "Keep faces unobstructed. Consistent character design across panels."
    )


def build_prompt_pack(project: Dict[str, Any], style: str = "") -> Dict[str, Any]:
    style = style or project["render_style"]
    panels = []
    for pid in project["panel_order"]:
        panel = project["panels"][pid]
        panels.append(
            {
                "id": pid,
                "art": panel.get("art"),
                "characters": panel.get("characters") or [],
                "prompt": panel_prompt(project, panel, style),
                "negative": "text, letters, speech balloons, captions, watermark, logo, extra fingers",
            }
        )
    refs = []
    for cid, ch in project["library"].items():
        refs.append(
            {
                "id": cid,
                "ref": ch.get("ref"),
                "prompt": (
                    f"character reference sheet of {ch['name']}: {ch['look']}. "
                    "front view, neutral pose, plain background, no text, no speech balloons"
                ),
            }
        )
    return {
        "title": project["title"],
        "style": style,
        "note": "Generate these images with the bot image tool. Do not bake lettering into the art.",
        "character_refs": refs,
        "panels": panels,
    }
