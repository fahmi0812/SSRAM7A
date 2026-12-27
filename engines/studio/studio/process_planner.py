"""Layer 2 living film continuity planner and process-grammar expander (stdlib + contracts only)."""
import copy
import json
import math
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Pattern, Sequence, Set, Tuple

from studio.contracts import CameraSpec

PROCESS_MODES: Tuple[str, ...] = ("off", "compact_process", "full_process")
DEFAULT_PROCESS_MODE: str = "compact_process"
PROCESS_PHASE_SEQUENCE: Tuple[str, ...] = ("setup", "travel_or_process", "action", "reaction")
CAMERA_CONTINUITY_KEYS: Tuple[str, ...] = (
    "process_phase",
    "transition_from_prev",
    "start_state",
    "action_delta",
    "end_state",
    "state_wear",
    "heading_dir",
    "screen_pos",
    "spatial_anchor",
    "cut_marker",
    "grammar_id",
    "bridge_for",
    "origin_scene_id",
    "location_id",
    "zone",
)

STATE_WEAR_LEVELS: Tuple[str, ...] = (
    "clean",
    "dusty",
    "windblown_sweaty",
    "scuffed_damaged",
    "exhausted_torn",
)
VALID_CUT_MARKERS: Tuple[str, ...] = (
    "time_skip",
    "hard_cut_wipe",
    "flashback",
    "establishing_cut",
    "pivot_turn",
)
ZONE_SEQUENCE: Tuple[str, ...] = (
    "interior",
    "threshold",
    "corridor",
    "exterior",
    "approach",
    "destination",
)
TRAVEL_GRAMMARS: Tuple[str, ...] = ("leave_room", "enter_room", "journey_travel")
ACTION_GRAMMARS: Tuple[str, ...] = (
    "battle_exchange",
    "chase_pursuit",
    "craft_or_transform",
    "dialogue_walk_talk",
    "outfit_or_scene_wipe",
)
ALL_GRAMMAR_IDS: Tuple[str, ...] = TRAVEL_GRAMMARS + ACTION_GRAMMARS

LOCATION_GROUPS: Tuple[Tuple[str, Pattern[str]], ...] = (
    ("guild_town", re.compile(r"\b(?:guild|town|village|desa|kota|tavern|kedai)\b", re.IGNORECASE)),
    ("dungeon_cave", re.compile(r"\b(?:dungeon|cave|gua|labyrinth|labirin|ruin|reruntuhan|crypt)\b", re.IGNORECASE)),
    ("home_room", re.compile(r"\b(?:home|house|room|bedroom|kitchen|rumah|kamar|dapur|apartemen|apartment)\b", re.IGNORECASE)),
    ("street_market", re.compile(r"\b(?:street|market|alley|pasar|jalan\s+raya|gang|plaza|alun-alun)\b", re.IGNORECASE)),
    ("palace_castle", re.compile(r"\b(?:palace|castle|throne|istana|kastil|benteng|fortress)\b", re.IGNORECASE)),
    ("forest_wild", re.compile(r"\b(?:forest|jungle|woods|hutan|rimba|swamp|rawa|valley|lembah)\b", re.IGNORECASE)),
    ("arena_battle", re.compile(r"\b(?:arena|stadium|colosseum|battlefield|medan\s+perang|ring)\b", re.IGNORECASE)),
    ("office_school", re.compile(r"\b(?:office|school|classroom|campus|kantor|sekolah|kelas|kampus)\b", re.IGNORECASE)),
    ("beach_sea", re.compile(r"\b(?:beach|ocean|sea|harbor|port|pantai|laut|pelabuhan|dermaga)\b", re.IGNORECASE)),
    ("rooftop_sky", re.compile(r"\b(?:rooftop|sky|cliff|mountain|atap|langit|tebing|gunung|puncak)\b", re.IGNORECASE)),
)
ZONE_PATTERNS: Tuple[Tuple[str, Pattern[str]], ...] = (
    ("threshold", re.compile(r"\b(?:pintu|door|doorway|ambang|threshold|gate|gerbang|entrance)\b", re.IGNORECASE)),
    ("corridor", re.compile(r"\b(?:lorong|koridor|corridor|hallway|path|jalur|passage)\b", re.IGNORECASE)),
    ("exterior", re.compile(r"\b(?:luar|exterior|outside|jalan|street|outdoor)\b", re.IGNORECASE)),
    ("approach", re.compile(r"\b(?:mendekat|approach|menuju|toward)\b", re.IGNORECASE)),
    ("interior", re.compile(r"\b(?:dalam|interior|inside|ruang|room|aula|hall)\b", re.IGNORECASE)),
)

TRAVEL_PROCESS_RE: Pattern[str] = re.compile(
    r"\b(?:pergi|jalan|berjalan|berangkat|menuju|melangkah|lari|berlari|masuk|memasuki|"
    r"keluar|tiba|sampai|naik|turun|melewati|menyusuri|mengikuti|membuka\s+pintu|gerbang|"
    r"lorong|perjalanan|walk|walks|walking|run|running|travel|approach|enter|entering|"
    r"leave|leaving|arrive|step\s+into|cross|climb|descend|open\s+the\s+door|corridor|"
    r"hallway|path|journey|transisi)\b",
    re.IGNORECASE,
)
PROCESS_ACTION_CUE_RE: Pattern[str] = re.compile(
    r"\b(?:serang|serangan|pukul|tebas|lompat|hindar|dorong|tarik|buka|meledak|tembak|"
    r"kejar|melompat|strike|attack|slash|jump|dodge|push|pull|clash|charge|sprint|"
    r"explode|burst|trigger|shift|spike|lonjakan|pemicu)\b",
    re.IGNORECASE,
)
PROCESS_REACTION_CUE_RE: Pattern[str] = re.compile(
    r"\b(?:reaksi|terkejut|kaget|terdiam|menatap|napas|lega|paham|sadar|dampak|hasil|"
    r"react|reaction|shock|pause|stare|breathe|relief|realize|aftermath|payoff|takeaway|"
    r"result|response|respons|tindak)\b",
    re.IGNORECASE,
)
COMBAT_CONTEXT_RE: Pattern[str] = re.compile(
    r"\b(?:serang|serangan|bertarung|tarung|lawan|melawan|duel|tebas|pukul|bentur|"
    r"pertarungan|pertempuran|battle|fight|combat|clash|slash|strike|attack|boss|enemy|musuh)\b",
    re.IGNORECASE,
)
COMBAT_OUTCOME_RE: Pattern[str] = re.compile(
    r"\b(?:menang|kalah|tumbang|terkapar|selesai|usai|defeat|defeated|victory|win|lost|"
    r"knocked\s+out|falls|collapses|aftermath)\b",
    re.IGNORECASE,
)
COMBAT_CHOREOGRAPHY_RE: Pattern[str] = re.compile(
    r"\b(?:kuda-kuda|ancang|telegraph|footwork|mendekat|approach|bentrok|clash|"
    r"reposition|geser|mundur|recoil|terpental|impact|tukar\s+pukulan|exchange)\b",
    re.IGNORECASE,
)
REPAIR_RESET_RE: Pattern[str] = re.compile(
    r"\b(?:mandi|ganti\s+baju|istirahat\s+total|perbaiki|pulih|sembuh|besok\s+pagi|"
    r"keesokan|repair|healed|restored|cleaned|changed\s+clothes|washed|next\s+morning|new\s+day)\b",
    re.IGNORECASE,
)
NARRATIVE_ACTION_HINT_RE: Pattern[str] = re.compile(
    r"\b(?:guild|dungeon|gua|bertarung|tarung|battle|fight|combat|chase|kejar|"
    r"cerita|story|komik|manhwa|keluar|meninggalkan|masuk|memasuki|menuju|"
    r"perjalanan|lorong|serang|lawan|melawan|duel|slime)\b",
    re.IGNORECASE,
)
CANNED_NARRATION_RE: Pattern[str] = re.compile(
    r"(?:merapikan barang dan menarik napas|gather(?:s|ed)? (?:their|his|her) gear and take(?:s)? a breath|"
    r"langkah kakinya melintasi lantai|menempuh perjalanan panjang|"
    r"setiap bagian disusun teliti|sambil terus berjalan santai|"
    r"they gather their gear and take a breath)",
    re.IGNORECASE,
)
STATIC_STAND_RE: Pattern[str] = re.compile(
    r"\b(?:berdiri diam|berdiri di tempat|standing still|stands still|static stand|"
    r"tetap berdiri|motionless|tidak bergerak)\b",
    re.IGNORECASE,
)

_CLAUSE_SPLIT_RE: Pattern[str] = re.compile(
    r"(?:\s*,\s*(?:(?:lalu|kemudian|then|and\s+then)\s+)?|\s*->\s*|\s*;\s*|\s+after\s+that\s+)",
    re.IGNORECASE,
)
_DIGIT_RE: Pattern[str] = re.compile(r"\d+")
_DEFAULT_ASSETS_DIR: Path = Path(__file__).resolve().parent.parent / "assets"
_CEL_FRAMES_PER_SHOT: Dict[str, int] = {
    "limited_anime": 4,
    "cel_classic": 8,
    "tv_on_2s": 12,
}
_DEFAULT_SPATIAL_ANCHORS: Dict[str, Dict[str, int]] = {
    "wide": {"head_top_pct": 22, "eyes_pct": 28, "subject_width_pct": 28},
    "medium": {"head_top_pct": 14, "eyes_pct": 24, "subject_width_pct": 48},
    "close_up": {"head_top_pct": 10, "eyes_pct": 30, "subject_width_pct": 68},
}


def _strip_digits(text: str) -> str:
    return re.sub(r"\s{2,}", " ", _DIGIT_RE.sub("", str(text or ""))).strip()


def load_process_grammars(assets_dir: Optional[Path] = None) -> Dict[str, Any]:
    """Load process_grammars.json from assets directory."""
    base = Path(assets_dir) if assets_dir is not None else _DEFAULT_ASSETS_DIR
    path = base / "process_grammars.json"
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError("process_grammars.json root must be a JSON object")
    return data


def resolve_process_mode(
    requested: Optional[str],
    topic: str = "",
    scenes: Optional[Sequence[Dict[str, Any]]] = None,
) -> str:
    """Resolve process_mode; None/blank uses compact_process, or full_process for narrative/action."""
    raw = str(requested).strip().lower() if requested is not None else ""
    if raw in PROCESS_MODES:
        return raw
    if raw:
        raise ValueError(f"Invalid process_mode {requested!r}; expected one of {PROCESS_MODES}")
    corpus = str(topic or "")
    if scenes:
        corpus = f"{corpus} " + " ".join(_scene_text(sc) for sc in scenes if isinstance(sc, dict))
    if NARRATIVE_ACTION_HINT_RE.search(corpus):
        return "full_process"
    clauses = split_story_clauses(corpus)
    if len(clauses) >= 2 and (TRAVEL_PROCESS_RE.search(corpus) or COMBAT_CONTEXT_RE.search(corpus)):
        return "full_process"
    return DEFAULT_PROCESS_MODE


def detect_location_groups(text: str) -> Set[str]:
    """Return canonical location group identifiers matched inside text."""
    sample = str(text or "")
    return {name for name, pat in LOCATION_GROUPS if pat.search(sample)}


def infer_zone(text: str, phase: str = "") -> str:
    """Infer a coarse spatial zone from scene text and process phase."""
    sample = str(text or "")
    for name, pat in ZONE_PATTERNS:
        if pat.search(sample):
            return name
    _ = phase
    return "interior"


def infer_location_state(scene: Dict[str, Any]) -> Dict[str, str]:
    """Return explicit or inferred location_id and zone for a scene."""
    cam = scene.get("camera") if isinstance(scene.get("camera"), dict) else {}
    text = _scene_text(scene)
    explicit_id = str(scene.get("location_id") or cam.get("location_id") or "").strip().lower()
    explicit_zone = str(scene.get("zone") or cam.get("zone") or "").strip().lower()
    locs = sorted(detect_location_groups(text))
    location_id = explicit_id or (locs[0] if locs else "")
    phase = str(cam.get("process_phase") or "").strip().lower()
    zone = explicit_zone if explicit_zone in ZONE_SEQUENCE else infer_zone(text, phase)
    return {"location_id": location_id, "zone": zone}


def infer_process_phase(index: int, total: int, text: str) -> str:
    """Infer continuity process phase for a scene index and combined narration/visual text."""
    if total <= 1:
        return "setup"
    if index == 0:
        return "setup"
    if index == total - 1:
        return "reaction"
    sample = str(text or "")
    if TRAVEL_PROCESS_RE.search(sample):
        return "travel_or_process"
    if PROCESS_REACTION_CUE_RE.search(sample):
        return "reaction"
    if PROCESS_ACTION_CUE_RE.search(sample):
        return "action"
    if total >= 4 and index in (1, 2):
        return "travel_or_process"
    return PROCESS_PHASE_SEQUENCE[index % len(PROCESS_PHASE_SEQUENCE)]


def transition_cue_for_phase(index: int, phase: str) -> str:
    """Return concrete transition cue label from the previous scene for a given process phase."""
    if index == 0:
        return "establishing_open"
    mapping = {
        "setup": "establishing_open",
        "travel_or_process": "travel_bridge",
        "action": "continuous_action",
        "reaction": "reaction_follow_through",
    }
    return mapping.get(str(phase), "continuous_action")


def visual_motion_directive_for_phase(phase: str, action_hint: str = "") -> str:
    """Return concrete physical motion visual description for a scene phase."""
    hint = str(action_hint or "").strip() or "current beat"
    if phase == "travel_or_process":
        return (
            f"subject moving through threshold corridor toward next location for {hint}, "
            f"continuous stride and depth parallax transition, clean composition"
        )
    if phase == "action":
        return (
            f"anticipation leaning into peak motion on {hint}, "
            f"dynamic weight shift and clear focal trajectory, clean composition"
        )
    if phase == "reaction":
        return (
            f"follow-through settle and subtle expression shift after {hint}, "
            f"grounded eye-line pause and clear posture recovery, clean composition"
        )
    return (
        f"establishing framing on {hint}, "
        f"measured subject readiness and clear spatial anchor, clean composition"
    )


def split_story_clauses(topic: str, language: str = "id") -> List[str]:
    """Split a multi-beat story prompt into ordered clauses without dropping content."""
    _ = language
    raw = str(topic or "").strip()
    if not raw:
        return []
    parts = [chunk.strip(" ,;") for chunk in _CLAUSE_SPLIT_RE.split(raw) if chunk and chunk.strip(" ,;")]
    return parts if parts else [raw]


def _scene_text(scene: Dict[str, Any]) -> str:
    return f"{scene.get('narration') or ''} {scene.get('visual_prompt') or ''}".strip()


def _detect_cut_marker(scene: Dict[str, Any]) -> str:
    cam = scene.get("camera") if isinstance(scene.get("camera"), dict) else {}
    existing = str(cam.get("cut_marker") or "").strip().lower()
    if existing in VALID_CUT_MARKERS:
        return existing
    text = _scene_text(scene).lower()
    if any(tok in text for tok in ("kilas balik", "flashback", "dulu pernah", "years ago")):
        return "flashback"
    if any(tok in text for tok in ("keesokan", "esok hari", "time skip", "next day", "hours later")):
        return "time_skip"
    if any(tok in text for tok in ("hard cut", "wipe", "ganti baju", "ganti kostum", "outfit change")):
        return "hard_cut_wipe"
    if any(tok in text for tok in ("berbalik tajam", "menoleh cepat", "pivot turn", "spins around")):
        return "pivot_turn"
    return ""


def _infer_posture(text: str, phase: str) -> str:
    low = text.lower()
    if any(tok in low for tok in ("lari", "sprint", "run", "running", "kejar", "chase")):
        return "running"
    if any(tok in low for tok in ("duduk", "sit", "sitting", "beristirahat", "resting")):
        return "seated"
    if any(tok in low for tok in ("serang", "strike", "slash", "attack", "clash", "tebas", "pukul")):
        return "combat_stance"
    if any(tok in low for tok in ("jalan", "walk", "stride", "menuju", "melangkah", "masuk", "keluar")):
        return "walking"
    if phase == "action":
        return "leaning_forward"
    if phase == "reaction":
        return "settled_guard"
    return "standing_ready"


def _infer_prop(text: str, fallback: str) -> str:
    low = text.lower()
    for key, tokens in (
        ("sword", ("pedang", "sword", "blade", "katana")),
        ("staff", ("tongkat", "staff", "wand")),
        ("shield", ("perisai", "shield")),
        ("bag", ("tas", "ransel", "bag", "pack")),
        ("lantern", ("lentera", "lantern", "lamp", "obor", "torch")),
        ("scroll", ("gulungan", "scroll", "peta", "map", "buku", "book")),
        ("phone", ("ponsel", "hp", "phone", "laptop", "layar")),
    ):
        if any(tok in low for tok in tokens):
            return key
    return fallback or "none"


def detect_process_grammar(
    prev_scene: Optional[Dict[str, Any]],
    curr_scene: Dict[str, Any],
) -> Optional[str]:
    """Detect the best-matching process grammar ID for a scene transition."""
    curr_txt = _scene_text(curr_scene)
    curr_low = curr_txt.lower()
    curr_state = infer_location_state(curr_scene)
    prev_state = infer_location_state(prev_scene) if isinstance(prev_scene, dict) else {"location_id": "", "zone": ""}

    if prev_scene is not None:
        prev_id = prev_state["location_id"]
        curr_id = curr_state["location_id"]
        if prev_id and curr_id and prev_id != curr_id:
            if prev_id in ("home_room", "office_school", "palace_castle", "guild_town"):
                return "leave_room"
            if curr_id in ("dungeon_cave", "home_room", "palace_castle"):
                return "enter_room"
            return "journey_travel"
        if prev_state["zone"] and curr_state["zone"] and prev_state["zone"] != curr_state["zone"]:
            if curr_state["zone"] in ("threshold", "corridor", "approach"):
                return "journey_travel"

    if any(tok in curr_low for tok in ("kejar", "dikejar", "kabur", "melarikan", "chase", "pursuit", "escape", "flee")):
        return "chase_pursuit"
    if COMBAT_CONTEXT_RE.search(curr_txt):
        return "battle_exchange"
    if any(tok in curr_low for tok in ("ganti kostum", "ganti baju", "wipe", "hard cut", "outfit change")):
        return "outfit_or_scene_wipe"
    if any(tok in curr_low for tok in ("merakit", "racik", "craft", "forge", "transform", "rakit")):
        return "craft_or_transform"
    walk_talk = any(tok in curr_low for tok in ("walk and talk", "sambil berjalan", "berjalan sambil"))
    talk_cue = any(tok in curr_low for tok in ("obrol", "diskusi", "bicara", "talk", "discuss", "speak"))
    if walk_talk or (talk_cue and TRAVEL_PROCESS_RE.search(curr_txt)):
        return "dialogue_walk_talk"
    if any(tok in curr_low for tok in ("keluar", "meninggalkan", "leave", "exit", "depart")):
        return "leave_room"
    if any(tok in curr_low for tok in ("masuk", "memasuki", "enter", "step into")):
        return "enter_room"
    if TRAVEL_PROCESS_RE.search(curr_txt):
        return "journey_travel"
    return None


def has_combat_choreography(text: str) -> bool:
    """Return True when combat text already contains physical exchange beats."""
    sample = str(text or "")
    hits = COMBAT_CHOREOGRAPHY_RE.findall(sample)
    return len(hits) >= 2 or (
        bool(COMBAT_CHOREOGRAPHY_RE.search(sample)) and bool(TRAVEL_PROCESS_RE.search(sample))
    )


def build_state_triad(
    scene: Dict[str, Any],
    prev_end_state: Optional[Dict[str, str]],
    wear_level: str,
    heading_dir: str,
    screen_pos: str,
) -> Dict[str, Any]:
    """Build normalized start_state, action_delta, and end_state continuity triad."""
    text = _scene_text(scene)
    cam = scene.get("camera") if isinstance(scene.get("camera"), dict) else {}
    phase = str(cam.get("process_phase") or "setup").strip().lower()
    cut_marker = _detect_cut_marker(scene)
    loc_state = infer_location_state(scene)
    curr_loc = loc_state["location_id"]
    curr_zone = loc_state["zone"]

    if isinstance(prev_end_state, dict) and not cut_marker:
        start_state: Dict[str, str] = {
            "location": str(prev_end_state.get("location") or curr_loc or "unspecified").strip().lower(),
            "zone": str(prev_end_state.get("zone") or curr_zone or "interior").strip().lower(),
            "posture": str(prev_end_state.get("posture") or "standing_ready").strip().lower(),
            "prop": str(prev_end_state.get("prop") or "none").strip().lower(),
            "facing": str(prev_end_state.get("facing") or heading_dir).strip().lower(),
        }
    else:
        start_state = {
            "location": (curr_loc or "unspecified").strip().lower(),
            "zone": (curr_zone or "interior").strip().lower(),
            "posture": _infer_posture(text, phase).lower(),
            "prop": _infer_prop(text, "none").lower(),
            "facing": str(heading_dir or "l->r").strip().lower(),
        }

    end_loc = curr_loc if curr_loc else start_state["location"]
    end_zone = curr_zone if curr_zone else start_state.get("zone", "interior")
    end_posture = _infer_posture(text, phase)
    end_prop = _infer_prop(text, start_state["prop"])
    end_facing = str(heading_dir or start_state["facing"]).strip().lower()

    end_state: Dict[str, str] = {
        "location": str(end_loc).strip().lower(),
        "zone": str(end_zone).strip().lower(),
        "posture": str(end_posture).strip().lower(),
        "prop": str(end_prop).strip().lower(),
        "facing": end_facing,
    }

    deltas: List[str] = []
    if end_state["location"] != start_state["location"]:
        deltas.append(f"crosses from {start_state['location']} toward {end_state['location']}")
    if end_state.get("zone") != start_state.get("zone"):
        deltas.append(f"moves through {start_state.get('zone')} into {end_state.get('zone')}")
    if end_state["posture"] != start_state["posture"]:
        deltas.append(f"body shifts from {start_state['posture']} into {end_state['posture']}")
    if end_state["prop"] != start_state["prop"]:
        deltas.append(f"held object changes from {start_state['prop']} to {end_state['prop']}")
    if end_state["facing"] != start_state["facing"]:
        deltas.append("turns to the new facing while keeping the line of action")
    action_delta = "; ".join(deltas) if deltas else "holds the current physical pose with a small breath settle"

    return {
        "start_state": start_state,
        "action_delta": action_delta,
        "end_state": end_state,
        "state_wear": wear_level if wear_level in STATE_WEAR_LEVELS else STATE_WEAR_LEVELS[0],
        "heading_dir": str(heading_dir or "L->R"),
        "screen_pos": str(screen_pos or "center"),
        "location_id": end_state["location"],
        "zone": end_state["zone"],
    }


def estimate_line_boil_risk(total_image_calls: int) -> str:
    """Estimate line-boil / drift risk from total image generation calls."""
    calls = max(0, int(total_image_calls))
    if calls <= 16:
        return "low"
    if calls <= 40:
        return "medium"
    return "high"


def build_negative_prompt(
    mode: str = "cel_anime",
    extras: Optional[Sequence[str]] = None,
    assets_dir: Optional[Path] = None,
) -> str:
    """Compose a still-frame-only negative prompt string from process_grammars.json."""
    data = load_process_grammars(assets_dir=assets_dir)
    presets = data.get("negative_prompt_presets") or {}
    parts: List[str] = []
    core = str(presets.get("core_identity") or "").strip()
    if core:
        parts.append(core)
    mode_key = str(mode or "cel_anime").strip().lower()
    if mode_key in ("cel", "cel_anime", "anime", "limited_anime", "cel_classic", "tv_on_2s", "anime_sakuga"):
        cel = str(presets.get("cel_anime_clean") or "").strip()
        if cel:
            parts.append(cel)
    motion = str(presets.get("motion_continuity") or "").strip()
    if motion:
        parts.append(motion)
    if extras:
        for item in extras:
            tok = str(item or "").strip()
            if tok:
                parts.append(tok)

    seen: Set[str] = set()
    deduped: List[str] = []
    for chunk in parts:
        for raw_tok in chunk.split(","):
            tok = raw_tok.strip()
            low = tok.lower()
            if tok and low not in seen:
                seen.add(low)
                deduped.append(tok)
    return ", ".join(deduped)


def _compute_quote(
    total_shots: int,
    cel_preset: str,
    max_calls_per_wave: int,
) -> Dict[str, Any]:
    fps_key = str(cel_preset or "limited_anime").strip().lower()
    frames_per_shot = _CEL_FRAMES_PER_SHOT.get(fps_key, 4)
    wave_cap = max(1, min(4, int(max_calls_per_wave)))
    shots = max(0, int(total_shots))
    total_frames = shots * frames_per_shot
    total_image_calls = shots + (1 if shots > 0 else 0)
    total_waves = int(math.ceil(total_image_calls / float(wave_cap))) if total_image_calls > 0 else 0
    return {
        "total_shots": shots,
        "total_frames": total_frames,
        "total_waves": total_waves,
        "total_image_calls": total_image_calls,
        "line_boil_risk": estimate_line_boil_risk(total_image_calls),
    }


def _select_spatial_anchor(
    phase: str,
    anchors: Dict[str, Dict[str, int]],
) -> Dict[str, int]:
    if phase == "setup":
        key = "wide"
    elif phase == "reaction":
        key = "close_up"
    else:
        key = "medium"
    chosen = anchors.get(key) or _DEFAULT_SPATIAL_ANCHORS[key]
    return {
        "head_top_pct": int(chosen.get("head_top_pct", 14)),
        "eyes_pct": int(chosen.get("eyes_pct", 24)),
        "subject_width_pct": int(chosen.get("subject_width_pct", 48)),
    }


def _bridge_visual(beat: Dict[str, Any], phase: str, grammar_id: str) -> str:
    visual_action = _strip_digits(str(beat.get("visual_action") or ""))
    locomotion = _strip_digits(str(beat.get("locomotion") or ""))
    foley = _strip_digits(str(beat.get("foley") or ""))
    parts = [p for p in (visual_action, locomotion, f"ambient foley: {foley}" if foley else "") if p]
    return "; ".join(parts) if parts else visual_motion_directive_for_phase(phase, grammar_id)


def _build_bridge_scene(
    template: Dict[str, Any],
    beat: Dict[str, Any],
    language: str,
    grammar_id: str,
    bridge_for: str,
    transition_type: str,
) -> Dict[str, Any]:
    scene = copy.deepcopy(template)
    _ = language
    phase = str(beat.get("phase") or "travel_or_process").strip().lower()
    if phase not in PROCESS_PHASE_SEQUENCE:
        phase = "travel_or_process"
    scene["narration"] = ""
    scene["visual_prompt"] = _bridge_visual(beat, phase, grammar_id)
    scene["duration_sec"] = max(1.5, min(3.0, float(scene.get("duration_sec") or 2.2)))
    scene["caption_chunks"] = []
    cam_motion = str(beat.get("camera") or ("lateral_dolly" if phase == "travel_or_process" else "push_in_subtle"))
    cam = scene.get("camera") if isinstance(scene.get("camera"), dict) else CameraSpec(
        motion=cam_motion,
        zoom_start=1.0,
        zoom_end=1.05,
        pan_x_start=-0.02 if phase == "travel_or_process" else 0.0,
        pan_x_end=0.02 if phase == "travel_or_process" else 0.0,
        pan_y_start=0.0,
        pan_y_end=0.0,
        roll_deg=0.0,
    ).to_dict()
    cam["motion"] = cam_motion
    cam["process_phase"] = phase
    cam["transition_from_prev"] = transition_type
    cam["grammar_id"] = grammar_id
    cam["bridge_for"] = bridge_for
    cam["origin_scene_id"] = ""
    scene["camera"] = cam
    scene["card_headline"] = str(beat.get("step") or grammar_id)
    scene["card_subtext"] = str(beat.get("locomotion") or beat.get("visual_action") or "")[:64]
    return scene


def _next_wear_index(current_idx: int, text: str, cut_marker: str) -> int:
    if cut_marker == "flashback" or REPAIR_RESET_RE.search(text):
        return 0
    if COMBAT_CONTEXT_RE.search(text) or COMBAT_OUTCOME_RE.search(text):
        return min(len(STATE_WEAR_LEVELS) - 1, current_idx + 1)
    if TRAVEL_PROCESS_RE.search(text):
        return min(len(STATE_WEAR_LEVELS) - 1, max(current_idx, 1))
    return current_idx


def _annotate_continuity(
    scenes: List[Dict[str, Any]],
    anchors: Dict[str, Dict[str, int]],
) -> List[Dict[str, Any]]:
    prev_end_state: Optional[Dict[str, str]] = None
    wear_idx = 0
    heading_dir = "L->R"
    total = len(scenes)
    pos_cycle = ("left", "center", "right")

    for idx, scene in enumerate(scenes):
        scene["scene_id"] = f"S{idx + 1:02d}"
        cam = scene.get("camera") if isinstance(scene.get("camera"), dict) else {}
        text = _scene_text(scene)
        phase = str(cam.get("process_phase") or "").strip().lower()
        if phase not in PROCESS_PHASE_SEQUENCE:
            phase = infer_process_phase(idx, total, text)
        cut_marker = _detect_cut_marker(scene)
        if cut_marker in ("pivot_turn", "establishing_cut", "flashback", "time_skip", "hard_cut_wipe"):
            heading_dir = "R->L" if heading_dir == "L->R" and cut_marker == "pivot_turn" else "L->R"

        wear_idx = _next_wear_index(wear_idx, text, cut_marker)
        wear_level = STATE_WEAR_LEVELS[wear_idx]
        screen_pos = pos_cycle[idx % len(pos_cycle)] if phase == "travel_or_process" else "center"

        cam["process_phase"] = str(cam.get("process_phase") or phase)
        cam["transition_from_prev"] = str(cam.get("transition_from_prev") or transition_cue_for_phase(idx, phase))
        triad = build_state_triad(
            scene={**scene, "camera": cam},
            prev_end_state=prev_end_state,
            wear_level=wear_level,
            heading_dir=heading_dir,
            screen_pos=screen_pos,
        )
        cam["start_state"] = cam["start_state"] if isinstance(cam.get("start_state"), dict) and cam.get("start_state") else triad["start_state"]
        cam["action_delta"] = str(cam.get("action_delta") or triad["action_delta"])
        cam["end_state"] = cam["end_state"] if isinstance(cam.get("end_state"), dict) and cam.get("end_state") else triad["end_state"]
        cam["state_wear"] = str(cam.get("state_wear") or triad["state_wear"])
        cam["heading_dir"] = str(cam.get("heading_dir") or triad["heading_dir"])
        cam["screen_pos"] = str(cam.get("screen_pos") or triad["screen_pos"])
        cam["spatial_anchor"] = cam["spatial_anchor"] if isinstance(cam.get("spatial_anchor"), dict) and cam.get("spatial_anchor") else _select_spatial_anchor(phase, anchors)
        cam["cut_marker"] = str(cam.get("cut_marker") or cut_marker)
        cam["grammar_id"] = str(cam.get("grammar_id") or "")
        cam["bridge_for"] = str(cam.get("bridge_for") or "")
        cam["origin_scene_id"] = str(cam.get("origin_scene_id") or "")
        cam["location_id"] = str(cam.get("location_id") or triad["location_id"])
        cam["zone"] = str(cam.get("zone") or triad["zone"])
        scene["camera"] = cam
        prev_end_state = cam["end_state"] if isinstance(cam.get("end_state"), dict) else triad["end_state"]

    return scenes


def _grammar_beats(grammars: Dict[str, Any], grammar_id: str, beat_key: str) -> List[Dict[str, Any]]:
    grammar = grammars.get(grammar_id) or {}
    beats = grammar.get(beat_key) or []
    if not isinstance(beats, list):
        return []
    return [b for b in beats if isinstance(b, dict)]


def _append_grammar_bridges(
    expanded: List[Dict[str, Any]],
    template: Dict[str, Any],
    beats: Sequence[Dict[str, Any]],
    language: str,
    grammar_id: str,
    bridge_for: str,
    transition_type: str,
) -> int:
    inserted = 0
    for beat in beats:
        expanded.append(
            _build_bridge_scene(
                template=template,
                beat=beat,
                language=language,
                grammar_id=grammar_id,
                bridge_for=bridge_for,
                transition_type=transition_type,
            )
        )
        inserted += 1
    return inserted


def expand_process_beats(
    scenes: Sequence[Dict[str, Any]],
    mode: str = "full_process",
    language: str = "id",
    cel_preset: str = "limited_anime",
    max_calls_per_wave: int = 4,
    assets_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Expand sparse scene sequences with continuity process bridges and state triads."""
    norm_mode = str(mode or "full_process").strip().lower()
    if norm_mode not in PROCESS_MODES:
        raise ValueError(f"Unsupported process mode: {mode!r}. Expected one of {PROCESS_MODES}.")

    copied: List[Dict[str, Any]] = [copy.deepcopy(dict(sc)) for sc in scenes]
    if norm_mode == "off":
        return {
            "scenes": copied,
            "inserted_bridges": 0,
            "mode": norm_mode,
            "quote": _compute_quote(len(copied), cel_preset=cel_preset, max_calls_per_wave=max_calls_per_wave),
        }

    grammar_data = load_process_grammars(assets_dir=assets_dir)
    grammars = grammar_data.get("grammars") or {}
    anchors = grammar_data.get("spatial_anchor_defaults") or _DEFAULT_SPATIAL_ANCHORS
    beat_key = "compact_beats" if norm_mode == "compact_process" else "full_beats"

    expanded: List[Dict[str, Any]] = []
    inserted = 0

    for idx, curr in enumerate(copied):
        orig_id = str(curr.get("scene_id") or f"S{idx + 1:02d}")
        curr_cam = curr.get("camera") if isinstance(curr.get("camera"), dict) else {}
        curr_cam["origin_scene_id"] = str(curr_cam.get("origin_scene_id") or orig_id)
        curr["camera"] = curr_cam

        prev = copied[idx - 1] if idx > 0 else None
        curr_txt = _scene_text(curr)
        g_curr = detect_process_grammar(prev, curr)
        if prev is not None:
            prev_id = str(prev.get("scene_id") or f"S{idx:02d}")
            prev_state = infer_location_state(prev)
            curr_state = infer_location_state(curr)
            location_changed = bool(
                prev_state["location_id"]
                and curr_state["location_id"]
                and prev_state["location_id"] != curr_state["location_id"]
            )
            zone_changed = bool(
                prev_state["zone"] and curr_state["zone"] and prev_state["zone"] != curr_state["zone"]
            )
            prev_expanded = expanded[-1] if expanded else None
            prev_bridge = ""
            if isinstance(prev_expanded, dict):
                prev_bridge = str((prev_expanded.get("camera") or {}).get("bridge_for") or "")
            already_bridged = prev_bridge.endswith(orig_id) or prev_bridge.endswith(f"->{orig_id}")
            travel_needed = location_changed or (
                norm_mode == "full_process" and zone_changed and g_curr in TRAVEL_GRAMMARS
            )
            if travel_needed and not already_bridged:
                g_id = g_curr if g_curr in TRAVEL_GRAMMARS else (detect_process_grammar(prev, curr) or "journey_travel")
                if g_id not in TRAVEL_GRAMMARS:
                    g_id = "journey_travel"
                grammar = grammars.get(g_id) or grammars.get("journey_travel") or {}
                beats = _grammar_beats(grammars, g_id, beat_key)
                trans_type = str(grammar.get("required_transition_type") or "travel_bridge")
                inserted += _append_grammar_bridges(
                    expanded,
                    curr,
                    beats,
                    language,
                    g_id,
                    f"{prev_id}->{orig_id}",
                    trans_type,
                )

        if g_curr == "battle_exchange" and not has_combat_choreography(curr_txt) and (
            norm_mode == "full_process" or COMBAT_CONTEXT_RE.search(curr_txt)
        ):
            grammar = grammars.get("battle_exchange") or {}
            beats = _grammar_beats(grammars, "battle_exchange", beat_key)
            inserted += _append_grammar_bridges(
                expanded,
                curr,
                beats,
                language,
                "battle_exchange",
                f"{orig_id}:combat",
                str(grammar.get("required_transition_type") or "continuous_action"),
            )
        elif g_curr in ACTION_GRAMMARS and g_curr != "battle_exchange":
            already = str(curr_cam.get("grammar_id") or "") == g_curr
            if not already and (norm_mode == "full_process" or g_curr in ("chase_pursuit", "outfit_or_scene_wipe")):
                grammar = grammars.get(g_curr) or {}
                beats = _grammar_beats(grammars, g_curr, beat_key)
                inserted += _append_grammar_bridges(
                    expanded,
                    curr,
                    beats,
                    language,
                    g_curr,
                    f"{orig_id}:{g_curr}",
                    str(grammar.get("required_transition_type") or "travel_bridge"),
                )
            curr_cam["grammar_id"] = g_curr
        elif g_curr:
            curr_cam["grammar_id"] = g_curr

        expanded.append(curr)

    annotated = _annotate_continuity(expanded, anchors=anchors)
    return {
        "scenes": annotated,
        "inserted_bridges": inserted,
        "mode": norm_mode,
        "quote": _compute_quote(len(annotated), cel_preset=cel_preset, max_calls_per_wave=max_calls_per_wave),
    }
