"""Deterministic QA-01..QA-15 pre-render and publish-pack linter for Muse7-Agency Studio."""
import math
import re
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Dict, FrozenSet, List, Optional, Tuple

from core.taint_guard import TaintGuard
from studio.contracts import AssetMode
from studio.growth import audit_compliance, preview_caption_fold, score_hook_bilingual
from studio.directing import evaluate_directing_gates, resolve_directing_mode
from studio.sfx_director import FORBIDDEN_SFX, contains_forbidden_sfx
from studio.presets import LIKENESS_RE, TRADEMARK_IP_RE, load_preset
from studio.process_planner import (
    CANNED_NARRATION_RE,
    COMBAT_CHOREOGRAPHY_RE,
    COMBAT_CONTEXT_RE,
    COMBAT_OUTCOME_RE,
    REPAIR_RESET_RE,
    STATE_WEAR_LEVELS,
    STATIC_STAND_RE,
    TRAVEL_PROCESS_RE,
    detect_location_groups,
    has_combat_choreography,
    infer_location_state,
)
from studio.shortform import scan_myth_claims

NO_AI_SLOP_PATTERNS: Tuple[Tuple[str, str, re.Pattern], ...] = (
    ("SLOP-01", "di era digital", re.compile(r"di era digital", re.IGNORECASE)),
    ("SLOP-02", "pernahkah kamu/anda berpikir", re.compile(r"pernahkah (?:kamu|anda) berpikir", re.IGNORECASE)),
    ("SLOP-03", "dalam dunia yang terus berkembang", re.compile(r"dalam dunia yang terus berkembang", re.IGNORECASE)),
    ("SLOP-04", "in today's fast-paced", re.compile(r"in today'?s fast-paced", re.IGNORECASE)),
    ("SLOP-05", "have you ever wondered", re.compile(r"have you ever wondered", re.IGNORECASE)),
    ("SLOP-06", "bukan hanya X melainkan", re.compile(r"bukan hanya .{1,60} melainkan", re.IGNORECASE)),
    ("SLOP-07", "tidak hanya X tetapi juga", re.compile(r"tidak hanya .{1,60} tetapi juga", re.IGNORECASE)),
    ("SLOP-08", "it's not just X it's", re.compile(r"it'?s not just .{1,60} it'?s", re.IGNORECASE)),
    ("SLOP-09", "not about X it's about", re.compile(r"not about .{1,60} it'?s about", re.IGNORECASE)),
    ("SLOP-10", "what nobody tells you", re.compile(r"what nobody tells you", re.IGNORECASE)),
    ("SLOP-11", "rahasia yang disembunyikan", re.compile(r"rahasia yang disembunyikan", re.IGNORECASE)),
    ("SLOP-12", "the truth about X nobody", re.compile(r"the truth about .{1,50} nobody", re.IGNORECASE)),
    ("SLOP-13", "here's why that matters", re.compile(r"here'?s why that matters", re.IGNORECASE)),
    ("SLOP-14", "tonton sampai habis", re.compile(r"tonton sampai habis", re.IGNORECASE)),
    ("SLOP-15", "watch till/until the end", re.compile(r"watch (?:till|until) the end", re.IGNORECASE)),
    ("SLOP-16", "like dan subscribe sekarang", re.compile(r"like dan subscribe sekarang", re.IGNORECASE)),
    ("SLOP-17", "mind-blowing", re.compile(r"\bmind-blowing\b", re.IGNORECASE)),
    ("SLOP-18", "game-changer", re.compile(r"\bgame-changer\b", re.IGNORECASE)),
    ("SLOP-19", "revolutionary", re.compile(r"\brevolutionary\b", re.IGNORECASE)),
    ("SLOP-20", "unlock the power", re.compile(r"unlock the power", re.IGNORECASE)),
    ("SLOP-21", "delve into", re.compile(r"\bdelve(?:s|d)? into\b", re.IGNORECASE)),
    ("SLOP-22", "tapestry", re.compile(r"\btapestry\b", re.IGNORECASE)),
    ("SLOP-23", "testament to", re.compile(r"\btestament to\b", re.IGNORECASE)),
    ("SLOP-24", "kesimpulannya adalah", re.compile(r"kesimpulannya adalah", re.IGNORECASE)),
)

ID_STOPWORDS: FrozenSet[str] = frozenset(
    {
        "yang", "dan", "di", "ke", "dari", "ini", "itu", "untuk", "dengan",
        "pada", "adalah", "atau", "dalam", "saat", "bisa", "akan", "tidak",
        "bukan", "kenapa", "cara", "apa", "bagaimana", "karena", "namun",
        "tapi", "maka", "setiap", "hanya", "juga", "agar", "saatnya",
    }
)

EN_STOPWORDS: FrozenSet[str] = frozenset(
    {
        "the", "and", "of", "to", "in", "for", "on", "with", "that", "this",
        "is", "are", "was", "were", "it", "not", "but", "why", "how", "what",
        "from", "by", "as", "at", "or", "an", "be", "can", "will", "if", "when",
    }
)

_TOKEN_RE = re.compile(r"[a-z]+", re.IGNORECASE)
_DIGIT_TOKEN_RE = re.compile(r"\b\d+(?:[.,]\d+)?\b")
_PUNCT_CLUSTER_RE = re.compile(r"[!?]+")
_CONSECUTIVE_CAPS_RE = re.compile(r"\b[A-Z]{2,}\b(?:\s+\b[A-Z]{2,}\b){3,}")
_DOUBLE_QUOTE_RE = re.compile(r'"[^"\n]{2,}"')
_SINGLE_QUOTE_RE = re.compile(r"(?:^|[\s(\[{])'[^'\n]{2,}'(?=$|[\s.,!?;:)\]}])")
_ASPECT_9_16_RE = re.compile(r"\b9\s*:\s*16\b")
_ASPECT_16_9_RE = re.compile(r"\b16\s*:\s*9\b")
_VAGUE_CAMERA_RE = re.compile(
    r"\b(?:"
    r"(?:cinematic|epic|dynamic|dramatic)\s+camera(?:\s+(?:movement|motion|angle|shot))?|"
    r"(?:gerakan\s+)?kamera\s+(?:sinematik|epik|dinamis)|"
    r"gerakan\s+sinematik"
    r")\b",
    re.IGNORECASE,
)
_CONCRETE_CAMERA_RE = re.compile(
    r"\b(?:"
    r"push[\s-]?in|pull[\s-]?out|drift\s+(?:up|down)|dolly|"
    r"slow\s+orbit|camera\s+orbit|orbit\s+pelan|"
    r"pan\s+(?:left|right)|tilt\s+(?:up|down)|"
    r"tracking\s+shot|front[\s-]?tracking|tracking\s+depan|"
    r"hand[\s-]?held\s+(?:camera|shot|micro)|handheld\s+kecil|"
    r"lock[\s-]?off|top[\s-]?down|top\s+view|"
    r"overhead\s+(?:view|shot|angle|camera|flat[\s-]?lay)|"
    r"static\s+(?:tripod|shot|lock)|dutch\s+angle|"
    r"kamera\s+statis|geser\s+(?:kiri|kanan)|sudut\s+atas"
    r")\b",
    re.IGNORECASE,
)

_REALISTIC_DISCLOSURE_TRIGGER_RE = re.compile(
    r"\b(?:"
    r"photorealistic|35mm documentary|real human|human interview|news anchor|"
    r"breaking news|berita terkini|finansial|saham|kripto|investasi|ekonomi|"
    r"sejarah|historical|finance|economy|documentary footage"
    r")\b",
    re.IGNORECASE,
)

_PUBLISH_DISCLOSURE_RE = re.compile(
    r"\b(?:"
    r"ai|artificial\s+intelligence|synthetic|sintetis|ai-generated|"
    r"dibuat\s+dengan\s+ai|rekayasa\s+ai|konten\s+ai"
    r")\b",
    re.IGNORECASE,
)

_NEGATION_PREFIX_RE = re.compile(
    r"\b(?:no|not|never|without|avoid|tanpa|bukan)\s+(?:a\s+|an\s+|any\s+)?$",
    re.IGNORECASE,
)
_OILY_SKIN_RE = re.compile(
    r"\b(?:"
    r"(?:glossy|dewy|shiny)\s+(?:skin|face|forehead|cheeks?|complexion|nose)|"
    r"(?:skin|face|forehead|cheeks?|complexion|nose)\s+(?:is\s+|looks?\s+|with\s+)?(?:glossy|dewy|shiny)"
    r")\b",
    re.IGNORECASE,
)
_CRYING_GRIMACE_RE = re.compile(
    r"\b(?:crying|disgusted\s+frown|nose[\s-]?scrunch)\b",
    re.IGNORECASE,
)
_FINE_FINGER_RE = re.compile(
    r"\b(?:snapping\s+fingers|rapid\s+page\s+flipping|pinching\s+tiny|threading\s+a\s+needle)\b",
    re.IGNORECASE,
)

_COMBAT_EXCHANGE_CUE_RE = re.compile(
    r"\b(?:telegraph|exchange|impact|recoil|anticipation|serang|serangan|tebas|pukul|bentur|"
    r"hindar|tangkis|lompat|clash|strike|slash|dodge|parry|block|charge|attack)\b",
    re.IGNORECASE,
)


def _norm_heading(raw: Any) -> str:
    val = str(raw or "").strip().upper().replace(" ", "")
    if val in ("L->R", "R->L"):
        return val
    return ""


def _scene_corpus(scene: Dict[str, Any]) -> str:
    return f"{scene.get('narration') or ''} {scene.get('visual_prompt') or ''}"


def _has_locomotion_bridge(prev_sc: Dict[str, Any], curr_sc: Dict[str, Any]) -> bool:
    prev_cam = prev_sc.get("camera") if isinstance(prev_sc.get("camera"), dict) else {}
    curr_cam = curr_sc.get("camera") if isinstance(curr_sc.get("camera"), dict) else {}
    trans = str(curr_cam.get("transition_from_prev") or "").strip().lower()
    grammar_id = str(curr_cam.get("grammar_id") or prev_cam.get("grammar_id") or "").strip().lower()
    if trans in ("travel_bridge", "continuous_action") or grammar_id in (
        "leave_room",
        "enter_room",
        "journey_travel",
        "chase_pursuit",
        "dialogue_walk_talk",
    ):
        return True
    prev_txt = _scene_corpus(prev_sc)
    curr_txt = _scene_corpus(curr_sc)
    return bool(TRAVEL_PROCESS_RE.search(prev_txt) or TRAVEL_PROCESS_RE.search(curr_txt))


def _spatial_displacement(scene: Dict[str, Any]) -> bool:
    cam = scene.get("camera") if isinstance(scene.get("camera"), dict) else {}
    start_state = cam.get("start_state") if isinstance(cam.get("start_state"), dict) else {}
    end_state = cam.get("end_state") if isinstance(cam.get("end_state"), dict) else {}
    if start_state and end_state:
        for field in ("location", "zone", "posture"):
            if str(start_state.get(field) or "") and str(end_state.get(field) or "") and start_state.get(field) != end_state.get(field):
                return True
    delta = str(cam.get("action_delta") or "").lower()
    if any(tok in delta for tok in ("cross", "walk", "stride", "approach", "reposition", "moves", "shift")):
        return True
    motion = str(cam.get("motion") or "").strip().lower()
    if motion and motion not in ("static_lock_off", "topdown_lock_off"):
        text = _scene_corpus(scene)
        if TRAVEL_PROCESS_RE.search(text) or COMBAT_CHOREOGRAPHY_RE.search(text):
            return True
    return False


def _check_continuity_advisories(
    scenes: List[Dict[str, Any]],
    findings: List[Dict[str, Any]],
    severity: str = "WARN",
    fail_closed: bool = False,
) -> None:
    if not scenes:
        return
    wear_rank: Dict[str, int] = {name: i for i, name in enumerate(STATE_WEAR_LEVELS)}
    hard = "ERROR" if fail_closed else severity
    soft = "ERROR" if severity == "ERROR" else "WARN"

    for idx in range(len(scenes) - 1):
        prev_sc = scenes[idx]
        curr_sc = scenes[idx + 1]
        prev_id = str(prev_sc.get("scene_id") or f"S{idx + 1:02d}")
        curr_id = str(curr_sc.get("scene_id") or f"S{idx + 2:02d}")
        prev_cam = prev_sc.get("camera") if isinstance(prev_sc.get("camera"), dict) else {}
        curr_cam = curr_sc.get("camera") if isinstance(curr_sc.get("camera"), dict) else {}
        cut_marker = str(curr_cam.get("cut_marker") or "").strip().lower()
        prev_txt = _scene_corpus(prev_sc)
        curr_txt = _scene_corpus(curr_sc)

        # CONT-01: location teleport without locomotion bridge
        if not cut_marker:
            prev_state = infer_location_state(prev_sc)
            curr_state = infer_location_state(curr_sc)
            prev_locs = detect_location_groups(prev_txt)
            curr_locs = detect_location_groups(curr_txt)
            id_jump = bool(
                prev_state["location_id"]
                and curr_state["location_id"]
                and prev_state["location_id"] != curr_state["location_id"]
            )
            group_jump = bool(prev_locs and curr_locs and prev_locs.isdisjoint(curr_locs))
            if (id_jump or group_jump) and not _has_locomotion_bridge(prev_sc, curr_sc):
                jump_from = prev_state["location_id"] or "/".join(sorted(prev_locs))
                jump_to = curr_state["location_id"] or "/".join(sorted(curr_locs))
                findings.append(
                    _finding(
                        "CONT-01",
                        f"{prev_id}->{curr_id}",
                        f"Abrupt location jump {prev_id}->{curr_id} ({jump_from} -> {jump_to}) without travel/transition beat",
                        "Insert a travel/process transition beat (departing -> approaching -> entering -> arriving) between locations.",
                        severity=hard,
                    )
                )

        # CONT-02: state-chain handoff mismatch
        if not cut_marker:
            prev_end = prev_cam.get("end_state")
            curr_start = curr_cam.get("start_state")
            if isinstance(prev_end, dict) and isinstance(curr_start, dict) and prev_end and curr_start:
                for field in ("location", "posture", "prop"):
                    p_val = str(prev_end.get(field) or "").strip().lower()
                    c_val = str(curr_start.get(field) or "").strip().lower()
                    if p_val and c_val and p_val != c_val:
                        findings.append(
                            _finding(
                                "CONT-02",
                                f"{prev_id}->{curr_id}",
                                f"State-chain mismatch on {field}: {prev_id}.end_state={p_val!r} != {curr_id}.start_state={c_val!r}",
                                "Align consecutive end_state -> start_state fields or add an explicit cut_marker.",
                                severity=hard,
                            )
                        )

        # CONT-03: 180-deg heading_dir flip without cut_marker
        if not cut_marker:
            p_head = _norm_heading(prev_cam.get("heading_dir"))
            c_head = _norm_heading(curr_cam.get("heading_dir"))
            if p_head and c_head and p_head != c_head:
                findings.append(
                    _finding(
                        "CONT-03",
                        f"{prev_id}->{curr_id}",
                        f"180-degree axis flip {prev_id}->{curr_id} ({p_head} -> {c_head}) without cut_marker",
                        "Keep heading_dir consistent across continuous cuts or mark the turn with cut_marker='pivot_turn'.",
                        severity=soft,
                    )
                )

        # CONT-04: silent state_wear regression
        p_wear = str(prev_cam.get("state_wear") or "").strip().lower()
        c_wear = str(curr_cam.get("state_wear") or "").strip().lower()
        if p_wear in wear_rank and c_wear in wear_rank:
            if wear_rank[c_wear] < wear_rank[p_wear]:
                if cut_marker != "flashback" and not REPAIR_RESET_RE.search(curr_txt):
                    findings.append(
                        _finding(
                            "CONT-04",
                            f"{prev_id}->{curr_id}",
                            f"Silent state_wear regression {prev_id}->{curr_id} ({p_wear} -> {c_wear}) without flashback or repair/reset cue",
                            "Maintain monotonic state_wear or add a recovery/reset cue or cut_marker='flashback'.",
                            severity=soft,
                        )
                    )

        # CONT-06: static camera / zero spatial displacement across consecutive action beats
        prev_phase = str(prev_cam.get("process_phase") or "").strip().lower()
        curr_phase = str(curr_cam.get("process_phase") or "").strip().lower()
        if prev_phase == "action" and curr_phase == "action" and not cut_marker:
            prev_motion = str(prev_cam.get("motion") or "").strip().lower()
            curr_motion = str(curr_cam.get("motion") or "").strip().lower()
            static_cam = prev_motion in ("", "static_lock_off", "topdown_lock_off") and curr_motion in (
                "",
                "static_lock_off",
                "topdown_lock_off",
            )
            no_disp = (not _spatial_displacement(prev_sc)) and (not _spatial_displacement(curr_sc))
            standing = bool(STATIC_STAND_RE.search(prev_txt) or STATIC_STAND_RE.search(curr_txt))
            if static_cam or no_disp or standing:
                findings.append(
                    _finding(
                        "CONT-06",
                        f"{prev_id}->{curr_id}",
                        f"Static camera or zero spatial displacement across consecutive action beats {prev_id}->{curr_id}",
                        "Add camera travel plus physical repositioning, footwork, or locomotion between action beats.",
                        severity=soft,
                    )
                )

    # CONT-05: instant combat without physical choreography/repositioning
    for idx, sc in enumerate(scenes):
        sid = str(sc.get("scene_id") or f"S{idx + 1:02d}")
        cam = sc.get("camera") if isinstance(sc.get("camera"), dict) else {}
        curr_txt = _scene_corpus(sc)
        grammar_id = str(cam.get("grammar_id") or "").strip().lower()
        combatish = bool(COMBAT_CONTEXT_RE.search(curr_txt) or grammar_id == "battle_exchange")
        outcome = bool(COMBAT_OUTCOME_RE.search(curr_txt))
        if combatish or (outcome and COMBAT_CONTEXT_RE.search(curr_txt)):
            prev_sc = scenes[idx - 1] if idx > 0 else None
            prev_txt = _scene_corpus(prev_sc) if isinstance(prev_sc, dict) else ""
            neighbor_txt = f"{prev_txt} {curr_txt}"
            choreographed = has_combat_choreography(neighbor_txt) or bool(
                _COMBAT_EXCHANGE_CUE_RE.search(neighbor_txt) and TRAVEL_PROCESS_RE.search(neighbor_txt)
            )
            if grammar_id == "battle_exchange" and str(cam.get("bridge_for") or ""):
                choreographed = True
            origin = str(cam.get("origin_scene_id") or sid)
            if any(
                str(((other.get("camera") or {}) if isinstance(other.get("camera"), dict) else {}).get("grammar_id") or "")
                == "battle_exchange"
                and origin in str(((other.get("camera") or {}) if isinstance(other.get("camera"), dict) else {}).get("bridge_for") or "")
                for other in scenes
            ):
                choreographed = True
            if not choreographed:
                findings.append(
                    _finding(
                        "CONT-05",
                        sid,
                        f"Instant combat in {sid} without approach, telegraph, clash, reposition, or recoil",
                        "Insert combat choreography beats (spatial setup -> approach -> telegraph -> clash -> reposition -> recoil/wear).",
                        severity=hard,
                    )
                )

        # CONT-07: canned boilerplate narration leak
        if CANNED_NARRATION_RE.search(curr_txt):
            findings.append(
                _finding(
                    "CONT-07",
                    sid,
                    f"Canned process narration leaked into {sid}",
                    "Replace generic filler narration with structural locomotion, visual action, and ambient foley.",
                    severity=soft,
                )
            )

    if len(scenes) >= 4:
        run_ids: List[str] = []
        for idx, sc in enumerate(scenes):
            cam = sc.get("camera") if isinstance(sc.get("camera"), dict) else {}
            phase = str(cam.get("process_phase") or "").strip().lower()
            sid = str(sc.get("scene_id") or f"S{idx + 1:02d}")
            if phase == "action":
                run_ids.append(sid)
            else:
                if len(run_ids) >= 3:
                    findings.append(
                        _finding(
                            "CONT-06",
                            f"{run_ids[0]}->{run_ids[-1]}",
                            f"{len(run_ids)} consecutive process_phase='action' beats ({', '.join(run_ids)}) without process/reaction beat",
                            "Insert a travel_or_process, setup, or reaction beat to preserve anticipation->process->action->reaction pacing.",
                            severity=soft,
                        )
                    )
                run_ids = []
        if len(run_ids) >= 3:
            findings.append(
                _finding(
                    "CONT-06",
                    f"{run_ids[0]}->{run_ids[-1]}",
                    f"{len(run_ids)} consecutive process_phase='action' beats ({', '.join(run_ids)}) without process/reaction beat",
                    "Insert a travel_or_process, setup, or reaction beat to preserve anticipation->process->action->reaction pacing.",
                    severity=soft,
                )
            )


def _has_unnegated_match(pattern: re.Pattern, text: str) -> Optional[str]:
    for match in pattern.finditer(text):
        prefix = text[max(0, match.start() - 32):match.start()]
        if _NEGATION_PREFIX_RE.search(prefix):
            continue
        return match.group(0)
    return None


def _finding(
    rule_id: str,
    scene_id: str,
    message: str,
    fix_hint: str,
    severity: str = "ERROR",
) -> Dict[str, Any]:
    return {
        "rule_id": rule_id,
        "severity": severity,
        "scene_id": scene_id,
        "message": message,
        "fix_hint": fix_hint,
    }


def _check_slop(text: str, scene_id: str, findings: List[Dict[str, Any]]) -> None:
    if not text:
        return
    for slop_id, slop_desc, slop_re in NO_AI_SLOP_PATTERNS:
        if slop_re.search(text):
            findings.append(
                _finding(
                    "QA-01",
                    scene_id,
                    f"AI-slop phrase {slop_id} ({slop_desc}) detected",
                    "Replace generic AI filler phrase with concrete factual phrasing.",
                )
            )


def _check_language_parity(
    text: str,
    expected_lang: str,
    scene_id: str,
    findings: List[Dict[str, Any]],
) -> None:
    if expected_lang not in ("id", "en"):
        findings.append(
            _finding(
                "QA-15",
                scene_id,
                f"Unsupported language {expected_lang!r} (expected 'id' or 'en')",
                "Set language to 'id' or 'en'.",
            )
        )
        return
    tokens = [t.lower() for t in _TOKEN_RE.findall(text or "")]
    id_hits = sum(1 for t in tokens if t in ID_STOPWORDS)
    en_hits = sum(1 for t in tokens if t in EN_STOPWORDS)

    if expected_lang == "id":
        if (en_hits > id_hits and en_hits >= 2) or (id_hits == 0 and en_hits >= 1):
            findings.append(
                _finding(
                    "QA-15",
                    scene_id,
                    f"Language mismatch for 'id' (id_stopwords={id_hits}, en_stopwords={en_hits})",
                    "Rewrite text in Indonesian to match episode.language='id'.",
                )
            )
    else:
        if (id_hits > en_hits and id_hits >= 2) or (en_hits == 0 and id_hits >= 1):
            findings.append(
                _finding(
                    "QA-15",
                    scene_id,
                    f"Language mismatch for 'en' (en_stopwords={en_hits}, id_stopwords={id_hits})",
                    "Rewrite text in English to match episode.language='en'.",
                )
            )


def _check_title_hygiene(title: str, findings: List[Dict[str, Any]]) -> None:
    clean = str(title or "").strip()
    if not clean or len(clean) > 90:
        findings.append(
            _finding(
                "QA-06",
                "episode",
                f"Title length {len(clean)} must be 1..90 characters",
                "Trim title to <= 90 non-empty characters.",
            )
        )
    clusters = _PUNCT_CLUSTER_RE.findall(clean)
    if len(clusters) > 1:
        findings.append(
            _finding(
                "QA-06",
                "episode",
                f"Title has {len(clusters)} exclamation/question clusters (max 1)",
                "Keep at most one '!' or '?' cluster in title.",
            )
        )
    if _CONSECUTIVE_CAPS_RE.search(clean):
        findings.append(
            _finding(
                "QA-06",
                "episode",
                "Title contains > 3 consecutive ALL-CAPS words",
                "Use natural sentence or title casing without shouting.",
            )
        )


_PLACEHOLDER_RE = re.compile(
    r"(?:"
    r"\bTODO\b|\bTBD\b|\bplaceholder\b|lorem\s+ipsum|"
    r"\[insert[^\]]*\]|"
    r"(?:^|\s)(?:\.{3,}|…)(?:\s|$)|"
    r"^(?:\.{3,}|…)$"
    r")",
    re.IGNORECASE,
)
_MIN_VISUAL_WORDS = 4
_MIN_VISUAL_CHARS = 20
_NEAR_DUP_RATIO = 0.985


def _norm_lazy_text(text: str) -> str:
    return " ".join(str(text or "").lower().split())


def _digit_stripped(text: str) -> str:
    return " ".join(re.sub(r"\d+", "", _norm_lazy_text(text)).split())


def _visual_prompts_near_duplicate(left: str, right: str) -> bool:
    a = _norm_lazy_text(left)
    b = _norm_lazy_text(right)
    if not a or not b:
        return False
    if a == b:
        return True
    if SequenceMatcher(None, a, b).ratio() >= _NEAR_DUP_RATIO:
        return True
    da = _digit_stripped(left)
    db = _digit_stripped(right)
    return bool(da) and da == db


def infer_lint_process_mode(
    episode: Dict[str, Any],
    process_mode: Optional[str] = None,
) -> str:
    """Resolve process_mode for lint: explicit arg, episode field, then continuity meta."""
    inferred = str(process_mode or episode.get("process_mode") or "").strip().lower()
    if inferred:
        return inferred
    scenes = list(episode.get("scenes") or [])
    has_cont_meta = any(
        isinstance(sc, dict)
        and isinstance(sc.get("camera"), dict)
        and isinstance(sc["camera"].get("start_state"), dict)
        and bool(sc["camera"].get("start_state"))
        for sc in scenes
    )
    return "compact_process" if has_cont_meta else "off"


def scan_anti_laziness(
    episode: Dict[str, Any],
    process_mode: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Fail-closed LAZY-01..03 checks for placeholders, copied visuals, and shallow prompts."""
    findings: List[Dict[str, Any]] = []
    scenes = [sc for sc in (episode.get("scenes") or []) if isinstance(sc, dict)]
    mode = infer_lint_process_mode(episode, process_mode)
    enforce_detail_floor = mode not in ("", "off")

    root_fields: List[Tuple[str, str]] = [
        ("episode", str(episode.get("title") or "")),
    ]
    brief = episode.get("brief_6slot") if isinstance(episode.get("brief_6slot"), dict) else {}
    for bkey in ("hook_tension", "audience_stakes", "core_twist", "proof_evidence", "payoff_loop"):
        root_fields.append(("episode", str(brief.get(bkey) or "")))
    for loc, txt in root_fields:
        hit = _PLACEHOLDER_RE.search(txt)
        if hit:
            findings.append(
                _finding(
                    "LAZY-01",
                    loc,
                    f"Placeholder/stub text {hit.group(0)!r} detected",
                    "Replace TODO/TBD/placeholder/lorem/ellipsis stubs with finished copy.",
                )
            )

    visuals: List[Tuple[str, str]] = []
    for idx, scene in enumerate(scenes):
        sid = str(scene.get("scene_id") or f"S{idx + 1:02d}")
        narration = str(scene.get("narration") or "")
        visual_prompt = str(scene.get("visual_prompt") or "")
        card_headline = str(scene.get("card_headline") or "")
        for txt in (narration, visual_prompt, card_headline):
            hit = _PLACEHOLDER_RE.search(txt)
            if hit:
                findings.append(
                    _finding(
                        "LAZY-01",
                        sid,
                        f"Placeholder/stub text {hit.group(0)!r} detected",
                        "Replace TODO/TBD/placeholder/lorem/ellipsis stubs with finished copy.",
                    )
                )
        visuals.append((sid, visual_prompt))
        if enforce_detail_floor:
            words = visual_prompt.split()
            if len(words) < _MIN_VISUAL_WORDS or len(visual_prompt.strip()) < _MIN_VISUAL_CHARS:
                findings.append(
                    _finding(
                        "LAZY-03",
                        sid,
                        (
                            f"visual_prompt is too shallow ({len(words)} words, "
                            f"{len(visual_prompt.strip())} chars) for process_mode={mode}"
                        ),
                        "Write a concrete beat: subject, action, setting, lighting, and framing.",
                    )
                )

    for i in range(len(visuals)):
        sid_i, vis_i = visuals[i]
        for j in range(i + 1, len(visuals)):
            sid_j, vis_j = visuals[j]
            if _visual_prompts_near_duplicate(vis_i, vis_j):
                findings.append(
                    _finding(
                        "LAZY-02",
                        sid_j,
                        f"visual_prompt copies or nearly duplicates {sid_i}",
                        "Choreograph a distinct beat instead of repeating the previous visual_prompt.",
                    )
                )
    return findings


def lint_episode(
    episode: Dict[str, Any],
    host_batch: Optional[Dict[str, Any]] = None,
    assets_dir: Optional[Path] = None,
    data_dir: Optional[Path] = None,
    strict_growth: bool = False,
    strict_continuity: bool = False,
    process_mode: Optional[str] = None,
) -> Dict[str, Any]:
    """Run deterministic QA-01..QA-15 and GROWTH-01..03/05 checks over an episode dict and optional HostSyscallBatch."""
    findings: List[Dict[str, Any]] = []
    guard = TaintGuard()

    ep_id = str(episode.get("episode_id") or "")
    title = str(episode.get("title") or "")
    topic = str(episode.get("topic") or "")
    language = str(episode.get("language") or "")
    aspect_ratio = str(episode.get("aspect_ratio") or "")
    audio_mode = str(episode.get("audio_mode") or "lavfi_ambient").strip().lower()
    asset_mode = str(episode.get("asset_mode") or AssetMode.DEFAULT).strip().lower()
    brief = episode.get("brief_6slot") if isinstance(episode.get("brief_6slot"), dict) else {}
    ai_disclosure = str(brief.get("ai_disclosure") or "")
    scenes = list(episode.get("scenes") or [])

    # QA-06: Title hygiene
    _check_title_hygiene(title, findings)

    # QA-01 & QA-10 on root and brief fields
    root_fields: List[Tuple[str, str]] = [
        ("episode", title),
        ("episode", topic),
    ]
    for bkey in ("hook_tension", "audience_stakes", "core_twist", "proof_evidence", "payoff_loop"):
        root_fields.append(("episode", str(brief.get(bkey) or "")))

    for loc, txt in root_fields:
        _check_slop(txt, loc, findings)
        _, hits = guard.scrub_untrusted_text(txt)
        if hits:
            findings.append(
                _finding(
                    "QA-10",
                    loc,
                    f"TaintGuard detected untrusted pattern(s): {', '.join(hits)}",
                    "Remove prompt-injection directives or secret tokens from text.",
                )
            )

    # QA-04: Non-empty 6-slot fields & S01 <= 3.5s
    required_brief = ("hook_tension", "audience_stakes", "core_twist", "proof_evidence", "payoff_loop", "style_preset")
    empty_brief = [k for k in required_brief if not str(brief.get(k) or "").strip()]
    if empty_brief:
        findings.append(
            _finding(
                "QA-04",
                "episode",
                f"Empty Brief6Slot fields: {', '.join(empty_brief)}",
                "Populate all required Brief6Slot fields.",
            )
        )
    if not scenes:
        findings.append(
            _finding(
                "QA-04",
                "episode",
                "Episode has zero scenes",
                "Add at least one scene with S01 duration_sec <= 3.5.",
            )
        )
    else:
        s01_dur = float(scenes[0].get("duration_sec") or 0.0)
        if s01_dur <= 0.0 or s01_dur > 3.5:
            findings.append(
                _finding(
                    "QA-04",
                    str(scenes[0].get("scene_id") or "S01"),
                    f"Opening scene duration {s01_dur:.2f}s exceeds 3.5s cap",
                    "Shorten S01 opening hook to <= 3.5 seconds.",
                )
            )

    # QA-08: Aspect ratio and preset layout match
    style_id = str(episode.get("style_preset") or brief.get("style_preset") or "").strip()
    style_data: Optional[Dict[str, Any]] = None
    if style_id:
        try:
            style_data = load_preset(style_id, assets_dir=assets_dir, expected_kind="style")
        except (FileNotFoundError, ValueError):
            style_data = None
    char_id = str(episode.get("character_preset") or brief.get("character_preset") or "").strip()
    char_data: Optional[Dict[str, Any]] = None
    if char_id:
        try:
            char_data = load_preset(char_id, assets_dir=assets_dir, expected_kind="character", data_dir=data_dir)
        except (FileNotFoundError, ValueError):
            char_data = None
    if aspect_ratio not in ("9:16", "16:9"):
        findings.append(
            _finding(
                "QA-08",
                "episode",
                f"Unsupported aspect_ratio {aspect_ratio!r} (expected '9:16' or '16:9')",
                "Set aspect_ratio to '9:16' or '16:9'.",
            )
        )
    if style_data is None:
        findings.append(
            _finding(
                "QA-08",
                "episode",
                f"Unknown or invalid style_preset {style_id!r}",
                "Select a valid style preset from assets/presets/.",
            )
        )
    elif style_data.get("card_layout") not in ("split_stat", "center_statement", "forensic_grid"):
        findings.append(
            _finding(
                "QA-08",
                "episode",
                f"Preset {style_id!r} missing valid card_layout",
                "Set preset card_layout to split_stat, center_statement, or forensic_grid.",
            )
        )

    # QA-09: Causal progression for >= 3 scenes
    hook_tension = str(brief.get("hook_tension") or "")
    core_twist = str(brief.get("core_twist") or "")
    if len(scenes) >= 3:
        norm_hook = " ".join(hook_tension.lower().split())
        norm_twist = " ".join(core_twist.lower().split())
        if not norm_twist or norm_twist == norm_hook:
            findings.append(
                _finding(
                    "QA-09",
                    "episode",
                    "Multi-scene episode must have distinct core_twist != hook_tension",
                    "Provide a causal twist distinct from the opening hook_tension.",
                )
            )

    # QA-07: HostSyscallBatch bounds
    batch = host_batch if host_batch is not None else episode.get("host_batch")
    if isinstance(batch, dict):
        items = batch.get("items") or []
        max_calls = int(batch.get("max_calls", 4))
        if len(items) > 4 or max_calls > 4:
            findings.append(
                _finding(
                    "QA-07",
                    "episode",
                    f"HostSyscallBatch exceeds 4 calls (items={len(items)}, max_calls={max_calls})",
                    "Limit HostSyscallBatch to <= 4 total image calls.",
                )
            )
        for item in items:
            if not isinstance(item, dict):
                continue
            dep = item.get("depends_on")
            if dep not in (None, "", "S00"):
                findings.append(
                    _finding(
                        "QA-07",
                        str(item.get("target_id") or "episode"),
                        f"HostSyscallItem depends_on={dep!r} exceeds 1-hop S00 rule",
                        "Set phase-2 depends_on strictly to 'S00'.",
                    )
                )
            iprompt = str(item.get("prompt") or "")
            if LIKENESS_RE.search(iprompt) or TRADEMARK_IP_RE.search(iprompt):
                findings.append(
                    _finding(
                        "QA-13",
                        str(item.get("target_id") or "episode"),
                        "Blocked likeness or trademark IP token in host_batch prompt",
                        "Sanitize prompt to remove real-person likeness and trademark tokens.",
                    )
                )

    # Scene-level checks
    grounding_corpus = f"{brief.get('proof_evidence') or ''} {topic} {title}"
    prev_motion: Optional[str] = None
    total_dur = 0.0
    total_words = 0
    all_narrations: List[str] = []
    all_visuals: List[str] = []
    all_captions: List[str] = []

    for idx, scene in enumerate(scenes):
        sid = str(scene.get("scene_id") or f"S{idx + 1:02d}")
        dur = float(scene.get("duration_sec") or 0.0)
        total_dur += max(0.0, dur)
        narration = str(scene.get("narration") or "")
        visual_prompt = str(scene.get("visual_prompt") or "")
        card_headline = str(scene.get("card_headline") or "")
        card_subtext = str(scene.get("card_subtext") or "")

        all_narrations.append(narration)
        all_visuals.append(visual_prompt)
        total_words += len(narration.split())

        for txt in (narration, visual_prompt, card_headline, card_subtext):
            _check_slop(txt, sid, findings)
            _, hits = guard.scrub_untrusted_text(txt)
            if hits:
                findings.append(
                    _finding(
                        "QA-10",
                        sid,
                        f"TaintGuard detected untrusted pattern(s): {', '.join(hits)}",
                        "Remove prompt-injection directives or secret tokens.",
                    )
                )

        # QA-05: Per-scene Muse clip feasibility advisory (WARN only)
        if math.isfinite(dur) and dur > 0.0:
            if dur > 10.0:
                findings.append(
                    _finding(
                        "QA-05",
                        sid,
                        f"Scene exceeds 10.0s recommended single-clip Muse length ({dur:.1f}s)",
                        "Split into <= 10.0s segments for reliable lip-sync and motion.",
                        severity="WARN",
                    )
                )
            norm_narration = " ".join(str(narration or "").split())
            if norm_narration:
                chars_per_sec = len(norm_narration) / dur
                max_cps = 22.0 if language == "id" else 18.0
                if chars_per_sec > max_cps:
                    findings.append(
                        _finding(
                            "QA-05",
                            sid,
                            f"Narration density {chars_per_sec:.1f} chars/sec exceeds {max_cps:.0f} chars/sec ({language or 'en'}) Muse guideline",
                            "Trim narration copy or extend scene duration for natural lip-sync.",
                            severity="WARN",
                        )
                    )

        # QA-08 aspect conflict in visual prompt
        if aspect_ratio == "9:16" and _ASPECT_16_9_RE.search(visual_prompt) and not _ASPECT_9_16_RE.search(visual_prompt):
            findings.append(
                _finding(
                    "QA-08",
                    sid,
                    "visual_prompt specifies 16:9 inside a 9:16 episode",
                    "Align visual_prompt framing with 9:16 vertical aspect.",
                )
            )
        elif aspect_ratio == "16:9" and _ASPECT_9_16_RE.search(visual_prompt) and not _ASPECT_16_9_RE.search(visual_prompt):
            findings.append(
                _finding(
                    "QA-08",
                    sid,
                    "visual_prompt specifies 9:16 inside a 16:9 episode",
                    "Align visual_prompt framing with 16:9 landscape aspect.",
                )
            )

        # QA-08: Realistic human UGC anti-artifact advisory (visual_prompt only, WARN only)
        if ai_disclosure == "realistic_synthetic" and asset_mode != "programmatic" and visual_prompt:
            oily_hit = _has_unnegated_match(_OILY_SKIN_RE, visual_prompt)
            if oily_hit:
                findings.append(
                    _finding(
                        "QA-08",
                        sid,
                        f"Oily-skin trigger {oily_hit!r} in realistic visual_prompt can cause plastic glare",
                        "Use 'natural soft sheen' instead of glossy/dewy/shiny skin wording.",
                        severity="WARN",
                    )
                )
            grimace_hit = _has_unnegated_match(_CRYING_GRIMACE_RE, visual_prompt)
            if grimace_hit:
                findings.append(
                    _finding(
                        "QA-08",
                        sid,
                        f"Extreme facial distortion trigger {grimace_hit!r} in realistic visual_prompt",
                        "Use brief lip-press, quiet head-shake, relaxed forehead instead.",
                        severity="WARN",
                    )
                )
            finger_hit = _has_unnegated_match(_FINE_FINGER_RE, visual_prompt)
            if finger_hit:
                findings.append(
                    _finding(
                        "QA-08",
                        sid,
                        f"Fine-finger dexterity trap {finger_hit!r} in realistic visual_prompt risks hand artifacts",
                        "Replace with clear larger hand gestures.",
                        severity="WARN",
                    )
                )

        # QA-02 & QA-03: Camera motion & bounds
        cam = scene.get("camera") if isinstance(scene.get("camera"), dict) else {}
        motion = str(cam.get("motion") or "").strip()
        z0 = float(cam.get("zoom_start", 1.0))
        z1 = float(cam.get("zoom_end", 1.0))
        px0 = float(cam.get("pan_x_start", 0.0))
        px1 = float(cam.get("pan_x_end", 0.0))
        py0 = float(cam.get("pan_y_start", 0.0))
        py1 = float(cam.get("pan_y_end", 0.0))
        roll = float(cam.get("roll_deg", 0.0))

        zoom_delta = abs(z1 - z0)
        pan_delta = max(abs(px1 - px0), abs(py1 - py0))
        if zoom_delta < 0.03 and pan_delta < 0.02:
            findings.append(
                _finding(
                    "QA-02",
                    sid,
                    f"Camera is effectively static (zoom_delta={zoom_delta:.3f}, pan_delta={pan_delta:.3f})",
                    "Use a 4-axis preset with >= 0.03 zoom or >= 0.02 pan delta.",
                )
            )
        if prev_motion is not None and motion and motion == prev_motion:
            findings.append(
                _finding(
                    "QA-02",
                    sid,
                    f"Consecutive scenes share identical camera.motion {motion!r}",
                    "Alternate camera.motion across consecutive scenes.",
                )
            )
        prev_motion = motion

        if _VAGUE_CAMERA_RE.search(visual_prompt) and not _CONCRETE_CAMERA_RE.search(visual_prompt):
            findings.append(
                _finding(
                    "QA-02",
                    sid,
                    "Vague camera phrasing detected in visual_prompt without a concrete camera move",
                    "Replace vague camera words with a concrete 1-move-1-emotion directive (e.g., push-in, slow orbit, lateral dolly, static lock-off, subtle handheld, front tracking, or top-down lock-off).",
                )
            )

        if not (1.00 <= z0 <= 1.25 and 1.00 <= z1 <= 1.25):
            findings.append(
                _finding(
                    "QA-03",
                    sid,
                    f"Camera zoom out of bounds [1.00, 1.25]: {z0:.3f}->{z1:.3f}",
                    "Clamp zoom_start and zoom_end within [1.00, 1.25].",
                )
            )
        if max(abs(px0), abs(px1), abs(py0), abs(py1)) > 0.12:
            findings.append(
                _finding(
                    "QA-03",
                    sid,
                    "Camera pan exceeds [-0.12, 0.12] bound",
                    "Keep pan_x and pan_y within [-0.12, 0.12].",
                )
            )
        if abs(roll) > 3.0:
            findings.append(
                _finding(
                    "QA-03",
                    sid,
                    f"Camera roll_deg={roll:.2f} exceeds [-3.0, 3.0]",
                    "Keep |roll_deg| <= 3.0.",
                )
            )
        if abs(roll) >= 0.1 and min(z0, z1) < 1.08:
            findings.append(
                _finding(
                    "QA-03",
                    sid,
                    f"Roll {roll:.2f} deg requires min zoom >= 1.08 overscan (got {min(z0, z1):.3f})",
                    "Increase zoom_start/zoom_end to >= 1.08 when roll_deg != 0.",
                )
            )

        # QA-11: CaptionChunk bounds
        captions = scene.get("captions") or []
        for cidx, chunk in enumerate(captions):
            if not isinstance(chunk, dict):
                continue
            ctext = str(chunk.get("text") or "").strip()
            all_captions.append(ctext)
            cwords = ctext.split()
            if not (1 <= len(cwords) <= 4) or len(ctext) > 28:
                findings.append(
                    _finding(
                        "QA-11",
                        sid,
                        f"Caption[{cidx}] {ctext!r} violates 1..4 words / <= 28 chars",
                        "Split caption into 1..4 word chunks <= 28 characters.",
                    )
                )
            st = float(chunk.get("start_sec", 0.0))
            en = float(chunk.get("end_sec", 0.0))
            if st < 0.0 or en <= st or en > dur + 0.05:
                findings.append(
                    _finding(
                        "QA-11",
                        sid,
                        f"Caption[{cidx}] timing [{st:.2f}, {en:.2f}] invalid for scene dur={dur:.2f}s",
                        "Ensure 0 <= start_sec < end_sec <= duration_sec.",
                    )
                )
            if "y_pct" in chunk:
                yp = float(chunk["y_pct"])
                if aspect_ratio == "9:16" and not (60.0 <= yp <= 74.0):
                    findings.append(
                        _finding("QA-11", sid, f"Caption y_pct={yp} outside 9:16 [60, 74]", "Move caption into safe y zone.")
                    )
                elif aspect_ratio == "16:9" and not (76.0 <= yp <= 88.0):
                    findings.append(
                        _finding("QA-11", sid, f"Caption y_pct={yp} outside 16:9 [76, 88]", "Move caption into safe y zone.")
                    )
            if "margin_left_pct" in chunk or "margin_right_pct" in chunk:
                ml = float(chunk.get("margin_left_pct", 10.0))
                mr = float(chunk.get("margin_right_pct", 15.0))
                min_l, min_r = (8.0, 15.0) if aspect_ratio == "9:16" else (10.0, 10.0)
                if ml < min_l or mr < min_r:
                    findings.append(
                        _finding(
                            "QA-11",
                            sid,
                            f"Caption margins L={ml}%, R={mr}% below {aspect_ratio} minimum ({min_l}%, {min_r}%)",
                            "Increase left/right caption margins into safe zone.",
                        )
                    )

        # QA-12: No quoted dialogue in visual_prompt; digits after S01 must be grounded
        if _DOUBLE_QUOTE_RE.search(visual_prompt) or _SINGLE_QUOTE_RE.search(visual_prompt):
            findings.append(
                _finding(
                    "QA-12",
                    sid,
                    "Quoted dialogue/speech string detected in visual_prompt",
                    "Describe visual action without quoted dialogue or speech bubbles.",
                )
            )
        if idx >= 1:
            for num_tok in _DIGIT_TOKEN_RE.findall(narration):
                if num_tok not in grounding_corpus:
                    findings.append(
                        _finding(
                            "QA-12",
                            sid,
                            f"Ungrounded numeric token {num_tok!r} in narration after S01",
                            "Add supporting statistic to brief_6slot.proof_evidence or remove ungrounded digit.",
                        )
                    )

        # QA-13: Likeness and trademark tokens
        if LIKENESS_RE.search(visual_prompt) or LIKENESS_RE.search(narration):
            findings.append(
                _finding(
                    "QA-13",
                    sid,
                    "Blocked real-person likeness or voice-cloning trigger detected",
                    "Use stylized fictional character descriptions without real-person likeness.",
                )
            )
        if TRADEMARK_IP_RE.search(visual_prompt):
            findings.append(
                _finding(
                    "QA-13",
                    sid,
                    "Blocked trademarked studio/IP token detected in visual_prompt",
                    "Replace trademarked studio/character names with generic visual descriptors.",
                )
            )

    # CONT-01..07: Continuity checks. Fail closed on CONT-01/02/05 when process_mode != off.
    inferred_mode = str(process_mode or "").strip().lower()
    if not inferred_mode:
        has_cont_meta = any(
            isinstance(sc, dict)
            and isinstance(sc.get("camera"), dict)
            and isinstance(sc["camera"].get("start_state"), dict)
            and bool(sc["camera"].get("start_state"))
            for sc in scenes
        )
        inferred_mode = "compact_process" if has_cont_meta else "off"
    fail_closed = bool(strict_continuity) or inferred_mode not in ("", "off")
    _check_continuity_advisories(
        scenes,
        findings,
        severity="ERROR" if strict_continuity else "WARN",
        fail_closed=fail_closed,
    )

    # QA-05: WPM ceiling
    max_wpm = 95.0 if audio_mode == "lavfi_ambient" else 145.0
    if total_dur > 0.0:
        actual_wpm = (total_words / total_dur) * 60.0
        if actual_wpm > max_wpm:
            findings.append(
                _finding(
                    "QA-05",
                    "episode",
                    f"Narration pace {actual_wpm:.1f} WPM exceeds {max_wpm:.0f} WPM limit for {audio_mode}",
                    "Trim scene narration word count or switch to speech audio.",
                )
            )
    pacing_wpm = brief.get("pacing_wpm")
    if isinstance(pacing_wpm, (int, float)) and not isinstance(pacing_wpm, bool):
        if float(pacing_wpm) > max_wpm:
            findings.append(
                _finding(
                    "QA-05",
                    "episode",
                    f"brief_6slot.pacing_wpm={pacing_wpm} exceeds {max_wpm:.0f} WPM limit for {audio_mode}",
                    "Lower pacing_wpm within audio_mode budget.",
                )
            )

    # QA-14: Synthetic media disclosure
    disclosure = ai_disclosure
    if disclosure not in ("stylized_exempt", "realistic_synthetic"):
        findings.append(
            _finding(
                "QA-14",
                "episode",
                f"Invalid ai_disclosure {disclosure!r}",
                "Set ai_disclosure to 'stylized_exempt' or 'realistic_synthetic'.",
            )
        )
    else:
        char_visual_mode = str(char_data.get("visual_mode") or "").strip().lower() if isinstance(char_data, dict) else ""
        char_needs_realistic = (
            char_visual_mode in ("photorealistic_fictional", "self_photo")
            and asset_mode != "programmatic"
        )
        needs_realistic = bool(
            (style_data and style_data.get("ai_disclosure_default") == "realistic_synthetic")
            or char_needs_realistic
            or _REALISTIC_DISCLOSURE_TRIGGER_RE.search(f"{title} {topic} {' '.join(all_visuals)}")
        )
        if needs_realistic and disclosure != "realistic_synthetic":
            findings.append(
                _finding(
                    "QA-14",
                    "episode",
                    "Realistic human/news/finance/history style or topic requires ai_disclosure='realistic_synthetic'",
                    "Set brief_6slot.ai_disclosure to 'realistic_synthetic'.",
                )
            )

    # QA-15: Language parity across hook, narration, captions
    parity_corpus = " ".join([hook_tension] + all_narrations + all_captions)
    _check_language_parity(parity_corpus, language, "episode", findings)

    # GROWTH-01..03 advisories (WARN by default, ERROR when strict_growth=True)
    growth_sev = "ERROR" if strict_growth else "WARN"
    growth_lang = language if language in ("id", "en") else "id"
    s01_narration = str(scenes[0].get("narration") or "").strip() if scenes else ""
    hook_candidate = s01_narration or title
    hook_scene_id = str(scenes[0].get("scene_id") or "S01") if (scenes and s01_narration) else "episode"
    hook_res = score_hook_bilingual(hook_candidate, lang=growth_lang)
    if int(hook_res.get("score", 0)) < 50:
        breakers = ", ".join(hook_res.get("dealbreakers") or [])
        detail_suffix = f" (dealbreakers: {breakers})" if breakers else ""
        findings.append(
            _finding(
                "GROWTH-01",
                hook_scene_id,
                f"Opening hook scored {hook_res['score']}/100 ({hook_res['tier']}){detail_suffix}",
                "Front-load concrete stakes, specificity, or direct address without generic greetings/cliches.",
                severity=growth_sev,
            )
        )

    brief_parts = [
        str(brief.get(k) or "")
        for k in ("hook_tension", "audience_stakes", "core_twist", "proof_evidence", "payoff_loop")
    ]
    compliance_corpus = " ".join(p for p in ([title, topic] + brief_parts + all_narrations) if p.strip())
    if compliance_corpus:
        comp_res = audit_compliance(compliance_corpus, category="general", assets_dir=assets_dir)
        for cf in comp_res.get("findings") or []:
            rule_id = str(cf.get("rule_id") or "")
            if rule_id == "AFF-DISC-01":
                findings.append(
                    _finding(
                        "GROWTH-03",
                        "episode",
                        "Missing affiliate/paid disclosure despite affiliate trigger cues",
                        str(cf.get("suggestion") or "Add explicit disclosure such as #ad, #iklan, or #affiliate."),
                        severity=growth_sev,
                    )
                )
            else:
                findings.append(
                    _finding(
                        "GROWTH-02",
                        "episode",
                        f"Compliance advisory {rule_id} ({cf.get('domain')}): matched {cf.get('matched_text')!r} [{cf.get('status')}]",
                        str(cf.get("suggestion") or "Review and soften unverified or risky claims."),
                        severity=growth_sev,
                    )
                )

    # GROWTH-05: evidence-graded myth-claim scan (QA-SF03)
    if compliance_corpus:
        for hit in scan_myth_claims(compliance_corpus)["findings"]:
            if hit["status"] == "fail":
                findings.append(
                    _finding(
                        "GROWTH-05",
                        "episode",
                        f"Myth claim {hit['myth_id']}: {hit['matched_text']!r}",
                        hit["suggestion"],
                        severity=growth_sev,
                    )
                )

    findings.extend(scan_anti_laziness(episode, process_mode=process_mode))
    if resolve_directing_mode(episode) == "auto":
        findings.extend(evaluate_directing_gates(episode, host_batch=host_batch, fail_closed=True))
    else:
        findings.extend(_check_camera_vfx_sfx_gates(episode, host_batch=host_batch))

    error_count = sum(1 for f in findings if f["severity"] == "ERROR")
    warn_count = sum(1 for f in findings if f["severity"] != "ERROR")
    return {
        "episode_id": ep_id,
        "passed": error_count == 0,
        "error_count": error_count,
        "warn_count": warn_count,
        "findings": findings,
    }


def _check_camera_vfx_sfx_gates(
    episode: Dict[str, Any],
    host_batch: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """CAM/VFX/SFX gates. Manual opt-out stays advisory; missing mode is auto."""
    findings: List[Dict[str, Any]] = []
    scenes = [sc for sc in (episode.get("scenes") or []) if isinstance(sc, dict)]
    raw_mode = episode.get("improve_mode")
    improve_mode = str(raw_mode or "").strip().lower()
    explicit = raw_mode is not None and improve_mode in ("auto", "manual")
    auto = improve_mode == "auto" if explicit else False
    sev = "ERROR" if auto and len(scenes) >= 3 else "WARN"
    framing = str(episode.get("framing") or "")

    cameras = []
    for idx, sc in enumerate(scenes):
        cam = sc.get("camera") if isinstance(sc.get("camera"), dict) else {}
        cameras.append(cam)
        sid = str(sc.get("scene_id") or f"S{idx + 1:02d}")
        if explicit and auto and not (cam.get("shot_size") and cam.get("camera_angle") and cam.get("camera_height")):
            findings.append(
                _finding(
                    "CAM-03",
                    sid,
                    "Missing 3D shot grammar (shot_size/camera_angle/camera_height) in auto mode",
                    "Run camera_director.plan_shot_sequence or fill shot grammar fields.",
                    severity=sev,
                )
            )

    if framing != "faceless_topdown" and cameras:
        frontal = 0
        for cam in cameras:
            angle = str(cam.get("camera_angle") or "")
            height = str(cam.get("camera_height") or "eye_level")
            motion = str(cam.get("motion") or "")
            if angle == "frontal" and height in ("", "eye_level"):
                frontal += 1
            elif not angle and motion in ("static_lock_off", "static_breathing", "push_in_subtle"):
                frontal += 1
        if cameras and (frontal / float(len(cameras))) > 0.50:
            findings.append(
                _finding(
                    "CAM-01",
                    "episode",
                    f"Frontal eye-level monotony: {frontal}/{len(cameras)} scenes",
                    "Vary camera_angle and camera_height; keep frontal eye-level at or below 50%.",
                    severity=sev if explicit else "WARN",
                )
            )

    for idx in range(1, len(cameras)):
        prev = cameras[idx - 1]
        curr = cameras[idx]
        prev_pair = (str(prev.get("camera_angle") or ""), str(prev.get("shot_size") or ""))
        curr_pair = (str(curr.get("camera_angle") or ""), str(curr.get("shot_size") or ""))
        sid = str(scenes[idx].get("scene_id") or f"S{idx + 1:02d}")
        if prev_pair[0] and prev_pair[1] and prev_pair == curr_pair:
            findings.append(
                _finding(
                    "CAM-02",
                    sid,
                    f"Consecutive identical camera_angle/shot_size {curr_pair}",
                    "Change shot size or camera angle on the next cut.",
                    severity=sev if explicit else "WARN",
                )
            )
        cut_marker = str(curr.get("cut_marker") or "").strip()
        prev_axis = str(prev.get("axis_side") or "")
        curr_axis = str(curr.get("axis_side") or "")
        if (
            prev_axis in ("left_to_right", "right_to_left")
            and curr_axis in ("left_to_right", "right_to_left")
            and prev_axis != curr_axis
            and not cut_marker
            and curr_axis != "neutral"
            and prev_axis != "neutral"
        ):
            findings.append(
                _finding(
                    "CAM-04",
                    sid,
                    f"Unmotivated 180-degree axis flip {prev_axis} -> {curr_axis}",
                    "Keep axis_side continuous or set cut_marker / neutral bridge.",
                    severity=sev if explicit else "WARN",
                )
            )

    batch = host_batch if isinstance(host_batch, dict) else (
        episode.get("host_batch") if isinstance(episode.get("host_batch"), dict) else {}
    )
    items = batch.get("items") if isinstance(batch.get("items"), list) else []
    if explicit and auto and len(scenes) >= 2:
        for item in items:
            if not isinstance(item, dict):
                continue
            prompt = str(item.get("prompt") or "")
            if "background, camera, lighting" in prompt or "Lock first-frame identity, outfit, background, camera" in prompt:
                findings.append(
                    _finding(
                        "CAM-03",
                        str(item.get("target_id") or "episode"),
                        "S00 camera lock leaked across multi-shot prompts in auto mode",
                        "Lock identity/outfit/lighting and re-compose camera per shot.",
                        severity=sev,
                    )
                )

    vfx_plan = episode.get("vfx_plan") if isinstance(episode.get("vfx_plan"), list) else []
    motions = [str(item.get("camera_move") or "") for item in vfx_plan if isinstance(item, dict)]
    if not motions:
        motions = [str((sc.get("camera") or {}).get("motion") or "") for sc in scenes]
    for idx in range(2, len(motions)):
        if motions[idx] and motions[idx] == motions[idx - 1] == motions[idx - 2]:
            findings.append(
                _finding(
                    "VFX-01",
                    str(scenes[idx].get("scene_id") or f"S{idx + 1:02d}") if idx < len(scenes) else "episode",
                    f"Identical camera motion {motions[idx]!r} across 3 consecutive beats",
                    "Rotate motivated camera moves in auto mode.",
                    severity=sev if explicit else "WARN",
                )
            )
    if explicit and auto and len(scenes) >= 3:
        grades = [str(item.get("color_grade_id") or "") for item in vfx_plan if isinstance(item, dict)]
        transitions = [str(item.get("transition_in") or "") for item in vfx_plan if isinstance(item, dict)]
        if vfx_plan and (not any(grades) or (transitions and len(set(t for t in transitions if t and t != "none")) <= 1)):
            findings.append(
                _finding(
                    "VFX-02",
                    "episode",
                    "Missing color grade or flat uniform transitions in auto mode",
                    "Wire color_grades.json and beat-motivated xfade transitions.",
                    severity=sev,
                )
            )

    sfx_plan = episode.get("sfx_plan")
    if isinstance(sfx_plan, dict):
        sfx_scan = {k: v for k, v in sfx_plan.items() if k != "forbidden_sfx"}
        sfx_blob = str(sfx_scan) + " " + str(episode.get("sfx") or "")
    else:
        sfx_blob = str(sfx_plan or "") + " " + str(episode.get("sfx") or "")
    for sc in scenes:
        sfx_blob += " " + str(sc.get("sfx") or "")
    if contains_forbidden_sfx(sfx_blob):
        findings.append(
            _finding(
                "SFX-01",
                "episode",
                "forbidden_sfx leak (whoosh/glitch/bass_drop)",
                "Remove whoosh, glitch, and bass_drop from the SFX plan.",
                severity="ERROR",
            )
        )
    if explicit and auto and not isinstance(episode.get("sfx_plan"), dict):
        findings.append(
            _finding(
                "SFX-02",
                "episode",
                "Missing audio/SFX plan in auto mode",
                "Attach sfx_director.plan_sfx output on the episode.",
                severity=sev,
            )
        )
    return findings


def lint_publish_pack(
    text: str,
    language: str,
    ai_disclosure: str,
    title: str = "",
) -> List[Dict[str, Any]]:
    """Validate publish_pack.md copy against QA-01, QA-06, QA-10, QA-14, QA-15, and GROWTH-04/05."""
    findings: List[Dict[str, Any]] = []
    guard = TaintGuard()

    if title:
        _check_title_hygiene(title, findings)
    _check_slop(text, "publish_pack", findings)
    if title:
        _check_slop(title, "publish_pack", findings)

    _, hits = guard.scrub_untrusted_text(text)
    if hits:
        findings.append(
            _finding(
                "QA-10",
                "publish_pack",
                f"TaintGuard detected untrusted pattern(s) in publish pack: {', '.join(hits)}",
                "Remove prompt-injection or secret text from publish_pack.md.",
            )
        )

    if ai_disclosure in ("realistic_synthetic", "stylized_exempt") and not _PUBLISH_DISCLOSURE_RE.search(text or ""):
        findings.append(
            _finding(
                "QA-14",
                "publish_pack",
                "publish_pack.md missing AI disclosure notice required for AI content, including stylized_exempt",
                "Include an explicit AI-generated disclosure line and the platform AI-label checklist.",
            )
        )

    # Disclosure and the platform-label checklist are intentionally bilingual.
    parity_text = "\n".join(
        line
        for line in str(text or "").splitlines()
        if "QA-14" not in line and "AI label checklist" not in line and "Checklist label AI" not in line
    )
    _check_language_parity(parity_text, language, "publish_pack", findings)

    # GROWTH-04: Caption fold & hashtag hygiene advisory (WARN)
    raw_pp = str(text or "")
    caption_block: Optional[str] = None
    cap_match = re.search(
        r"(?:^|\n)##\s+(?:caption|social\s+copy|deskripsi)[^\n]*\n(.*?)(?=\n##\s+|\Z)",
        raw_pp,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if cap_match:
        caption_block = cap_match.group(1).strip()
    else:
        ig_sec = re.search(
            r"(?:^|\n)###\s+3\.\s+Instagram\s+Reels[^\n]*\n(.*?)(?=\n#{2,3}\s+|\Z)",
            raw_pp,
            flags=re.IGNORECASE | re.DOTALL,
        )
        if ig_sec:
            ig_line = re.search(
                r"(?:^|\n)-\s*(?:caption|keterangan)\s*:\s*(.+)",
                ig_sec.group(1),
                flags=re.IGNORECASE,
            )
            if ig_line:
                caption_block = ig_line.group(1).strip()
        if caption_block is None:
            any_line = re.search(
                r"(?:^|\n)-\s*(?:caption|keterangan)\s*:\s*(.+)",
                raw_pp,
                flags=re.IGNORECASE,
            )
            if any_line:
                caption_block = any_line.group(1).strip()

    if caption_block:
        fold_res = preview_caption_fold(caption_block, platform="instagram")
        if fold_res["total_chars"] > 125 or fold_res["hashtag_count"] > 5:
            reasons: List[str] = []
            if fold_res["total_chars"] > 125:
                reasons.append(f"length {fold_res['total_chars']} > 125 chars above IG fold")
            if fold_res["hashtag_count"] > 5:
                reasons.append(f"hashtags {fold_res['hashtag_count']} > 5")
            findings.append(
                _finding(
                    "GROWTH-04",
                    "publish_pack",
                    f"Caption fold/hashtag advisory: {'; '.join(reasons)}",
                    "Move the primary hook inside the first 125 characters and keep hashtags <= 5.",
                    severity="WARN",
                )
            )

    # GROWTH-05: evidence-graded myth-claim scan (QA-SF03, WARN in publish pack)
    for hit in scan_myth_claims(raw_pp)["findings"]:
        if hit["status"] == "fail":
            findings.append(
                _finding(
                    "GROWTH-05",
                    "publish_pack",
                    f"Myth claim {hit['myth_id']}: {hit['matched_text']!r}",
                    hit["suggestion"],
                    severity="WARN",
                )
            )
    return findings
