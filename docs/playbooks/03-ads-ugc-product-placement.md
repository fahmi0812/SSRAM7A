# Playbook 03 — Ads, Commercials, UGC & Product Placement
> **Synthesized from:** Higgsfield Master KB (`05-ads-commercials-ugc-product-placement.txt`, `01-workshops-masterclasses.txt`, `08-microdrama-antislop-shorts.txt`) — including *Master Sora 2 for AI Commercials*, *3-Step Workflow To Make Ultra-Realistic AI Ads*, *I Spent 72 Hours Making a Commercial*, *Luxury Perfume Commercial*, *10+ Beauty Ads in 1 Hour*, *The Cheapest Way To Make an AI Commercial*, *AI Ad Agency in 24 Hours*, *GPT-6 Astra Meta Ads*, *UGC vs Studio Ads*, *Drama Ads*, and *AI Influencers*.

---

## 1. Why UGC & Drama Ads Crush Glossy Studio Ads
- **Dead-Stock Reality:** E-commerce sellers sit on warehouses of unsold inventory paying double (capital tied up + marketplace storage fees). They pay aggressively for creative that moves stock.
- **Why Studio Ads Fail in Feeds:** Glossy, overly polished studio ads trigger instant ad-blindness and get scrolled past.
- **Why UGC & Drama Ads Win:**
  - **Selfie UGC (MAGI-2 at $0.08/sec):** Feed just **2 photos** (influencer portrait + product bottle/lipstick). Nail two realism signals: (1) **imperfect handheld phone pickup** (shaky motion blur as she lifts the phone off the dresser), and (2) **product logo legibility surviving motion**. At $0.08/s, operating an AI influencer account costs pennies.
  - **Drama Ads (Soap-Opera Product Integration):** Turn a mundane product (e.g., hot sauce, lipstick, skincare) into a 30–60s soap-opera conflict (*"I went downstairs for the sauce, came back up, my girl and my best friend cozy on the couch..."*). Viewers watch to the end for the story while absorbing the product for the entire runtime.

---

## 2. Production Workflows by Ad Tier

### Tier A — Rapid Volume UGC & Meta Ad Testing (10+ Ads / Hour)
- **Tools:** Higgsfield Marketing Studio + GPT-6 Astra / Claude Opus 5.6 + Muse Video 2 / MAGI-2.
- **Specs:** Aspect `9:16` for UGC, `1080p`, `15s` duration.
- **Hook Library:** Pair your product avatar with scroll-stopping visual hooks (*Epic Fail*, *Product Crush*, *Spicy Confrontation*) or impossible settings (rooftop, airplane wing, volcano) — or hyper-relatable bedroom/bathroom phone POV.
- **Unit Economics (Meta Ads Experiment):** Traditional UGC creator charges **$100–$200 per single video** and takes a week (high risk if the hook flops). AI creative iteration takes **~10 minutes**, letting you test 10 hooks for the price of 1 so $10 ad spend shifts from 1 cold lead (0 sales) to 10 warm leads (3 sales × $80 bag = $240 revenue).

### Tier B — 2-Photo Luxury / E-Commerce Campaign Pitch
- **Input:** Only **2 reference photos** — Subject face + Product bottle (e.g., luxury perfume).
- **Workflow:** Generate **4 distinct framing concepts** in one pass (bottle filling left foreground + face right; wider outfit shot; low-angle hero bottle with crisp logo).
- **Value:** Before a client commits a dollar, show them 4 finished campaign directions from a single product photo.

### Tier C — Cinematic Hero Commercial (Seedance 2.0/2.5 + Claude Fable 5/5.2 + Cinema Studio)
- **Core Truth:** *"The finished 30-second ad is just the best few seconds out of 100 tries cut together. Iteration is the skill."*
- **Shot-Splitting Rule:** Never try to cram 3 actions into one prompt. If Shot 1A nails the walk-in and putting on headphones, but the coffee-making beat looks rushed/flat, **pull the coffee moment out into its own dedicated shot (1B)** with its own framing and prompt.
- **Multi-Angle Product Hero (Cinema Studio):** Generate the product/VFX hero element (e.g., hologram emerging from a luxury watch) as a still first, set the watch as the **Start Frame**, attach both Watch + Hologram refs, then generate a **second camera angle of the exact same action** for a cinematic cut.
- **Budget & Timeline Benchmark:** A stadium 3-hero dance-battle commercial took **72 hours** and **~8,500 credits** (including all discarded takes) — vs. **months and hundreds of thousands of dollars** for a live-action shoot. Always bake credit spend directly into the client production budget.

### Tier D — Cheapest Narrative Commercial (3 Friends, 3 Countries, 1 App)
- Use **match-action transitions ("Magic Cut")**: time a physical gesture (tapping a phone, interrupting a joke) and cut on the exact tap while keeping framing & camera movement identical as the background jumps countries.
- Plan every character's seat, reaction timing, and focus pull explicitly before rendering.

---

## 3. Product Placement Inside AI Short Dramas
- **Integration Rule:** Never pause the drama to do a sales pitch. Place the product inside the emotional hook (e.g., character applying lipstick throughout a heated argument about makeup spending) so the product stays on-screen naturally for 20–40 seconds.
- **Job & Retainer Market:**
  - Full-time US D2C brand listings (e.g., skincare) pay **$2,500–$3,000/month + bonuses** purely to deliver finished drama-ad episodes from their brief (brand handles ad spend & views).
  - Keep every test/spec drama on your own social page so it doubles as a live portfolio magnet.

---

## 4. Outfit Showcase on a Locked Character
Use this for stills and short outfit videos. One video sells one item.

- Keep the locked face and the 3-panel character sheet from playbook 02. Swap only the outfit reference. Do not regenerate the actor to change clothes.
- Pick 3 to 5 poses written with the portrait pose spec: picture-left/picture-right, height by chin, shoulder, or waist, head tilt in degrees, and which part of the hand touches what. Mix standing, sitting, or leaning so the garment is readable. Write `not visible` for any limb the crop hides.
- Show one item per video. Put the affiliate disclosure and the bilingual AI label in the caption and on the platform AI-label toggle before upload.
- Motion ideas may come from a reference clip's timing or gesture. Never reuse that clip's footage, and never reuse its face.

### 4.1 Audio-First Long-Retention Story-Commerce (2–3 Min) & 7-Day Validation Loop
For narrated folk-tale, family-drama, or moral-twist commerce formats (high-converting on WeChat Channels, Facebook Pro Reels, TikTok Showcase, and Shopee Affiliate):
1. **Beat Architecture (`2–3 min` vertical `9:16`):**
   - `0–3s` sharp suspense or emotional hook.
   - **Conflict or twist every `~30s`** so completion rate stays high through the middle act.
   - Grounded moral/poetic-justice payoff where **one hero SKU** appears naturally inside the character's daily life (daily essentials, low-ticket food/kitchen/home/wellness items with existing buyer reviews — never exaggerated medical claims, never a hard ad read).
2. **Audio-First Storyboard Lock (Commercial-Safe Native SSRAM7A Pipeline):**
   - Generate the voiceover FIRST, extract real word/sentence timings (`--word-timings`), and allocate every visual shot directly against the voice timeline so pacing never feels rushed or dead.
   - Render via `ssram render` with slow camera push/pull and export the editable `render.otio` timeline (Kdenlive / DaVinci Resolve). Keep commercial pipelines clean: study patterns from non-commercial third-party skills (`CC BY-NC-SA 4.0` or unlicensed repos), never vendor or ship their code in commercial workflows.
3. **3-Point Human QA Gate (Before Export):**
   - **Story logic:** any plot hole or broken cause-and-effect?
   - **Continuity:** any cross-shot character face or outfit drift?
   - **Commerce fit:** does the product feel earned inside the scene rather than bolted on?
4. **7-Day Sub-Theme Matrix & Evergreen Multi-Platform Compounding:**
   - Publish **2–3 videos/day for 7 days** across 4–5 distinct story sub-themes, tracking **completion rate, comment rate, profile visits, showcase CTR, and orders**.
   - Expand the winning sub-theme into a **30-episode series**, and reverse-design new stories around the highest-converting hero SKU.
   - Cross-post evergreen winners across **FB Pro, Reels, TikTok Showcase, and Shorts** with mandatory bilingual AI disclosure + affiliate disclosure; evergreen stories keep compounding long-tail views and affiliate commissions even during lower-upload weeks.

---

## 5. Client Acquisition & AI Ad Agency Playbook (Pressure-Tested by 5 Experts)
1. **The 3-Free-Product-Photos Lead Magnet:** Marketplace listings with video convert **~3x better**, yet most sellers still only have static photos because video shoots cost hundreds/thousands. Offer **3 free high-quality AI product photos** as a zero-friction foot-in-the-door, then upsell **hyper-motion 3D product videos** and **UGC/Drama ad packages**.
2. **Cold Outreach 3-Fix Formula (Why Most AI Agencies Get Deleted):**
   - **Fix 1 — Start with THEIR business, never yours:** Put their **Company Name + City** right in the subject line (*"A roofer deletes everything that smells like spam, but nobody deletes their own company name"*).
   - **Fix 2 — Instant Visual Proof:** Attach **5 finished spec ads** (as direct links or on a clean 1-page showcase site) made for their niche/product.
   - **Fix 3 — Low-Friction CTA:** Ask for a quick 10-minute look or offer to send a custom concept, not a bloated agency retainer on email 1.
