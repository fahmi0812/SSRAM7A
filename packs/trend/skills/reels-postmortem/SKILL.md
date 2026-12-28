---
name: Reels Postmortem
description: Post-launch Instagram Reels diagnostics (1h/3h/24h/48h), edit-only hook rescue, public cadence benchmarks, and agent Insights handoff template.
---

# Reels Postmortem

Load on demand after publishing a Reel or when diagnosing low retention/engagement.

Full portable playbook: `docs/playbooks/08-reels-post-launch-diagnostics.md`.

## Quick workflow

1. **Collect Insights at `1h`, `3h`, `24h`, `48h`** using the standardized template in Playbook 08 §6 (verbatim numbers, `N/A` if missing, screenshots of Summary/Retention/Sources, record source if Web vs App/Connector). Never judge before 24h and never delete/repost a live Reel to "reset" it.
2. **Run the decision tree (Playbook 08 §2)**: separate **Distribution** (`% non-followers`, Reels tab/Explore split), **Hook & Retention** (skip rate before 3s, `avg watch ÷ duration`), and **Engagement** (rough heuristic ~2–5% likes/views, DM shares, saves, follows).
3. **If distribution is OK but 0–3s hook fails**, apply the **Hook Re-Edit Protocol (Playbook 08 §4)** to unposted backlog episodes (edit-only, zero credits): cold open at 0–1s, frame-1 text hook, cut slow beats in 0–5s, keep 22–45s, post rescued backlog at 1–2/day.
4. **Benchmark runtime & cadence (Playbook 08 §5)**: under ~45s sweet spot (median ~30s), tighten cadence to 1–4 days once a format hits.

Pack: trend. Tags: reels insights diagnostics postmortem retention hook benchmark.
