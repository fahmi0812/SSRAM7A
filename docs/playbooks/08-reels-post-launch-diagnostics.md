# Playbook 08 — Reels Post-Launch Diagnostics, Hook Rescue & Insights Handoff

Portable, zero-PII playbook for diagnosing Instagram Reels after launch, rescuing unposted episode backlogs without burning generation credits, benchmarking cadence/runtime against public microdrama data, and standardizing Insights handoffs between an account-holding agent (e.g., a Muse-style harness) and a builder/strategist bot.

---

## 1. Post-Launch Checkpoints & Non-Destructive Rules

Measure every new Reel on a fixed four-checkpoint schedule:

- **1h** — Early distribution sanity check (is Instagram testing the Reel to non-followers?).
- **3h** — First hook/retention read (are viewers surviving the 0–3s gate?).
- **24h** — Primary verdict checkpoint. **Never make a final judgment before 24h.**
- **48h** — Secondary tail / late-pickup confirmation.

Hard non-destructive rules:

- **Never delete, archive, or repost a live Reel to "reset" it.** Deleting and reuploading kills active test-push momentum and risks duplicate/originality penalties.
- Leave an underperforming Reel live through at least 24h–48h as diagnostic telemetry, then apply the fix to upcoming episodes.

---

## 2. Diagnostic Decision Tree

Separate **distribution**, **hook/retention**, and **engagement** so you fix the actual bottleneck instead of guessing.

### 2.1 Signals

1. **Distribution signals** *(is Instagram testing the Reel to new audiences?)*
   - **`% non-followers`**: High non-follower share (e.g., 80–100% on a new account) confirms the algorithm is actively test-pushing the video.
   - **Source split**: Share coming from **Reels tab** and **Explore** vs. Profile/Feed. Strong Reels tab + Explore share confirms active discovery distribution.
2. **Hook & retention signals** *(are viewers staying past the opening?)*
   - **Skip rate**: `% of viewers swiping away before 3s` (complement of `% continuing past 3s`). A skip rate around 40–50%+ means the first 0–3s failed to stop the scroll.
   - **Retention %**: `avg watch time ÷ video duration`. Low retention (e.g., <30% on a <30s Reel) means even viewers who pass the 3s gate leave before the narrative payoff.
3. **Engagement signals** *(are viewers reacting and amplifying?)*
   - **Likes / views**: Rough heuristic *(not an official Instagram figure)* — Reels that earn further distribution pushes commonly see around **2–5% likes/views**.
   - **Shares (DM sends)**, **Saves**, **Comments**, **Reposts**, and **Follows from Reel**.
   - Near-zero engagement paired with low average watch time is usually a **downstream symptom** of hook/retention failure, not an independent problem.

### 2.2 Decision Matrix

| Distribution | Hook & Retention | Engagement | Diagnosis | Action |
| :--- | :--- | :--- | :--- | :--- |
| Strong (high non-follower %, Reels tab + Explore) | Weak (high skip rate, low avg watch %) | Near zero | **Distribution OK; 0–3s hook failed.** Viewers leave before the story turn. | Keep live; run **Hook Re-Edit Protocol (§4)** on unposted backlog and tighten 0–3s on new episodes. |
| Strong | Strong (low skip rate, high avg watch %) | Weak (low likes/shares/saves) | **Hook works; payoff/emotional punch weak.** | Keep opening style; sharpen the mid-to-end twist, reveal, or relatable share trigger. |
| Weak (low views, mostly followers/profile) | N/A or too small a sample | N/A | **Distribution stalled or still warming.** | Wait until 24h; check originality, watermarks, audio rights, and AI disclosure compliance. Do not delete/repost. |
| Strong | Strong | Strong (likes ~2–5%+, DM shares/saves) | **Winning format.** | Lock the opening pattern and tighten posting cadence (1–4 days, or 1–2/day while riding momentum). |

### 2.3 Algorithm Myths to Ignore

- **Upload button / entry-point myth**: Which button or flow you tap to upload a Reel does **not** change ranking. Viral claims such as "83.6% non-follower reach from upload button X" reflect **small-account selection bias** (new/small accounts naturally receive ~90–100% non-follower test reach regardless of upload button).
- **What actually drives ranking**: Watch time / completion rate, DM shares (sends), likes per reach, originality, and Trial Reels testing.

### 2.4 Instagram Web Insights Limitations & Data Hygiene

- **Web Insights gaps**: Instagram Web Insights often omits the **retention graph**, **view sources**, **average/total watch time**, and **skip rate**.
- **Source attribution**: Pull missing retention/source metrics from the **Instagram mobile app** or an **Insights API connector**, and **explicitly record which source and timestamp** each number came from.
- **Snapshot drift & label differences**: Web Insights and connector pulls taken minutes apart can show slightly different counts (e.g., `518` vs `517` views, or different viewer totals). Insights may also label `"Viewers"` instead of `"Accounts reached"`, or `"Profile activity"` instead of `"Profile visits"`. Record the exact label shown rather than guessing equivalence.

---

## 3. Worked Example (Anonymized)

- **Case**: New account, Ep.1, `27.4s` AI microdrama.
- **Checkpoint**: `1h 33m` post-launch.
- **Metrics**:
  - **Views**: `518` (`449` labeled `"Viewers"` on web Insights; connector pull 2 minutes earlier showed `517` views / `407` viewers).
  - **`% non-followers`**: `100%`.
  - **Sources**: `Reels tab 78.2%` / `Explore 21.8%`.
  - **Skip rate**: `46.4%` (nearly 1 in 2 viewers swiped away before 3s).
  - **Average watch time**: `6s` (`~22%` of `27.4s`); total watch time `45m 42s`.
  - **Engagement**: `1 like` (`~0.19%`), `0 comments`, `0 shares`, `0 saves`, `0 follows`.
- **Diagnosis**: **Distribution OK, first 3 seconds failing.** Instagram actively test-pushed the Reel to 100% non-followers across Reels tab and Explore. Almost half of viewers swiped away before 3s, and survivors left around 3–8s — well before the narrative turn — explaining the near-zero likes/shares/saves.
- **Action**: Leave Ep.1 live through 24h–48h. Apply the edit-only Hook Re-Edit Protocol (§4) to all already-rendered unposted episodes before publishing them.

---

## 4. Hook Re-Edit Protocol (Edit-Only Rescue — Zero Credits)

When already-rendered, unposted episodes likely share the same slow-opening problem, **do not regenerate from scratch** and do not burn new generation credits. Rescue them with an edit-only pass:

1. **Cold open at `0–1s`**: Move the most tense visual moment or sharpest line of dialogue to the very first second. Remove atmospheric/establishing intros.
2. **Frame-1 on-screen text hook**: Add a short, high-contrast conflict-trigger text hook visible at full opacity on frame 1 (no fade-in).
3. **Zero slow beats in `0–5s`**: Trim every pause, breath, slow pan, and dead air inside the first 5 seconds.
4. **Keep runtime in `22–45s`**: Preserve the standalone microdrama sweet spot (do not bloat past ~45s).

### 4.1 Hook Timing Spec (Edit-Only Fix, 0 Credits)

- **Failure signs in old hooks**: first spoken word lands at `~1.0s` or later; on-screen text is only the episode title; text fades in slowly; dead air `> 1.0s` anywhere in `0–5s`.
- **Hard timing targets**:
  - First spoken line starts at **`0.15–0.20s`**.
  - Max silent gap inside `0–5s`: **`~0.3s`**.
  - Tail after the last spoken line trimmed to **`~0.6s`**.
- **Hook text**: must be a **conflict trigger** (stakes, accusation, or sharp question) — never the episode title. **Bold white, high contrast**, **full opacity on frame 1**, **no fade-in**. Keep it short and in the **target audience's language** (e.g., English for global English-language accounts).
- **Opening shot *(optional, credit-costing upgrade)***: a static medium shot is a weak opener; prefer an **action beat in the first second** (e.g., a card declined at a reader, or a folder slammed on a desk). **Start mid-conflict, explain later** *(K-drama ad pattern)*: open on a sharp physical conflict beat in the first second before any context so the viewer feels the injustice instantly and stays for the "why" (e.g., a boss kicking the chair of an employee asleep after overtime) — keep it **non-graphic and platform-safe**, with no real injury shown. Fixing an existing opener requires regenerating **1 shot per episode** — always **ask for approval before spending credits**.
- **Asset hygiene**: keep the original master untouched, export a **text-free version** alongside the hooked export, and log every version in `STATE.json`.
- **Pre-upload AI disclosure**: before uploading photorealistic AI content to Instagram, enable the platform's **AI label** for compliance. *(Unverified claim: some teams report that omitting the AI label can cut non-follower reach — treat as unverified, not established fact.)*
- **Verify with Insights**: compare **skip rate** and **average watch time** at **`1h`**, **`3h`**, and **`24h`** against the prior version (baseline reference from §3: `46.4%` skip rate and `6s` avg watch on a `27.4s` video).

**Rollout cadence**: Publish the rescued backlog faster — **1–2 Reels/day** — to gather fresh retention telemetry quickly while newly produced episodes (with fixed hooks baked into the script) are generated in parallel.

---

## 5. Public Benchmark Notes (`@lenarivieras`, Scraped 2026-12-29)

Public microdrama benchmark from **`@lenarivieras`** (**49 visible of 52 total posts**, scraped `2026-12-29`):

- **First 3 visible videos** (series *"THE ONE WE LEAVE BEHIND"*):
  - Upload dates (UTC): `2026-09-07`, `2026-09-16`, and `2026-09-17` — gaps of **9 days**, then **~1 day**.
  - Durations: **`42.7s`**, **`46.1s`**, and **`70.9s`**.
  - **Part 2 (`46.1s`)** broke out to **2.2M views**.
  - *Caveat*: Parts 2 and 3 include `"[new version]"` in their captions, indicating some early uploads were likely deleted and reuploaded, so the early cadence is approximate.
- **Ongoing cadence**: After the initial breakout, posted every **1–4 days**.
- **Duration vs. views (all 49 visible videos)**:
  - **Median duration**: **~30s** (range **17s–152s**).
  - **Newest long episodes (`85s–152s`)**: Dropped sharply to **27K–52K views** each.
- **Takeaway**: **Under ~45s is the retention sweet spot**, and once a format hits, tighten cadence rather than stretching runtime.

---

## 6. Insights Report Template (Account Agent -> Strategist Bot)

Give this prompt and template to any content agent holding the Instagram account (for example, a Muse-style harness) so it returns clean, verifiable data to the builder/strategist bot.

### Agent Rules

- **Mandatory deep thinking**: Think thoroughly and verify every field before writing the report. Do not skim or estimate.
- **Verbatim numbers only**: Copy numbers directly from Insights. Never invent, extrapolate, or round.
- **Missing fields = `N/A`**: If a metric is absent or not yet populated, write `N/A`. Never guess.
- **Required screenshots**: Attach screenshots of **Summary**, **Retention graph**, and **View sources**. If web Insights omits retention or sources, note that explicitly and attach the available panels.
- **Strict read-only rule**: Never delete, archive, repost, boost, or edit captions on any Reel without explicit owner approval.
- **Source hygiene**: If metrics come from more than one source (e.g., web Insights + mobile app or API connector), record the exact source and pull time for each.

### Copy-Paste Report Template

```text
=== REEL INSIGHTS REPORT ===
Title / Episode:
Reel Link:
Post Date & Time (with timezone):
Checkpoint: 1h / 3h / 24h / 48h
Data Pull Time (with timezone & source: App / Web / Connector):
Video Duration (seconds):

[REACH]
Views:
Accounts reached (note exact label if shown as "Viewers"):
% non-followers:
View sources (Reels tab / Explore / Profile / Feed / Other, in %):

[RETENTION]
Avg watch time (seconds):
Skip rate / % continuing past 3s:
Total watch time:
Biggest drop-off point (second mark on retention graph):

[INTERACTION]
Likes:
Comments:
Shares (DM sends):
Saves:
Reposts:
New follows from this Reel:
Profile visits (note exact label if shown as "Profile activity"):

[NOTES]
Notable comments (verbatim, max 5):
Anomalies / data-source notes (e.g., views stalled, missing from Reels tab, web vs connector mismatch):
=== END ===
```
