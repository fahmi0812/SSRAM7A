---
name: Reels Postmortem
description: Post-launch Instagram Reels diagnostics (1h/3h/24h/48h), edit-only hook rescue with 0–3s beat map, archetypes, QA gate, Trial Reels A/B testing, and Insights handoff.
---

# Reels Postmortem

Load on demand after publishing a Reel or when diagnosing low retention/engagement.

Full portable playbook: `docs/playbooks/08-reels-post-launch-diagnostics.md`.

## Quick workflow

1. **Collect Insights at `1h`, `3h`, `24h`, `48h`** using Playbook 08 §6 (verbatim numbers, `N/A` if missing, screenshots of Summary/Retention/Sources, note Web vs App/Connector). Never judge before 24h and never delete/repost a live Reel to "reset" it.
2. **Run the decision tree (Playbook 08 §2)**: separate **Distribution** (`% non-followers`, Reels tab/Explore), **Hook & Retention** (skip rate `<3s`, watch time % — Meta notes `>50%` aids discovery), and **Engagement** (rough heuristic `~2–5%` likes/views, DM shares, saves, follows).
3. **If distribution is OK but 0–3s hook fails**, apply **Playbook 08 §4 / §4.1 / §4.2** (edit-only rescue = 0 credits):
   - **Timing & audio**: first spoken syllable at `0.15–0.20s`, max gap `<=0.3s` in `0–5s`, sharp SFX/music hit at `0.0–0.2s`, tail `~0.6s`, runtime `22–45s` (`standalone`).
   - **Frame 1 & text**: face close-up + active motion + conflict clue (outer hook + heart hook), 100%-opacity bold-white **4–8 word (`<=2` line) conflict trigger** (never title) inside the universal `1080×1920` safe zone (`top >=288px, bottom >=672px, left >=65px, right >=205px`), legible muted.
   - **Archetypes & safety**: pick 1 of 7 microdrama archetypes (Humiliation, Non-Graphic Shock, Betrayal Reveal, Hidden-Status Dramatic Irony, Countdown, Flash-Forward, Ep.2+ Cliffhanger Payoff); keep non-graphic/platform-safe (no real injury). Ask approval before spending credits to regenerate an opener.
   - **Cliffhanger, QA & A/B**: end on 1 unclosed question (optional loop), pass all 8 QA checks (§4.2.E), test 2–3 hooks via **Trial Reels** (auto-share OFF) once `>=200` followers, keep old master + text-free export in `STATE.json`, enable Instagram's AI label, and verify against baseline (`46.4%` skip / `6s` avg on `27.4s`).
4. **Benchmark runtime & cadence (Playbook 08 §5)**: `15–45s` sweet spot (median `~30s`), tighten cadence to 1–4 days (or 1–2/day for rescued backlog) once a format hits.

Pack: trend. Tags: reels insights diagnostics postmortem retention hook benchmark.
