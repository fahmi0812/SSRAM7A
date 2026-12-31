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

### 4.1 Hook Timing, Audio & Text Spec (Edit-Only Fix, 0 Credits)

- **Failure signs in old hooks**: first spoken word lands at `~1.0s` or later; on-screen text is only the episode title; text fades in slowly; dead air `> 1.0s` anywhere in `0–5s`; static wide/medium shot with no motion or face.
- **Hard timing targets**:
  - First spoken line starts at **`0.15–0.20s`** (trim straight to the first syllable).
  - Max silent gap inside `0–5s`: **`<= 0.3s`**.
  - Tail after the last spoken line trimmed to **`~0.6s`** (no lingering empty hold).
- **Audio-first + sound-off dual rule**:
  - **Sound-on**: land a sharp **SFX hit or music drop on frame 1 (`0.0–0.2s`)** — e.g., folder slam, glass clink, card-decline beep, gasp, or sub-bass hit — immediately before or under the first syllable.
  - **Sound-off**: the opening must still read 100% muted via **readable facial emotion + visible conflict prop + frame-1 text**.
- **Frame-1 text overlay & safe zone**:
  - Must be a **conflict trigger** (stakes, accusation, dramatic irony, or sharp question) — **never the episode title**.
  - **Length**: **4–8 words, max 2 lines** (readable in `<= 1.5s`). **Bold white, high contrast** (dark stroke/shadow), **100% opacity on frame 1**, **no fade-in**, in the **target audience's language**.
  - **Universal 1080×1920 (9:16) safe zone** *(cross-post safe for Reels, TikTok, Shorts)*: keep text **`>= 288 px` from top**, **`>= 672 px` from bottom**, **`>= 65 px` from left**, **`>= 205 px` from right**. Place hook text in the **upper-middle safe zone** so it clears bottom captions and right-side icons.
- **Frame-1 visual & cover rule**:
  - **Frame 1 IS the hook** (and default cover if no custom cover is set): **no black frames, no logos, no empty rooms**.
  - Open on a **human face close-up + active motion + visible conflict clue** (*outer hook* = disruptive action; *heart hook* = readable face showing what they stand to lose).
  - **Start mid-conflict, explain later** *(K-drama / microdrama ad pattern)*: drop into a sharp, **non-graphic, platform-safe** conflict beat (no real injury or graphic violence) — e.g., a boss kicking the chair of an employee asleep after overtime, a card declined at a reader, or a folder slammed onto a dinner table. Regenerating 1 opening shot costs credits — **always ask approval before spending credits**.
- **Asset hygiene & AI disclosure**: keep the original master untouched, export a **text-free version** alongside the hooked export, log versions in `STATE.json`, and enable the platform **AI label** before upload for every AI-generated video, including stylized work. Put the Indonesian and English AI disclosure line in the publish pack. Do not strip C2PA or other provenance metadata from the master. *(Unverified claim: some teams report omitting the AI label cuts non-follower reach — treat as unverified, not established fact.)*

---

### 4.2 Hook Archetypes, 0–3s Beat Map & Cliffhanger/Loop Spec

#### A. Seven Proven Microdrama Hook Archetypes (Family / In-Laws / Romance / Secrets)

Pick **one** archetype per episode and pair an **outer hook** (visible disruption) with a **heart hook** (what the character fears losing). Keep all conflict **platform-safe and non-graphic**:

1. **Humiliation / Public Injustice** *(in-law, boss, or rival demeans lead publicly; lead endures quietly)*
   - *Example*: *"HIS MOTHER-IN-LAW TOLD HIM TO EAT IN THE KITCHEN"* / *"SHE POURED WINE ON HER OWN SON-IN-LAW"*
2. **Physical / Visual Shock (Non-Graphic)** *(sudden kinetic action in frame 1 before context)*
   - *Example*: *"HE KICKED HER CHAIR AFTER A 14-HOUR SHIFT"* / *"THE CARD DECLINED IN FRONT OF HER ENTIRE FAMILY"*
3. **Betrayal Reveal** *(catching a spouse, partner, or relative red-handed via phone, door, or receipt)*
   - *Example*: *"HER HUSBAND'S HOTEL RECEIPT HAD HER SISTER'S NAME"*
4. **Identity / Status Reversal (Dramatic Irony)** *(antagonist mocks a "broke" lead while viewers see the hidden status clue first)*
   - *Example*: *"THEY CALLED HIM A FREELOADER—HE OWNS THE BUILDING"*
5. **Ticking Stakes / Countdown** *(explicit deadline creates instant pressure even muted)*
   - *Example*: *"TWO HOURS BEFORE HER IN-LAWS TAKE THE HOUSE"*
6. **Cold-Open Flash-Forward** *(start at the emotional wreckage, then rewind)*
   - *Example*: *"SIGNING DIVORCE PAPERS ON HER WEDDING NIGHT — 12 HOURS EARLIER"*
7. **Cliffhanger Payoff (Ep.2+)** *(pay off last episode's open loop in `0–3s`, then attach a new problem by `5–7s`)*
   - *Example*: *"SHE OPENED THE ENVELOPE—AND FROZE"*

#### B. The 0–3s Beat Map (Plus the 3–7s Hold)

Swipe-aways peak around `~1.2s` *(third-party feed dataset analysis)*, and surviving `3s` still fails if `3–7s` stalls:

| Window | Visual | Audio | On-Screen Text | Job |
| :--- | :--- | :--- | :--- | :--- |
| **`0.0s` (Frame 1)** | Face close-up + active motion + visible wrongness | Sharp SFX hit / music drop | Full-opacity 4–8 word conflict trigger | Stop the thumb before `1.2s` |
| **`0.15–0.5s`** | Reaction or peak of the disruptive gesture | First spoken syllable lands (`0.15–0.20s`) | Hold steady (no bounce/fade) | Lock attention (outer + heart hook) |
| **`0.5–1.5s`** | Cut to antagonist/prop/victim reaction | Tight dialogue, `<= 0.3s` max gap | Keep readable | Clarify *who* is attacking *whom* |
| **`1.5–3.0s`** | Visual escalation or proof clue | High-tension line raising **one** clear question | Clear or swap to clean captions | Pass the 3s skip-rate gate |
| **`3.0–7.0s`** | Second micro-beat (stakes deepen or twist hints) | Zero dead air; escalate BGM | Standard dialogue captions | Prevent post-3s drop-off (earn 50%+ watch time) |

#### C. Ending Cliffhanger, Loop & Runtime Guidance

- **Final 2–4s cliffhanger**: end on **one unclosed question** — cut at the exact millisecond before the reveal, signature, or confrontation answer so viewers comment, follow, or watch the next episode.
- **Serialized A/B choice (guidance, not a gate):** for a serialized episode, the unclosed question can be an A/B choice about what happens next. Pay the chosen branch off early in the following episode.
- **Hit opening (guidance, not a gate):** after a breakout episode, reuse that opening for the next episodes before inventing a new cold open.
- **Seamless loop (optional, high leverage)**: when editing standalone Reels, match the final `0.5s` audio rise or cut cleanly into Frame 1 so a 1–2s replay lifts **watch time %** (Meta Creator Boost highlights **>50% watch time** as a key discovery signal and **15–30s** as a reliable sweet spot).
- **Runtime by `format_mode`**:
  - **`standalone`**: **`22–45s`** (sweet spot **`~22–35s`**) for Explore/non-follower discovery.
  - **`serialized`**: **`60–90s`** only once an audience is already hooked on the arc (still hard-capped `< 180s`).

#### D. A/B Hook Testing (Instagram Trial Reels)

- **When unlocked** *(public professional account with `>= 200` followers, or personal `>= 1,000` per Instagram Help Center)*: export **2–3 hook variants** of the same episode (same body, different Frame-1 opener/text/archetype) and post as **Trial Reels** with **auto-share OFF**.
- Compare **skip rate** (defined by Meta as `skipped initial views (<3s) ÷ initial views`, replays excluded) and **average watch time** at the same age (**`24h`**), then share only the winning variant to followers.
- **Pre-unlock fallback (`< 200` followers)**: test one hook variable per consecutive episode and compare `1h / 3h / 24h` skip rate against baseline (ref §3: `46.4%` skip / `6s` avg on `27.4s`).
- **Cross-post reference (YouTube Shorts)** *(third-party benchmark, not official YouTube guarantee)*: target **`>= 70% Viewed` (`<= 30% Swiped Away`)**; `50–69%` is average; `< 30%` stalls.
- **YouTube Shorts verdict window (guidance, not a gate):** do not judge a Short before **72h**. A Short can sit near zero for the first day and still pick up later. Instagram Reels checkpoints above stay on the 1h / 3h / 24h / 48h schedule.
- **AI review (guidance, not a gate):** use an AI pass only to find confusing lines. Do not let an AI score pick the winning cut. A model preferred a weaker follow-up over the video that later took the views.

#### E. Hook QA Gate (Pass/Fail Before Export)

Every episode must pass **all 8 checks** before upload:

1. **First spoken syllable** lands at **`0.15–0.20s`** (Fail if `>= 0.40s`).
2. **Max silent gap in `0–5s`** is **`<= 0.3s`** (Fail if any gap `> 0.5s`).
3. **Frame-1 SFX / audio hit** present at **`0.0–0.2s`** (no silent lead-in).
4. **Frame-1 visual** shows **human face + active motion + conflict clue** (no black frame, logo, or static establishing wide).
5. **Frame-1 text** is a **4–8 word, <= 2 line conflict trigger** at **100% opacity** (not episode title, no fade-in).
6. **Safe zone verified**: all hook text inside `top >= 288px, bottom >= 672px, left >= 65px, right >= 205px` on `1080×1920`.
7. **Muted test passes**: story conflict is clear with volume at `0%` in `<= 2s`.
8. **Ending & tail**: cuts on **one unclosed cliffhanger question**, tail trimmed to **`~0.6s`**, runtime inside target `format_mode`, **platform-safe** (zero graphic violence/real injury).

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

---

## 7. Sources

- **Meta / Instagram Creators — Retention & Watch Time (>50% watch time signal, 15–30s sweet spot)**: https://creators.instagram.com/meta-creator-boost/find-where-you-lose-them/
- **Meta / Instagram Creators — Trial Reels official launch**: https://creators.instagram.com/blog/instagram-trial-reels
- **Meta Transparency — Instagram Reels chaining AI system**: https://transparency.meta.com/en-gb/features/explaining-ranking/ig-reels-chaining
- **Instagram Skip Rate definition & measurement notes (ABtake)**: https://abtake.com/blog/instagram-skip-rate-explained
- **Instagram Trial Reels requirements & 3-hook test workflow (Hook Studio)**: https://www.hookstudio.ai/guides/instagram-trial-reels
- **Microdrama 3-second rule & 8 hook structures (Lollipop Drama)**: https://www.lollipop.im/blog/hook-architecture-and-three-second-rule-in-short-dramas/
- **Microdrama hook writing, ~1.2s swipe peak & outer/heart hook framework (Drama Drama)**: https://dramadrama.ai/guides/how-to-write-a-hook-for-a-microdrama/
- **ReelShort paid-ad microdrama playbook (Sprites.ai)**: https://www.sprites.ai/microdrama/reelshort-ads-strategy
- **1080×1920 Universal Safe Zones for Reels, TikTok & Shorts (CreateThat)**: https://www.createthat.ai/blog/reels-tiktok-shorts-safe-zones
- **YouTube Shorts Viewed vs. Swiped Away third-party benchmarks (Everpop)**: https://everpop.app/blog/youtube-shorts-viewed-vs-swiped-away-fix
