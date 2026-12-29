"""Configuration resolver and robust subset YAML parser for Muse7-Agency."""
import logging
import os
from pathlib import Path
from typing import Any, Dict, List, Optional


def _strip_inline_comment(line: str) -> str:
    in_single = False
    in_double = False
    escaped = False
    for idx, char in enumerate(line):
        if escaped:
            escaped = False
            continue
        if char == "\\":
            escaped = True
            continue
        if char == "'" and not in_double:
            in_single = not in_single
        elif char == '"' and not in_single:
            in_double = not in_double
        elif char == "#" and not in_single and not in_double:
            return line[:idx].rstrip()
    return line


def _parse_scalar(s: str) -> Any:
    s_low = s.lower()
    if s_low == "true":
        return True
    if s_low == "false":
        return False
    if s_low in ("null", "none", "~"):
        return None
    if (s.startswith('"') and s.endswith('"')) or (s.startswith("'") and s.endswith("'")):
        return s[1:-1]
    try:
        if "." in s:
            return float(s)
        return int(s)
    except ValueError:
        return s.strip("\"'")


def parse_simple_yaml(text: str) -> Dict[str, Any]:
    """Robust subset YAML parser supporting nested dicts, lists, bools, ints, floats, and strings."""
    lines = text.splitlines()
    i = 0
    n = len(lines)

    def parse_block(indent_level: int) -> Dict[str, Any]:
        nonlocal i
        block_dict: Dict[str, Any] = {}
        while i < n:
            raw_line = lines[i]
            if not raw_line.strip() or raw_line.lstrip().startswith("#"):
                i += 1
                continue

            cleaned_line = _strip_inline_comment(raw_line)
            if not cleaned_line.strip():
                i += 1
                continue

            stripped = cleaned_line.lstrip()
            indent = len(raw_line) - len(raw_line.lstrip())

            if indent < indent_level:
                break

            if ":" not in stripped:
                i += 1
                continue

            key, _, val_str = stripped.partition(":")
            key = key.strip()
            val_str = val_str.strip()
            i += 1

            if not val_str:
                while i < n and (not lines[i].strip() or lines[i].lstrip().startswith("#")):
                    i += 1

                if i < n:
                    next_stripped = lines[i].lstrip()
                    next_indent = len(lines[i]) - len(next_stripped)
                    if next_indent > indent and next_stripped.startswith("- "):
                        lst: List[Any] = []
                        while i < n:
                            curr_line = lines[i]
                            if not curr_line.strip() or curr_line.lstrip().startswith("#"):
                                i += 1
                                continue
                            curr_stripped = curr_line.lstrip()
                            curr_indent = len(curr_line) - len(curr_stripped)
                            if curr_indent <= indent:
                                break
                            if curr_stripped.startswith("- "):
                                item_val = _strip_inline_comment(curr_stripped[2:]).strip()
                                lst.append(_parse_scalar(item_val))
                                i += 1
                            else:
                                break
                        block_dict[key] = lst
                    else:
                        block_dict[key] = parse_block(indent + 1)
                else:
                    block_dict[key] = {}
            elif val_str.startswith("[") and val_str.endswith("]"):
                items = [item.strip().strip("\"'") for item in val_str[1:-1].split(",") if item.strip()]
                block_dict[key] = items
            else:
                block_dict[key] = _parse_scalar(val_str)
        return block_dict

    return parse_block(0)


class Muse7Config:
    """Resolved path and autonomy configuration for Muse7-Agency."""

    def __init__(self, home_override: Optional[Path] = None):
        self.home = Path(home_override) if home_override else Path(
            os.environ.get("MUSE7_HOME", Path(__file__).resolve().parent.parent)
        )
        self.data_dir = Path(os.environ.get("MUSE7_DATA_DIR", Path.home() / ".muse7"))
        self.skills_dir = Path(os.environ.get("MUSE7_SKILLS_DIR", self.home / "custom-skills"))
        self.user_skills_dir = Path(os.environ.get("MUSE7_USER_SKILLS_DIR", self.data_dir / "skills"))
        self.catalog_path = self.home / "registry" / "skill_catalog.json"
        self.connectors_dir = Path(os.environ.get("MUSE7_CONNECTORS_DIR", self.home / "connectors"))
        self.db_path = self.data_dir / "muse7.db"
        self.synonyms_path = self.home / "registry" / "synonyms_id_en.json"
        self.dead_ends_path = self.data_dir / "dead_ends.jsonl"

        self.tmp_dir = self.data_dir / "tmp"
        self.render_lock_path = self.data_dir / "render.lock"
        self.active_workers_path = self.data_dir / "active_workers.json"
        self.backups_dir = self.data_dir / "backups"
        self.characters_dir = self.data_dir / "characters"
        self.onboarding_state_path = self.data_dir / "onboarding.json"
        self.custom_catalog_path = self.data_dir / "custom_catalog.json"
        self.assets_dir = self.home / "assets"
        self.studio_dir = Path(os.environ.get("MUSE7_STUDIO_DIR", self.data_dir / "studio"))
        self.your_files_dir = Path(
            os.environ.get("MUSE7_YOUR_FILES_DIR", Path.home() / "workspace" / "your_files")
        )
        self.workspace_custom_skills_dir = Path(
            os.environ.get("MUSE7_WORKSPACE_SKILLS_DIR", Path.home() / "workspace" / "custom-skills")
        )

        self.ensure_runtime_dirs()

        autonomy_path = self.home / "autonomy.yaml"
        self.autonomy: Dict[str, Any] = {}
        if autonomy_path.exists():
            try:
                self.autonomy = parse_simple_yaml(autonomy_path.read_text(encoding="utf-8"))
            except Exception:
                self.autonomy = {}

    def ensure_runtime_dirs(self) -> None:
        """Create runtime directories and enforce 0o700 permissions on tmp_dir and backups_dir."""
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.tmp_dir.mkdir(parents=True, exist_ok=True)
        self.backups_dir.mkdir(parents=True, exist_ok=True)
        self.studio_dir.mkdir(parents=True, exist_ok=True)
        for priv_dir in (self.tmp_dir, self.backups_dir):
            try:
                os.chmod(priv_dir, 0o700)
            except OSError as exc:
                logging.getLogger(__name__).debug("Failed to chmod %s: %s", priv_dir, exc)

    def get_resource_limits(self) -> Dict[str, Any]:
        """Return effective resource governor and render limits."""
        defaults: Dict[str, Any] = {
            "rss_budget_mib": 235,
            "self_rss_target_mib": 40,
            "mem_abort_mib": 150,
            "mem_throttle_mib": 300,
            "mem_serial_mib": 600,
            "balloon_caution_mib": 4096,
            "psi_some_abort": 40.0,
            "psi_some_throttle": 15.0,
            "psi_some_serial": 3.0,
            "swap_abort_pct": 85.0,
            "nice_level": 10,
            "worker_threads": 1,
            "max_parallel_workers": 3,
            "mem_render_720p_mib": 430,
            "worker_timeout_s": 90,
            "render_scene_timeout_s": 60,
        }
        res = self.autonomy.get("resources", {})
        if isinstance(res, dict):
            defaults.update(res)
        # Muse keeps the 235 MiB worker cap. Larger non-Muse hosts may raise it.
        if not os.environ.get("MUSE7_CONSTRAINED"):
            try:
                mem_total_mib = 0.0
                with open("/proc/meminfo", "r", encoding="utf-8") as fh:
                    for line in fh:
                        if line.startswith("MemTotal:"):
                            mem_total_mib = float(line.split()[1]) / 1024.0
                            break
                if mem_total_mib >= 4096:
                    defaults["rss_budget_mib"] = max(float(defaults.get("rss_budget_mib") or 235), 768.0)
            except (OSError, ValueError, IndexError):
                pass
        return defaults

    def get_execution_policy(self) -> Dict[str, Any]:
        """Return mandatory ultrathink policy. Always on, even if autonomy.yaml omits it."""
        raw = self.autonomy.get("execution_policy", {})
        passes = 3
        if isinstance(raw, dict):
            try:
                parsed = int(raw.get("max_persistence_passes", 3))
                if parsed >= 1:
                    passes = parsed
            except (TypeError, ValueError):
                passes = 3
        return {
            "thinking_mode": "ultrathink_persistent",
            "mandatory_ultrathink": True,
            "allow_lazy_shortcuts": False,
            "allow_shortcuts": False,
            "anti_laziness": True,
            "require_full_verification_before_done": True,
            "max_persistence_passes": passes,
            "required_gates": ["plan", "lint", "critic", "verify"],
            "persistence_directive": (
                "Ultrathink persistently. Do not stop at drafts, TODO, TBD, or placeholders. "
                "Finish plan, lint, critic, and FactGate verify before declaring done."
            ),
        }


IMPROVE_MODES = ("auto", "manual")
CINEMATIC_INTENSITIES = ("brutal", "cinematic", "subtle")
_DEFAULT_IMPROVE_MODE = "auto"
_DEFAULT_CINEMATIC_INTENSITY = "brutal"


def _normalize_choice(value: Optional[str], allowed: tuple, default: str) -> str:
    clean = str(value or "").strip().lower()
    if clean in allowed:
        return clean
    return default


def _read_onboarding_improve_fields(data_dir: Optional[Path] = None) -> Dict[str, str]:
    root = Path(data_dir) if data_dir is not None else Path(
        os.environ.get("MUSE7_DATA_DIR", Path.home() / ".muse7")
    )
    path = root / "onboarding.json"
    if not path.is_file():
        return {}
    try:
        import json

        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(raw, dict):
        return {}
    out: Dict[str, str] = {}
    if raw.get("improve_mode"):
        out["improve_mode"] = str(raw.get("improve_mode"))
    if raw.get("cinematic_intensity"):
        out["cinematic_intensity"] = str(raw.get("cinematic_intensity"))
    draft = raw.get("draft") if isinstance(raw.get("draft"), dict) else {}
    if not out.get("improve_mode") and draft.get("improve_mode"):
        out["improve_mode"] = str(draft.get("improve_mode"))
    if not out.get("cinematic_intensity") and draft.get("cinematic_intensity"):
        out["cinematic_intensity"] = str(draft.get("cinematic_intensity"))
    return out


def resolve_improve_mode(
    cli_value: Optional[str] = None,
    episode_value: Optional[str] = None,
    data_dir: Optional[Path] = None,
) -> str:
    """Resolve improve_mode: CLI > episode/plan > env > onboarding.json > auto."""
    if str(cli_value or "").strip().lower() in IMPROVE_MODES:
        return str(cli_value).strip().lower()
    if str(episode_value or "").strip().lower() in IMPROVE_MODES:
        return str(episode_value).strip().lower()
    env_val = str(os.environ.get("MUSE7_IMPROVE_MODE") or "").strip().lower()
    if env_val in IMPROVE_MODES:
        return env_val
    onboard = _read_onboarding_improve_fields(data_dir)
    return _normalize_choice(onboard.get("improve_mode"), IMPROVE_MODES, _DEFAULT_IMPROVE_MODE)


def resolve_cinematic_intensity(
    cli_value: Optional[str] = None,
    episode_value: Optional[str] = None,
    data_dir: Optional[Path] = None,
) -> str:
    """Resolve cinematic_intensity: CLI > episode/plan > env > onboarding.json > brutal."""
    if str(cli_value or "").strip().lower() in CINEMATIC_INTENSITIES:
        return str(cli_value).strip().lower()
    if str(episode_value or "").strip().lower() in CINEMATIC_INTENSITIES:
        return str(episode_value).strip().lower()
    env_val = str(os.environ.get("MUSE7_CINEMATIC_INTENSITY") or "").strip().lower()
    if env_val in CINEMATIC_INTENSITIES:
        return env_val
    onboard = _read_onboarding_improve_fields(data_dir)
    return _normalize_choice(
        onboard.get("cinematic_intensity"),
        CINEMATIC_INTENSITIES,
        _DEFAULT_CINEMATIC_INTENSITY,
    )


def load_config(home_override: Optional[Path] = None) -> Muse7Config:
    """Instantiate and return a resolved Muse7Config."""
    return Muse7Config(home_override)
