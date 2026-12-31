# Playbook 01 — AI Short Drama & Filmmaking Pipeline
> **Synthesized from:** Higgsfield Master KB (`01-workshops-masterclasses.txt`, `02-short-dramas-filmmaking.txt`, `08-microdrama-antislop-shorts.txt`, `09-workshop-104-slides-breakdown.txt`) — including *How We Made a 60M View AI Drama*, *3 Insane Ways People Monetize AI Short Dramas*, *6-Hour Full Workshop ($2M Pipeline)*, *How to Make AI Films That Don't Look AI*, *Arena Zero 2*, *Seedance 2.0/2.5 4K + Claude Fable 5*, and 37 Micro-Drama Shorts.

---

## 1. The Core Pipeline Architecture ("Video Always Comes Last")
Higgsfield's $2M production pipeline (validated across 300+ screenwriters, directors, and editors, plus an 80–90 minute Cannes AI feature built in 14 days for $500K vs $50M live-action) enforces a strict **6-step sequence**:

```
01. Script (scene beats, conflict, dialogue, rhythm)
 ↓
02. Assets (locked Characters, Locations, Props — "No approved assets, no generation")
 ↓
03. Shot List (shot sizes, angles, lenses, timing — wide / medium / close-up)
 ↓
04. LLM Prompt / Scene Brief (structured multi-shot brief via Claude/ChatGPT, never raw 1-line text-to-video)
 ↓
05. Takes (generate variations at low-res/draft first; treat generations like on-set takes)
 ↓
06. Edit & Finishing (cut best beats across takes -> SFX -> Music -> 1 uniform Film LUT -> Upscale)
```

**Iron Law:** *"Decide it as an image before it costs you a video clip."* Typing a long prompt directly into text-to-video is a slot machine with zero compositional control.

---

## 2. The 4-Part Viral Short Drama Formula
Every viral AI short drama (20M views in 24h; 60M+ series views; IG series growing from 2.7M on Part 1 to 6.6M on Part 3) follows a tight **45s–180s** (sweet spot **45–90s** vertical 9:16) architecture built on **4 mandatory beats**:

1. **The Hook (0–3s):** Start at the **emotional peak of the scene** — the loudest, highest-tension moment without explaining how they got there (e.g., a model falling on a casting runway, a sharp accusation like *"Don't you think women waste too much money on makeup?"*, or *"Kate, it's not what you think"*). Viewers stay to find out *how* it got there. Pair an **outer hook** (frame-1 disruptive action + SFX) with a **heart hook** (readable face close-up) using 1 of 7 platform-safe archetypes: *Humiliation/Injustice*, *Non-Graphic Physical Shock*, *Betrayal Reveal*, *Hidden-Status Dramatic Irony*, *Ticking Countdown*, *Flash-Forward*, or *Ep.2+ Cliffhanger Payoff*. For the `0–3s` beat map, hard timing (`0.15–0.20s` first syllable, `<=0.3s` gap, `~0.6s` tail), 4–8 word safe-zone text, 8-point QA gate, and Trial Reels A/B testing, see `docs/playbooks/08-reels-post-launch-diagnostics.md` §4.1–§4.2.
2. **The Context (3–20s):** Rapidly establish who wants what and the power imbalance using **1 of 3 universally legible story archetypes**:
   - **Cinderella / Underdog:** Someone ordinary/dismissed gets an unexpected high-status opportunity (e.g., accounting intern Lucy walks in to get a signature, drops papers, gets scouted as the star model over 14 identical candidates).
   - **Love Against the Odds:** Two people want to be together, but an explicit obstacle/rival blocks them (e.g., house party fake-boyfriend rescue -> Sunday dinner invite).
   - **Rivalry:** Two people want the exact same prize (contract, job, partner, crown) and only one can win.
3. **The Escalation + Relatable Twist (20–50s):** Start from a feeling every viewer recognizes (*"I don't belong here, I just embarrassed myself, I'm about to get fired"*), then **invert the expected punishment into an unexpected turn/status reversal**.
4. **The Cliffhanger (Final 3–5s):** **Never show the final answer.** Cut at the exact millisecond before the reveal, decision, or transformation (*"Well then, let's begin, Muse."* / *"Sunday dinner, 6:00. Don't be late."*). That unresolved tension drives comments, follows, and Episode 2 bingeing.
   - **Serialized A/B ending (guidance, not a gate):** end a serialized episode on a choice the viewer can answer as A or B, where each answer changes what happens next. Pay that choice off early in the next episode, near the start, rather than saving it for the cliffhanger.
   - **Reuse a hit opening (guidance, not a gate):** when an episode breaks out, keep the same opening rule or the same subject for the next few episodes. Changing the opening and the length at once makes the drop hard to diagnose.

> **Standalone Pilot Variant (40–60s Payoff-First):** For a brand-new account's very first pilot (where viewers don't yet trust Episode 2 exists), deliver a crisp micro-payoff *plus* an open hook for Season 1 so DM-shares spike immediately.

**Duration calibration (`format_mode`, 105-video IG Reels benchmark):** `ssram drama lint` `MICRODRAMA-01` reads optional `format_mode`. `"standalone"` targets **22–45s** for Explore-friendly IG Reels Little Movies (~80% of the benchmark sat in that window); `"serialized"` (or omitted `format_mode`, for backward compatibility) keeps the **60–90s** multi-episode arc window. Both modes still hard-fail at **>=180s** so Instagram non-follower Explore reach stays intact. Caption formula: write one relatable sentence a stranger would DM — name the feeling, the reversal, and the unfinished beat.

---

## 3. Directing, Pacing & Continuity Mechanics
### 3.1 Your First Scene Formula (5-Shot Rule)
- Build each scene around **5 shots**: an establishing **Wide**, a **Medium**, and **Close-Ups** — **same face in all shots**, **one locked room** so cuts feel seamless.
- **Explicit Spatial Anchoring:** Never leave seating or blocking implicit. If a character keeps sitting on the sofa instead of the beanbag, shoot a short **wide establishing keyframe** of the entire room first to lock where everyone sits, then cut to close-ups.

### 3.2 Fixing Dead Entrances & Flat Pacing
- **Start dialogue while moving:** Eliminate long silent walks into frame. Build anticipation before showing the face, then launch the line mid-action (e.g., lifting a strand of hair while introducing himself instead of silently walking around the table).
- **Audio-Driven Drama Cuts (K-Drama Technique):** Drop background music to **dead silence** on the exact emotional gut-punch line (e.g., *"Let's stop seeing each other"* -> music cuts dead quiet). Works natively in MAGI-2 ($2.40 for 30s vertical) and in post-production.
- **Magic Cut (Hidden Transition):** Cut on a physical action (e.g., tapping a phone or camera passing behind a character's back), keeping character framing and camera movement identical while swapping only the location.

### 3.3 Fight Scenes & Action Choreography
- Raw prompts produce soft, stiff punches. Write fights as an **explicit beat list** (*who is where -> what attacker does -> exact physical reaction of victim*).
- **Shot-size split for impact:** Use **Medium shots** to clearly read the strike/move, and cut to **Close-Ups** on impact/reaction to sell the hit.

### 3.4 Multi-Take Iteration & Sequence Directing
- **First batch almost never works.** Treat AI generations like on-set takes: inspect what landed vs. what failed. If seconds 0–5 of a 15s clip are great and 5–15 fail, prompt to **keep the first 5s and regenerate only the last 10s** (or intercut the best beats from 2–3 takes on your timeline).
- **Cinema Studio Multi-Shot Rhythm:** Explicitly define duration per beat (e.g., Scene 1 = 4s, Scene 2 = 4s, Scene 3 = 3s), assign per-shot camera move (tracking, orbit, dolly), attach character reference + explicit **emotion** (joy, fear, surprise, sadness), and lock the visual style to the start frame.
- **Check continuity bugs before locking:** Watch for accent drift (asked for French, got American), prop/photo logic errors (assistant's headshot mixed into model casting pile), and empty-room syndrome (add background extras so a casting room feels alive).

---

## 4. Monetization Models (The $14B Short Drama Economy)
From *3 Insane Ways People Monetize AI Short Dramas* & *60M View AI Drama* — short dramas are on track for **$14B/year**, and monetization does **not** depend on fragile YouTube AdSense:

| Model | How It Works | Real Benchmarks from Transcripts | Best Starting Path |
| :--- | :--- | :--- | :--- |
| **1. Client Production / Full-Time Brand Drama Creator** | Make product-integrated short dramas for D2C brands (skincare, beauty, food/hot sauce, fashion). Brand gives brief; **getting views is the brand's problem**, paid ad spend amplifies your work. | US skincare brand job listing: **$2,500–$3,000/month + bonuses** (full-time). Drama apps list production advances up to **$10,000/full series**. Always apply with 2–3 finished portfolio dramas and look for **paid tests**. | Fastest cash with zero audience required. |
| **2. Paid Brand Integrations (Product Placement in Your Own Series)** | Weave a real product organically into dialogue/frame (e.g., lipstick visible the whole time while characters argue about makeup). Viewers skip normal ads but watch drama to the end. | Brands approach pages with strong watch-through & recognizable recurring characters. | Best scalable margin once your page has 10k+ engaged viewers. |
| **3. Early Access / Paid Next Episode (Direct Fan Revenue)** | Post Episode 1 (and daily free drops) everywhere (IG Reels, TikTok, YT Shorts). Charge for immediate binge access to the full season or Members-only Episode 2+. | **$6 one-time** for full season early access (creators already on Season 6), or **$5–$10/month** subscription (500 subs × $5 = **$2,500/mo** before fees). | Highest IP ownership; zero client dependency. |
| **4. AI Film Festivals & Contests** | Enter short films/dramas into AI film competitions & platform contests. | *Anthropy* ($320 budget -> **$200,000** grand prize; runner-up $1,600 budget -> **$150,000**); Higgsfield Discord contests (200,000 credit pools). | High-upside bonus while building portfolio IP. |

---

## 5. Production Cost Benchmarks (Model Comparison for Dramas)
- **HappyWan (One-Shot 45s Drama):** Generates up to **45 seconds in a single clip** with dialogue & sound. 2 takes = **608 credits** (less than a single 45s 1080p take on Seedance 2.5 at **720 credits**). Great for rapid 30-minute turnaround drama episodes.
- **MAGI-2 ($0.08/sec):** One photo -> 30s vertical K-Drama scene for **$2.40** total, strong lip-sync, accents, and dramatic audio drops.
- **Seedance 2.0 / 2.5 4K + Claude Fable 5/5.2:** Gold standard for cinematic 4K multi-shot realism, complex blocking, and flagship festival/brand pieces.
