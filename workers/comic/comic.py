#!/usr/bin/env python3
"""CLI for the readable-comic worker. Headless, CPU-only, no image API."""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from export import build_exports
from placeholder import write_character_refs, write_project_art
from prompt_pack import build_prompt_pack
from script import RENDER_STYLES, ScriptError, load_project, set_render_style
from spec import check_export_tree, check_target


def _print(payload, as_json: bool) -> None:
    if as_json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        if payload.get("ok") is False:
            print("FAIL")
            for issue in payload.get("issues") or []:
                print("-", issue)
        else:
            print(json.dumps(payload, indent=2, ensure_ascii=False))


def cmd_validate(args) -> int:
    try:
        project = load_project(Path(args.project), require_art=not args.allow_missing_art)
    except ScriptError as exc:
        _print({"ok": False, "issues": [str(exc)]}, args.json)
        return 1
    _print(
        {
            "ok": True,
            "title": project["title"],
            "style": project["render_style"],
            "panels": len(project["panels"]),
            "pages": len(project["pages"]),
            "characters": sorted(project["library"]),
        },
        args.json,
    )
    return 0


def cmd_prompts(args) -> int:
    project = load_project(Path(args.project), require_art=False)
    pack = build_prompt_pack(project, style=args.style or project["render_style"])
    out = Path(args.out) if args.out else Path(args.project) / "prompt_pack.json"
    out.write_text(json.dumps(pack, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    _print({"ok": True, "out": str(out), "panels": len(pack["panels"])}, args.json)
    return 0


def cmd_placeholders(args) -> int:
    project = load_project(Path(args.project), require_art=False)
    write_character_refs(project)
    write_project_art(project, overwrite=args.overwrite)
    _print({"ok": True, "project": args.project}, args.json)
    return 0


def cmd_build(args) -> int:
    project_dir = Path(args.project)
    if args.placeholders:
        project = load_project(project_dir, require_art=False)
        write_character_refs(project)
        write_project_art(project, overwrite=False)
    project = load_project(project_dir, require_art=True)
    style = args.style or project["render_style"]
    if style not in RENDER_STYLES:
        _print({"ok": False, "issues": [f"unknown style {style}"]}, args.json)
        return 1
    out = Path(args.out) if args.out else project_dir / "export" / style
    try:
        report = build_exports(project, style, out)
    except Exception as exc:
        _print({"ok": False, "issues": [str(exc)]}, args.json)
        return 1
    report["out"] = str(out)
    _print(report, args.json)
    return 0 if report.get("ok") else 1


def cmd_convert(args) -> int:
    set_render_style(Path(args.project), args.to)
    args.style = args.to
    return cmd_build(args)


def cmd_check(args) -> int:
    path = Path(args.path)
    if args.target == "all":
        report = check_export_tree(path)
    else:
        report = check_target(path, args.target)
    _print(report, args.json)
    return 0 if report.get("ok") else 1


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="SSRAM readable-comic engine")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("validate")
    p.add_argument("--project", required=True)
    p.add_argument("--allow-missing-art", action="store_true")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_validate)

    p = sub.add_parser("prompts")
    p.add_argument("--project", required=True)
    p.add_argument("--style", default="")
    p.add_argument("--out", default="")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_prompts)

    p = sub.add_parser("placeholders")
    p.add_argument("--project", required=True)
    p.add_argument("--overwrite", action="store_true")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_placeholders)

    p = sub.add_parser("build")
    p.add_argument("--project", required=True)
    p.add_argument("--style", default="")
    p.add_argument("--out", default="")
    p.add_argument("--placeholders", action="store_true")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_build)

    p = sub.add_parser("convert")
    p.add_argument("--project", required=True)
    p.add_argument("--to", required=True, choices=RENDER_STYLES)
    p.add_argument("--out", default="")
    p.add_argument("--placeholders", action="store_true")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_convert)

    p = sub.add_parser("check")
    p.add_argument("--path", required=True)
    p.add_argument("--target", default="all")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_check)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except ScriptError as exc:
        _print({"ok": False, "issues": [str(exc)]}, getattr(args, "json", False))
        return 1


if __name__ == "__main__":
    sys.exit(main())
