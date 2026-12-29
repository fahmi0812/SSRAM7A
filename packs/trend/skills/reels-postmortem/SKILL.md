---
name: Reels Postmortem
description: Post-launch Instagram Reels diagnostics (1h/3h/24h/48h), edit-only hook rescue with timing spec, public cadence benchmarks, and agent Insights handoff template.
---

# Reels Postmortem

Load on demand after publishing a Reel or when diagnosing low retention/engagement.

Full portable playbook: `docs/playbooks/08-reels-post-launch-diagnostics.md`.

## Quick workflow

1. **Collect Insights at `1h`, `3h`, `24h`, `48h`** using the standardized template in Playbook 08 §6 (verbatim numbers, `N/A` if missing, screenshots of Summary/Retention/Sources, record source if Web vs App/Connector). Never judge before 24h and never delete/repost a live Reel to "reset" it.
2. **Run the decision tree (Playbook 08 §2)**: separate **Distribution** (`% non-followers`, Reels tab/Explore split), **Hook & Retention** (skip rate before 3s, `avg watch ÷ duration`), and **Engagement** (rough heuristic ~2–5% likes/views, DM shares, saves, follows).
3. **If distribution is OK but 0–3s hook fails**, apply the **Hook Re-Edit Protocol & Timing Spec (Playbook 08 §4 / §4.1)** to unposted backlog episodes (edit-only, 0 credits):
   - **Diagnose**: first word `>=1s`, title-only or slow fade-in text, dead air `>1s` in `0–5s`.
   - **Targets**: first spoken line at `0.15–0.20s`, max gap `~0.3s` in `0–5s`, tail trimmed to `~0.6s`, runtime `22–45s`.
   - **Text & opener**: short bold-white conflict trigger (never episode title) at full opacity on frame 1 in the target audience's language; **start mid-conflict, explain later** — open on a 0–1s action or non-graphic, platform-safe physical conflict beat (no real injury) rather than a static medium shot (regenerating 1 shot/episode costs credits; ask approval first).
   - **Hygiene & upload**: keep old master intact, export a text-free version, log versions in `STATE.json`, turn on Instagram's AI label before upload, and verify `1h/3h/24h` skip rate & avg watch against baseline (ref: `46.4%` skip / `6s` avg on `27.4s`).
4. **Benchmark runtime & cadence (Playbook 08 §5)**: under ~45s sweet spot (median ~30s), tighten cadence to 1–4 days (or 1–2/day for rescued backlog) once a format hits.

Pack: trend. Tags: reels insights diagnostics postmortem retention hook benchmark.
