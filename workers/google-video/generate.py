#!/usr/bin/env python3
"""Google AI video worker for SSRAM7A.

Official google-genai SDK. Default cost-efficient path is Gemini Omni Flash
(`gemini-omni-1.2-flash`) via GEMINI_API_KEY. Cinematic path is Vertex AI
Veo 3.1. `--dry-run` never makes network calls. Deprecated Veo preview IDs
are rejected against the Gemini Developer API.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

OMNI_MODEL = "gemini-omni-1.2-flash"
VEO_MODEL = "veo-3.1-generate-001"
VEO_LITE_MODEL = "veo-3.1-lite-generate-001"
VEO_FAST_MODEL = "veo-3.1-fast-generate-001"

PROVIDERS = ("google-omni", "google-veo", "google-flow-free")
OMNI_ASPECTS = ("9:16", "16:9", "1:1")
VEO_ASPECTS = ("9:16", "16:9")
OMNI_RESOLUTIONS = ("360p", "720p", "1080p", "4k")
VEO_RESOLUTIONS = ("720p", "1080p", "4k")
OMNI_DURATIONS = tuple(range(3, 16))
VEO_DURATIONS = (4, 6, 8)

DEAD_PREFIXES = ("veo-2.0-", "veo-3.0-")
DEAD_EXACT = {
    "veo-2.0-generate-001",
    "veo-3.0-generate-001",
    "veo-3.0-fast-generate-001",
    "veo-3.1-generate-preview",
    "veo-3.1-fast-generate-preview",
    "veo-3.1-lite-generate-preview",
}

OMNI_RATES = {"360p": 0.023, "720p": 0.07, "1080p": 0.104, "4k": 0.209}
VEO_RATES = {
    ("veo-3.1-lite-generate-001", "720p"): 0.05,
    ("veo-3.1-lite-generate-001", "1080p"): 0.08,
    ("veo-3.1-fast-generate-001", "720p"): 0.10,
    ("veo-3.1-fast-generate-001", "1080p"): 0.12,
    ("veo-3.1-generate-001", "720p"): 0.40,
    ("veo-3.1-generate-001", "1080p"): 0.40,
    ("veo-3.1-generate-001", "4k"): 0.40,
}

COST_CLASS = {
    "google-omni": "Kredit API",
    "google-veo": "Kredit API",
    "google-flow-free": "Gratis Kuota Harian/Promo",
}


def data_dir() -> Path:
    env = os.environ.get("SSRAM_DATA_DIR")
    if env:
        return Path(env)
    return Path.home() / ".ssram"


def tmp_dir() -> Path:
    override = os.environ.get("TMPDIR")
    data_tmp = data_dir() / "tmp"
    if override and Path(override).name == "tmp" and Path(override).resolve() != Path("/tmp"):
        p = Path(override)
    else:
        p = data_tmp
    p.mkdir(parents=True, exist_ok=True)
    os.environ["TMPDIR"] = str(p)
    os.environ["TMP"] = str(p)
    os.environ["TEMP"] = str(p)
    return p


def emit(payload: Dict[str, Any], code: int = 0) -> int:
    sys.stdout.write(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    return code


def sdk_available() -> Tuple[bool, str]:
    try:
        import google.genai  # noqa: F401

        return True, ""
    except Exception as exc:  # pragma: no cover - import probe
        return False, str(exc)


def health_payload() -> Dict[str, Any]:
    sdk_ok, sdk_err = sdk_available()
    key = bool(os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY"))
    vertex = bool(os.environ.get("GOOGLE_CLOUD_PROJECT"))
    status = "ok" if sdk_ok and (key or vertex) else "optional_missing_sdk"
    return {
        "ok": True,
        "status": status,
        "google_video": status,
        "google_genai": sdk_ok,
        "gemini_api_key": key,
        "vertex_project": vertex,
        "sdk_error": sdk_err,
        "worker": "workers/google-video",
        "default_provider": "google-omni",
        "default_model": OMNI_MODEL,
    }


def is_dead_gemini_model(model: str) -> bool:
    m = (model or "").strip().lower()
    if not m:
        return False
    if m in DEAD_EXACT:
        return True
    return m.startswith(DEAD_PREFIXES)


def dead_endpoint_error(model: str) -> str:
    return (
        f"dead endpoint: {model} was shut down on the Gemini Developer API "
        f"(GEMINI_API_KEY) on 2026-10-22. Use --provider google-omni "
        f"(model {OMNI_MODEL}) or --provider google-veo with Vertex AI "
        f"({VEO_MODEL} / {VEO_LITE_MODEL})."
    )


def default_model(provider: str, lite: bool = False) -> str:
    if provider == "google-veo":
        return VEO_LITE_MODEL if lite else VEO_MODEL
    if provider == "google-omni":
        return OMNI_MODEL
    return ""


def estimate_usd(provider: str, model: str, duration: int, resolution: str) -> float:
    if provider == "google-flow-free":
        return 0.0
    if provider == "google-omni":
        return round(OMNI_RATES.get(resolution, 0.07) * duration, 4)
    rate = VEO_RATES.get((model, resolution), 0.40 if "lite" not in model else 0.05)
    return round(rate * duration, 4)


def clips_path(project: Optional[str], out: Optional[str]) -> Path:
    if out:
        return Path(out)
    if project:
        return Path(project) / "clips" / "google-video.mp4"
    return data_dir() / "tmp" / "google-video" / "google-video.mp4"


def validate(args: argparse.Namespace) -> Dict[str, Any]:
    provider = (args.provider or "google-omni").strip().lower().replace("_", "-")
    aliases = {
        "omni": "google-omni",
        "gemini-omni": "google-omni",
        "veo": "google-veo",
        "vertex": "google-veo",
        "flow": "google-flow-free",
        "vids": "google-flow-free",
        "google-flow": "google-flow-free",
    }
    provider = aliases.get(provider, provider)
    if provider not in PROVIDERS:
        raise ValueError(
            f"unknown provider {args.provider!r} (use google-omni|google-veo|google-flow-free)"
        )

    model = (args.model or "").strip() or default_model(provider, lite=bool(args.lite))
    using_gemini_api = provider == "google-omni" or (
        provider != "google-veo" and bool(os.environ.get("GEMINI_API_KEY"))
    )
    # Always reject dead Veo IDs on the Gemini Developer API path.
    if is_dead_gemini_model(model) and (provider != "google-veo" or using_gemini_api or args.api == "gemini"):
        raise ValueError(dead_endpoint_error(model))
    if provider == "google-omni" and model.startswith("veo-"):
        raise ValueError(dead_endpoint_error(model) if is_dead_gemini_model(model) else (
            f"{model} is not valid for --provider google-omni; use {OMNI_MODEL} "
            f"or --provider google-veo (Vertex AI)."
        ))
    if provider == "google-veo" and is_dead_gemini_model(model):
        raise ValueError(dead_endpoint_error(model))

    duration = int(args.duration)
    aspect = args.aspect_ratio
    resolution = (args.resolution or ("720p" if provider != "google-omni" else "720p")).lower()
    if resolution == "4K":
        resolution = "4k"

    if provider == "google-omni":
        if duration not in OMNI_DURATIONS:
            raise ValueError("google-omni duration must be an integer 3–15 seconds")
        if aspect not in OMNI_ASPECTS:
            raise ValueError("google-omni aspect ratio must be 9:16|16:9|1:1")
        if resolution not in OMNI_RESOLUTIONS:
            raise ValueError("google-omni resolution must be 360p|720p|1080p|4k")
        if model != OMNI_MODEL:
            raise ValueError(f"google-omni model must be {OMNI_MODEL}")
    elif provider == "google-veo":
        if duration not in VEO_DURATIONS:
            raise ValueError("google-veo duration must be 4, 6, or 8 seconds")
        if aspect not in VEO_ASPECTS:
            raise ValueError("google-veo aspect ratio must be 9:16|16:9")
        if resolution not in VEO_RESOLUTIONS:
            raise ValueError("google-veo resolution must be 720p|1080p|4k")
        allowed = {VEO_MODEL, VEO_LITE_MODEL, VEO_FAST_MODEL}
        if model not in allowed:
            raise ValueError(f"google-veo model must be one of {sorted(allowed)}")
        refs = list(args.ref_image or [])
        if len(refs) > 3:
            raise ValueError("google-veo accepts at most 3 --ref-image files")
        if refs and (args.first_frame or args.last_frame):
            raise ValueError("reference images and first/last frame are mutually exclusive")
        if args.last_frame and not args.first_frame:
            raise ValueError("--last-frame requires --first-frame")
    else:
        duration = duration if duration > 0 else 8

    prompt = (args.prompt or "").strip()
    if provider != "google-flow-free" and not prompt and not args.health:
        raise ValueError("--prompt is required unless --health or --provider google-flow-free")

    target = clips_path(args.project, args.out)
    payload: Dict[str, Any] = {
        "ok": True,
        "dry_run": bool(args.dry_run),
        "provider": provider,
        "cost_class": COST_CLASS[provider],
        "model": model,
        "api": "gemini-developer" if provider == "google-omni" else (
            "vertex-ai" if provider == "google-veo" else "import-local"
        ),
        "prompt": prompt,
        "duration_seconds": duration,
        "aspect_ratio": aspect,
        "resolution": resolution,
        "generate_audio": bool(args.audio),
        "estimated_cost_usd": estimate_usd(provider, model, duration, resolution),
        "clips_path": str(target),
        "render_next": "ssram render --engine ai-video --provider "
        + provider
        + " --project <dir> --audio <wav>",
    }
    if args.edit_prompt:
        payload["edit_prompt"] = args.edit_prompt
        payload["multi_turn_edit"] = True
    if args.first_frame:
        payload["first_frame"] = args.first_frame
    if args.last_frame:
        payload["last_frame"] = args.last_frame
    if args.ref_image:
        payload["ref_images"] = list(args.ref_image)
    if args.extend:
        payload["extend"] = args.extend
    if provider == "google-omni":
        payload["request"] = {
            "model": OMNI_MODEL,
            "api_version": "v1beta",
            "input": prompt if not args.edit_prompt else [
                {"type": "text", "text": prompt},
            ],
            "response_format": {
                "type": "video",
                "duration": f"{duration}s",
                "resolution": resolution,
                "aspect_ratio": aspect if aspect != "1:1" else "9:16",
            },
        }
        if aspect == "1:1":
            payload["aspect_ratio_note"] = (
                "Gemini Omni Flash documents 9:16 and 16:9; 1:1 is accepted here "
                "and generated as 9:16 for a later square crop in ssram render."
            )
            payload["request"]["response_format"]["aspect_ratio"] = "9:16"
        if args.edit_prompt:
            payload["request"]["edit_prompt"] = args.edit_prompt
            payload["request"]["previous_interaction"] = True
    elif provider == "google-veo":
        payload["request"] = {
            "model": model,
            "prompt": prompt,
            "config": {
                "aspect_ratio": aspect,
                "resolution": resolution,
                "duration_seconds": duration,
                "generate_audio": bool(args.audio),
                "number_of_videos": 1,
            },
        }
        if args.first_frame:
            payload["request"]["image"] = args.first_frame
        if args.last_frame:
            payload["request"]["config"]["last_frame"] = args.last_frame
        if args.ref_image:
            payload["request"]["config"]["reference_images"] = list(args.ref_image)
        if args.extend:
            payload["request"]["extend"] = args.extend
    else:
        payload["request"] = {
            "import_from": str(Path(args.project) / "clips") if args.project else "clips/",
            "note": (
                "Zero-cost hybrid: download Google Flow / Vids MP4s into clips/, "
                "then ssram render. No API call."
            ),
        }
        payload["estimated_cost_usd"] = 0.0
    return payload


def _image_from_path(path: str) -> Any:
    from google.genai import types

    p = Path(path)
    mime = "image/png" if p.suffix.lower() == ".png" else "image/jpeg"
    if str(path).startswith("gs://"):
        return types.Image(gcs_uri=path, mime_type=mime)
    return types.Image.from_file(location=str(p))


def generate_omni(plan: Dict[str, Any]) -> Dict[str, Any]:
    sdk_ok, err = sdk_available()
    if not sdk_ok:
        raise RuntimeError(f"google-genai SDK missing: {err}. pip install google-genai")
    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not key:
        raise RuntimeError("GEMINI_API_KEY is required for --provider google-omni")
    from google import genai

    client = genai.Client(api_key=key, http_options={"api_version": "v1beta"})
    req = plan["request"]
    kwargs: Dict[str, Any] = {
        "model": req["model"],
        "input": req["input"],
        "response_format": req["response_format"],
    }
    if plan.get("edit_prompt"):
        kwargs["input"] = plan["edit_prompt"]
        if plan.get("previous_interaction_id"):
            kwargs["previous_interaction_id"] = plan["previous_interaction_id"]
    interaction = client.interactions.create(**kwargs)
    video = getattr(interaction, "output_video", None)
    data = getattr(video, "data", None) if video is not None else None
    if not data:
        raise RuntimeError("Omni response missing output_video")
    import base64

    raw = base64.b64decode(data) if isinstance(data, str) else data
    dest = Path(plan["clips_path"])
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(raw)
    plan["wrote"] = str(dest)
    plan["interaction_id"] = getattr(interaction, "id", "")
    return plan


def generate_veo(plan: Dict[str, Any]) -> Dict[str, Any]:
    sdk_ok, err = sdk_available()
    if not sdk_ok:
        raise RuntimeError(f"google-genai SDK missing: {err}. pip install google-genai")
    project = os.environ.get("GOOGLE_CLOUD_PROJECT")
    if not project:
        raise RuntimeError("GOOGLE_CLOUD_PROJECT is required for --provider google-veo (Vertex AI)")
    location = os.environ.get("GOOGLE_CLOUD_LOCATION") or "global"
    from google import genai
    from google.genai.types import GenerateVideosConfig, VideoGenerationReferenceImage

    client = genai.Client(vertexai=True, project=project, location=location)
    cfg_kwargs: Dict[str, Any] = dict(plan["request"]["config"])
    last_frame = cfg_kwargs.pop("last_frame", None)
    refs = cfg_kwargs.pop("reference_images", None)
    if last_frame:
        cfg_kwargs["last_frame"] = _image_from_path(last_frame)
    if refs:
        cfg_kwargs["reference_images"] = [
            VideoGenerationReferenceImage(image=_image_from_path(p), reference_type="asset")
            for p in refs
        ]
    gen_kwargs: Dict[str, Any] = {
        "model": plan["model"],
        "prompt": plan["prompt"],
        "config": GenerateVideosConfig(**cfg_kwargs),
    }
    if plan.get("first_frame"):
        gen_kwargs["image"] = _image_from_path(plan["first_frame"])
    if plan.get("extend"):
        gen_kwargs["video"] = plan["extend"]
    operation = client.models.generate_videos(**gen_kwargs)
    import time

    while not operation.done:
        time.sleep(10)
        operation = client.operations.get(operation)
    result = operation.result or operation.response
    videos = getattr(result, "generated_videos", None) or []
    if not videos:
        raise RuntimeError("Veo response missing generated_videos")
    video = videos[0].video
    dest = Path(plan["clips_path"])
    dest.parent.mkdir(parents=True, exist_ok=True)
    raw = getattr(video, "video_bytes", None)
    if raw:
        dest.write_bytes(raw)
    else:
        client.files.download(file=video, destination=str(dest))
    plan["wrote"] = str(dest)
    return plan


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="SSRAM7A Google AI video worker")
    p.add_argument("--provider", default="google-omni", help="google-omni|google-veo|google-flow-free")
    p.add_argument("--prompt", default="", help="generation prompt")
    p.add_argument("--edit-prompt", default="", help="optional multi-turn Omni edit prompt")
    p.add_argument("--previous-interaction-id", default="", help="Omni multi-turn interaction id")
    p.add_argument("--model", default="", help="override model id")
    p.add_argument("--lite", action="store_true", help="use veo-3.1-lite-generate-001")
    p.add_argument("--duration", type=int, default=8, help="clip duration seconds")
    p.add_argument("--aspect-ratio", default="9:16", help="9:16|16:9|1:1")
    p.add_argument("--resolution", default="720p", help="360p|720p|1080p|4k")
    p.add_argument("--audio", dest="audio", action="store_true", default=True, help="native audio on")
    p.add_argument("--no-audio", dest="audio", action="store_false", help="native audio off")
    p.add_argument("--first-frame", default="", help="Veo first frame image")
    p.add_argument("--last-frame", default="", help="Veo last frame image")
    p.add_argument("--ref-image", action="append", default=[], help="Veo reference asset image (max 3)")
    p.add_argument("--extend", default="", help="Veo source video to extend")
    p.add_argument("--project", default="", help="SSRAM project dir (clips/ output)")
    p.add_argument("--out", default="", help="explicit output mp4 path")
    p.add_argument("--api", default="", help="gemini|vertex (guardrail override)")
    p.add_argument("--dry-run", action="store_true", help="print payload, no network")
    p.add_argument("--health", action="store_true", help="SDK/key probe for ssram check")
    p.add_argument("--json", action="store_true", help="JSON output (always on)")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    tmp_dir()
    args = build_parser().parse_args(argv)
    if args.health:
        return emit(health_payload(), 0)
    try:
        plan = validate(args)
    except ValueError as exc:
        return emit({"ok": False, "error": str(exc), "dry_run": bool(args.dry_run)}, 2)
    if args.previous_interaction_id:
        plan["previous_interaction_id"] = args.previous_interaction_id
    if args.dry_run:
        plan["network"] = False
        return emit(plan, 0)
    try:
        if plan["provider"] == "google-omni":
            plan = generate_omni(plan)
        elif plan["provider"] == "google-veo":
            plan = generate_veo(plan)
        else:
            clips = Path(plan["request"]["import_from"])
            found = sorted(clips.glob("*.mp4")) if clips.is_dir() else []
            if not found:
                raise RuntimeError(
                    f"google-flow-free requires downloaded MP4 clips in {clips}; "
                    "then run ssram render --engine ai-video --provider google-flow-free"
                )
            plan["imported"] = [str(p) for p in found]
        plan["network"] = plan["provider"] != "google-flow-free"
        return emit(plan, 0)
    except Exception as exc:
        return emit({"ok": False, "error": str(exc), "provider": plan.get("provider")}, 1)


if __name__ == "__main__":
    sys.exit(main())
