# BENCHMARK_DATABASE — YouTube Shorts (priority platform)

_Collected 2026-11-03 16:05–16:15 KST with yt-dlp (free, no API key) + ffmpeg. Data: `benchmark.json` / `benchmark.csv` (20 videos, 12 channels; 992 shorts listed for channel medians). Ten videos were downloaded at ≤640p **only** for frame/shot/audio measurement and then deleted; nothing of theirs is stored or reused._

**Rule we follow:** copy the *format* as closely as we want — hook formula, structure, pacing, camera language, caption style, colour/lighting look, SFX pattern, loop mechanics, title pattern, topic choice. **Never** reuse their footage, frames, audio or verbatim narration — everything is rebuilt by us (re-uploads/reused content get strikes and demonetisation).

## 1. Channel-level evidence (latest shorts on each channel's Shorts tab)
| Channel | Shorts sampled | Median views | Max | What they are |
|---|---|---|---|---|
| **Zack D. Films** | 400 | **10,000,000** | 67.6M | stylized 3D, faceless, 24–54 s, "How X Works 🤔" |
| Mustard | 6 | 2,150,000 | 4.85M | archival + dramatic 3D, teaser for long-form |
| Practical Engineering | 17 | 560,000 | 3.2M | quiz series "Name That Infrastructure" |
| Real Engineering | 89 | 451,000 | 27.4M | footage + hidden-detail reveal |
| Branch Education | 18 | 238,000 | 932k | one continuous 3D zoom |
| The B1M | 282 | 117,000 | 12.2M | stock/drone footage, fast cuts, title card |
| Animagraffs | 11 | 97,000 | 1.27M | photoreal-ish 3D exploded view, one take |
| Fascinating Horror | 121 | 84,000 | 3.1M | photos + calm narration, ironic twist |
| Jared Owen | 33 | 81,000 | 2.4M | clean 3D model cutaways, boxed captions |
| Plainly Difficult | 15 | 41,000 | 129k | news-recap disasters (weakest format here) |
(Lesics, Wendover: shorts tab not found under tried handles.)
**Takeaway:** the highest views-per-effort in our space is Zack D. Films' format: *cheap stylized 3D* (not photoreal), continuous camera, very short, everyday-object or "what happens if" topics. Production quality is clearly **not** the driver (Branch's expensive 3D: 238k median; Zack's simple 3D: 10M median).

## 2. Standout videos (full rows in benchmark.json)
| Views | Video | Len | Format | Hook pattern (paraphrased) | Measured |
|---|---|---|---|---|---|
| 67.6M | [Zack — How Electrical Outlets Work](https://www.youtube.com/shorts/0BZ1C83I2R4) | 24 s | Z | opens on the action (plug into socket), camera dives *into* the wall to a miniature world | ~4 s per visual beat, VO at 0.3 s |
| 32.3M | [Zack — He Fell 60 Feet Into A Well](https://www.youtube.com/shorts/N1VSv7-h5Xc) | 38 s | Z | character + danger in 1st second, caption "He slipped" | long follow-cam takes |
| 27.4M | [Real Engineering — Hidden Code in the Mars Landing](https://www.youtube.com/shorts/sJdYAsnvQo8) | 58 s | R | "you may have noticed [odd detail] in [famous footage]" | 2.7 words/s, 6 cuts |
| 21.7M | [Zack — What To Do If Your Car Sinks?](https://www.youtube.com/shorts/p832whe8hrI) | 54 s | Z | survival question, viewer self-insert | metadata |
| 21.3M | [Zack — How Pencil Sharpeners Work](https://www.youtube.com/shorts/RQ6-QBj-tYE) | 35 s | Z | object in use → inside, tiny people run the mechanism | ~5 s beats |
| 20.0M | [Zack — How Fighter Jets Land On Aircraft Carriers](https://www.youtube.com/shorts/ouss9FuL5Lk) | 29 s | Z | starts mid-sentence on the action | ~3 s shots; **sentence loop** (last line completes into first) |
| 15.2M | [Real Engineering — F-35's Secret Weapon](https://www.youtube.com/shorts/WXfU18JizZM) | 58 s | R | "[famous machine]'s secret [X]" | metadata |
| 12.2M | [B1M — Japan Is Hollowing Out a MOUNTAIN](https://www.youtube.com/shorts/Eucr9qMN8Fc) | 46 s | B | "This [thing] in [place] is being [verb]ed to build one of the craziest…" + ALL-CAPS top title card w/ one coloured word | **1.8 s per shot**, VO at 0.1 s, **ends mid-sentence** ("…which is why") → loop |
| 4.85M | [Mustard — Flying Aircraft Carriers Actually Existed](https://www.youtube.com/shorts/i2ySKZo2eQ0) | 80 s | M | archival photo + "actually existed" claim | 2.9 s per shot |
| 4.75M | [Mustard — Antarctic Snow Cruiser](https://www.youtube.com/shorts/xtMGTMR7sH0) | 59 s | M | in medias res with stakes ("everything to survive 6 months") | ends with long-form CTA |
| 3.51M | [B1M — Pumps Deep Below the Atlantic](https://www.youtube.com/shorts/GyEai9o2KUM) | 52 s | B | presenter at an extreme number (190 m deep) | subs |
| 3.21M | [Practical Engineering — Name That Infrastructure 16](https://www.youtube.com/shorts/3GUpquh6ctc) | 58 s | Q | quiz: guess before the reveal | metadata |
| 3.09M | [Fascinating Horror — Nicholas White](https://www.youtube.com/shorts/gqKgI0neDpU) | 57 s | F | "THIS is [person], who [extreme thing] for [N hours]" | ironic twist end |
| 2.93M | [ArmadaHub — How a Bullet Works](https://www.youtube.com/shorts/Wm4YFheQoyw) | 75 s | A | "How a [object] works – 3D animation" | 16:9 still did 2.9M |
| 2.39M | [Jared Owen — Inside of Big Ben](https://www.youtube.com/shorts/unQjxm7DGAk) | 59 s | J | "For the last [N] years, the only way to [X] is…" | 2.8 s shots, **3.7 words/s**, black-box ALL-CAPS captions |
| 1.29M | [Jared Owen — Titanic](https://www.youtube.com/shorts/zhgsVOqG2vs) | 59 s | J | "Most people know [famous thing]…" | scale-comparison ending |
| 1.27M | [Animagraffs — How airliner brakes work](https://www.youtube.com/shorts/tNLV1n2-vCM) | 29 s | A | silent 2 s on a clean 3D object + top label | **one continuous take**, exploded/x-ray |
| 932k | [Branch — How GPUs Are Printed With Light](https://www.youtube.com/shorts/_gbDFq5h9KI) | 59 s | A | "Inside this [object] is [huge number] of [parts]" | one continuous powers-of-ten zoom |
| 129k | [Plainly Difficult — East Palestine derailment](https://www.youtube.com/shorts/7nx-YtpPt5A) | 59 s | — | "what we know so far…" news recap, 4:5 | **anti-pattern**: slow recap open |
| 148k | [Esri — Animated Maps: Submarine Cables](https://www.youtube.com/shorts/6dkiqJ_IZGw) | 85 s | — | generic map animation of *our* topic | **anti-pattern**: map alone ≠ hook |

## 3. Techniques to adopt (ranked by views-per-effort, all feasible on our free stack)
1. **Zack-style stylized 3D "inside world" (Z)** — cartoon-real low-poly Blender, warm saturated colours, soft studio light; camera *dives into* an everyday object and reveals the hidden system as a miniature world. Cheap: simple materials, few objects, preview-res Cycles OK. Ex: [outlets 67.6M](https://www.youtube.com/shorts/0BZ1C83I2R4), [sharpeners 21.3M](https://www.youtube.com/shorts/RQ6-QBj-tYE).
2. **Hook = the action in frame 0 + VO within 0.3 s** — no logo, no intro, no title card on 3D formats; start mid-action or mid-sentence. Ex: [fighter jets](https://www.youtube.com/shorts/ouss9FuL5Lk), [B1M VO at 0.1 s](https://www.youtube.com/shorts/Eucr9qMN8Fc).
3. **Loop ending** — last line is an unfinished fragment that the opening line completes; last frame matches first frame's composition. Ex: [B1M "…which is why"](https://www.youtube.com/shorts/Eucr9qMN8Fc), [fighter jets](https://www.youtube.com/shorts/ouss9FuL5Lk).
4. **Shorter: 25–40 s** for how-it-works (Zack 24–38 s top hits). 45–60 s only for story/failure formats (B1M/Mustard/FH).
5. **A new visual beat every 2–4 s** (cut, or a camera move that changes scale/subject) — B1M 1.8 s, Jared/Mustard ~2.8 s, Zack ~3–4 s beats inside continuous moves. Our style test held one shot for 7.8 s → too slow.
6. **Captions: 1–3 words, white bold, soft shadow, centre-lower, no box** (Zack) — or Jared's black-box ALL CAPS for the cutaway format. Narration pace 2.7–3.7 words/s (ours: ~2.8 ✓).
7. **Title pattern**: "How [Everyday Thing] Works 🤔" / "What Happens If [X] 😨" / "[Thing] Actually Existed" / "Why [X] Is [Superlative]" — one emoji, sentence case, ≤ 50 chars.
8. **Topic choice**: everyday objects/experiences the viewer touches daily (outlet, sharpener, phone, toilet, elevator), survival "what to do if", and famous-thing hidden details. Infrastructure topics must be *anchored on something in the viewer's hand* (e.g. "your phone → the ocean cable").
Not adopted now: presenter-on-location (B1M Fred Mills), licensed stock-footage montages (B1M) — cost/licence; quiz series (Q) is cheap and worth a later test.

## 4. Clone templates (step by step for our pipeline)
### Template Z — "How X Works" stylized 3D inside-world (primary)
1. Topic: everyday object/experience → hidden system. Title "How [X] Works 🤔".
2. Script 70–100 words, 25–40 s, 2.8–3.2 w/s, 6–9 beats; sentence 1 starts on the action; no "In this video".
3. Shot list: S1 hero object in use (0–2 s) → S2 camera pushes through surface (2–4 s) → S3–S6 miniature world shows the mechanism, one idea per beat, each beat 3–4 s with a scale change → S7 consequence/reaction → S8 camera pulls back to the S1 composition.
4. Look: stylized 3D (bevelled primitives, saturated albedo, soft area key + warm rim, light AgX contrast, mild DOF), tiny "worker" figures optional (simple capsule people).
5. Captions 1–3 words white/shadow centre-lower; no other text except one key number if essential.
6. Audio: VO −14 LUFS + foley SFX on every visual event (whoosh on camera dives, clicks/clunks on mechanisms) + very low music bed.
7. Loop: final VO fragment completes into line 1; final frame = first frame composition.
8. QA: hook frame non-black at t=0, VO onset ≤ 0.3 s, ≥ 1 visual change per 4 s (scene-diff check), last/first frame diff small.
### Template B — "This [thing] is being [done]" fast-cut fact short (for big infrastructure news)
1. Line 1: "This [thing] in [place] is [doing extreme thing] to [build/achieve superlative]." 2. Top ALL-CAPS 3-line title card held 3 s with one accent word. 3. Shots 1.5–2 s each (our Blender shots + AI stills with Ken Burns). 4. 40–50 s. 5. End mid-sentence for loop.
### Template J — 3D cutaway tour (Jared Owen)
1. "For the last [N] years, the only way to [X] was…" 2. One clean 3D model; orbit, vertical pan, x-ray cutaway; cut every ~3 s between angles. 3. Black-box ALL-CAPS 2–4-word captions. 4. End on a named-part reveal or scale comparison.
### Template F — Failure/disaster story (Fascinating Horror × Zack story)
1. "THIS is [person/structure], [extreme situation] for [N]." 2. Stylized 3D re-enactment, follow-cam, timeline beats every 3–4 s. 3. Official cause stated as finding with source. 4. Ironic/twist last line. 45–60 s.
### Template R — hidden detail in famous footage
1. "You may have noticed [odd detail] in [famous image]." 2. Recreate the detail ourselves in 3D (never their footage). 3. Decode/reveal. Good for later.

## 5. Revised hs_001 plan (Template Z) — see `storyboards/hs_001_v2_shotplan.json`
Title: **"How Your Internet Crosses The Ocean 🤔"** (alt: "Your Internet Is Under The Ocean 😮"). ~32 s, 8 beats, beat every ~4 s, sentence loop.
| # | t | Visual (all ours) | VO (draft, sourced) |
|---|---|---|---|
| 1 | 0–3 s | stylized seabed: thick cable on sand, light pulse races along it; camera tracking low (this frame = final frame) | "…this cable on the bottom of the ocean. It's how this video reached you." |
| 2 | 3–7 | camera rises out of the water to the globe, routes light up fast | "More than six hundred of them, active and planned, wrap the planet." (TeleGeography) |
| 3 | 7–11 | cartoon cable ship, cable spooling off a stern wheel into the sea | "Ships lay them across thousands of kilometers of sea floor." (TeleGeography: up to ~20,000 km) |
| 4 | 11–14 | shallow water: plough sled burying the cable in a trench | "Near the shore, they're buried for protection." (TeleGeography) |
| 5 | 14–19 | exploded cable (done) — faster, 3 beats | "Out deep it's about as wide as a garden hose. Inside: steel, copper, and hair-thin glass." (TeleGeography) |
| 6 | 19–23 | macro inside fibre: laser pulses streak past camera | "Lasers fire light down those fibers, carrying your data." (TeleGeography) |
| 7 | 23–27 | ship anchor drags across seabed, snags cable, spark | "But about 150 to 200 times a year, one breaks, mostly from fishing gear and anchors." (ICPC) |
| 8 | 27–32 | repair ship grapnel lifts cable; camera dives back down to the S1 composition | "Traffic reroutes, a repair ship sails out, and the next time you open a video, it travels through…" (ICPC) → loops to beat 1 |
Production: 5 new Blender shots (seabed pulse, ship laying, plough, fibre macro, anchor + grapnel) + reuse globe/cross-section re-styled warmer/stylized; preview at 540x960/15 fps on the box ≈ 40–60 CPU-min total → OK in slices; final 1080x1920 → cloud agent. SFX needed (CC0, e.g. OpenGameArt/Freesound CC0 filter) — PENDING.

## 6. YouTube upload path (priority platform)
- Existing uploader: `/workspace/wt-upload/packages/upload` (shorts-labs, YouTube Data API OAuth) — reusable code; needs **our own** OAuth client + token for the new channel (not the other bot's).
- Current API facts (checked 2026-11-03): `videos.insert` has its own bucket of **100 calls/day**, 1 unit each (revision history 2026-06-01; cost cut from ~1600 to ~100 units on 2025-12-04); videos from **unverified API projects are no longer forced private** (videos.insert reference + Google issue tracker 572863050); `status.publishAt` scheduling works; `status.containsSyntheticMedia` exists for AI disclosure. Sources: https://developers.google.com/youtube/v3/docs/videos/insert , https://developers.google.com/youtube/v3/revision_history , https://issuetracker.google.com/issues/572863050
- Blocker: no channel/OAuth for Hidden Systems yet; public posting needs explicit user approval.
