# Hidden Systems vs popular 3D / teardown Shorts — 2026-11-10

Access date: 2026-11-10, about 08:47–08:56 KST.
Method: our stats from Hidden Systems OAuth (`tools/youtube_upload.access_token`, scopes upload + readonly + force-ssl). YouTube Analytics returned 403 (API not enabled on the GCP project) — public Data API stats used instead. Competitor metadata, auto-captions and low-res mp4s via yt-dlp (no API key). Frames extracted with ffmpeg at 0/1/2/3 s plus mid/last. Downloads deleted after extraction. Frames are for analysis only — do not reuse in our videos.

Labels: **FACT** = measured or fetched this turn. **INFERENCE** = interpretation. **ASSUMPTION** = testable guess.

## 1. Our channel snapshot (FACT)

Channel `UCVmFq5azypW651i7pZJdcUg` (@hiddensystemsx), created 2026-11-01 21:47 KST.
Fetched 2026-11-10 ~08:48 KST: **8 subscribers, 6,376 views, 6 public videos**.

| id | video | title | privacy | publishedAt (KST) | dur | views | likes | like rate | comments |
|---|---|---|---|---|---|---|---|---|---|
| hs_005 | [S9cHzJWA23I](https://www.youtube.com/shorts/S9cHzJWA23I) | iPhone Duo Crackgate: Is The Hinge Cracking Screens? 🤔 | public | 2026-11-04 22:00 | 44s | 2014 | 17 | 0.84% | 0 |
| hs_003 | [p7deZ63Ws3M](https://www.youtube.com/shorts/p7deZ63Ws3M) | What's Inside A Clicky Pen? 🤔 | public | 2026-11-03 23:21 | 40s | 1780 | 11 | 0.62% | 1 |
| hs_007 | [yEotzvW2Bcc](https://www.youtube.com/shorts/yEotzvW2Bcc) | Tesla Optimus Hand: Why Musk Says It's The Hardest Part 🤔 | public | 2026-11-05 22:00 | 40s | 1207 | 17 | 1.41% | 1 |
| hs_014 | [P-fHdBOYnxA](https://www.youtube.com/shorts/P-fHdBOYnxA) | Padlock: How The Right Key Actually Works 🤔 | public | 2026-11-05 17:22 | 40s | 1182 | 21 | 1.78% | 0 |
| hs_006 | [K_1DBCuLaXI](https://www.youtube.com/shorts/K_1DBCuLaXI) | Tesla Roadster Thrusters: How It Flies On Air 🤔 | public | 2026-11-07 22:00 | 41s | 195 | 0 | 0% | 0 |
| hs_008 | [V7-KnUtGAa4](https://www.youtube.com/shorts/V7-KnUtGAa4) | Undersea Cables: What's Inside The Internet's Lifeline? 🤔 | public | 2026-11-10 08:45 | 40s | 1 | 0 | — | 0 |

Still private + scheduled (FACT, not used for view comparison): hs_004 `KJoU2-f_5VM` 11/12 22:00, hs_009 `BBlKK3GfIN8` 11/14 10:00, hs_010 `TVLzXZ7b40M` 11/17 08:00, hs_011 `vz8H8SBYxSI` 11/19 19:00, hs_012 `QtMwV-x5GGw` 11/21 22:00, hs_013 `539y-GUC4I8` 11/24 10:00, hs_015 `z24RlT7BfCY` 11/28 19:00. All ~39–41 s.

Note (FACT): hs_014 was planned for 2026-11-26 08:00 KST in `publish/hs_014.json`, but the API now lists it **public** with 1,182 views and the highest like rate of our public set. hs_008's `publishedAt` is 2026-11-10 08:45 KST (not the planned 22:00); 1 view at fetch — too new to judge.

Rough views/day since `publishedAt` (INFERENCE): Crackgate ~370, pen ~280, Optimus ~270, padlock ~260, Roadster ~80. Roadster is the clear underperformer (2.5 days public, 195 views, 0 likes).

Audio on our six public files: integrated loudness about **−14.5 to −14.6 LUFS**, VO/SFX onset about **0.10–0.15 s** (FACT, ffmpeg ebur128 + RMS). Matches the pipeline target.

Loop (FACT, visual): pen last frame (39.37 s) matches the assembled-pen first frame; padlock last frame matches its first. Pen last caption is the unfinished "So now you know why" (storyboard intends it to run into line 1).

## 2. Competitor sample (FACT)

Channels checked via `@handle/shorts` and yt-dlp metadata this turn. Subscriber counts from yt-dlp `channel_follower_count`.

| Channel | subs | What they are | Shorts note |
|---|---|---|---|
| Zack D. Films | 29.6M | stylized 3D, in-use open then “inside world” | dominant how-it-works Shorts; recent tab also has story/fiction |
| JerryRigEverything | 10.3M | live teardown / durability | not 3D; same iPhone Duo topic as hs_005 |
| Real Engineering | 5.12M | footage + hidden-detail Shorts | adjacent, not explode-assembly |
| Jared Owen | 4.45M | clean 3D cutaways, boxed captions | strong long-form how-it-works too (pen, lock) |
| Branch Education | 2.78M | continuous 3D zoom, dark cinematic | one-take scale journey |
| Mustard | 2.40M | archival + dramatic 3D | teaser-for-long-form, not our format |
| Animagraffs | 1.94M | photoreal exploded / x-ray 3D | **closest visual format** (11 Shorts, all aircraft systems) |
| ArmadaHub | 18.3k | 3D “how a bullet works” | small-channel outlier (2.95M views on one 75 s 16:9) |
| Lesics | — | long-form 3D how-it-works | **no Shorts tab** under `@Lesics` (same as 2026-11-03) |

Videos downloaded and framed (plus our six public):

| views | likes | dur | upload | channel | title | url |
|---|---|---|---|---|---|---|
| 72,691,488 | 927,047 | 24s | 2026-10-18 | Zack D. Films | How Electrical Outlets Work 🤔 | https://www.youtube.com/shorts/0BZ1C83I2R4 |
| 21,556,747 | 490,415 | 35s | 2026-10-23 | Zack D. Films | How Pencil Sharpeners Work 🤔 | https://www.youtube.com/shorts/RQ6-QBj-tYE |
| 20,786,023 | 426,838 | 29s | 2026-09-17 | Zack D. Films | How Fighter Jets Land On Aircraft Carriers 😮 | https://www.youtube.com/shorts/ouss9FuL5Lk |
| 2,948,760 | 18,992 | 75s | 2023-07-02 | ArmadaHub | How a Bullet Works 3D Animation | https://www.youtube.com/shorts/Wm4YFheQoyw |
| 2,395,673 | 123,272 | 59s | 2024-06-14 | Jared Owen | Inside of Big Ben #bigben | https://www.youtube.com/shorts/unQjxm7DGAk |
| 2,286,270 | 40,615 | 59s | 2025-06-20 | Jared Owen | A Typical Space Shuttle Mission \| #nasa | https://www.youtube.com/shorts/r8WOK_m8UVI |
| 1,266,807 | 26,288 | 29s | 2024-01-26 | Animagraffs | How airliner brakes work | https://www.youtube.com/shorts/tNLV1n2-vCM |
| 1,229,492 | 30,831 | 79s | 2026-10-25 | JerryRigEverything | I think i fixed the iPhone Duo... | https://www.youtube.com/shorts/ObVOK_RxduU |
| 1,210,957 | 33,962 | 46s | 2024-01-26 | Animagraffs | How an airliner APU (auxiliary power unit) works | https://www.youtube.com/shorts/06ByuQugBpU |
| 947,152 | 35,366 | 59s | 2026-08-07 | Branch Education | How GPUs Are Printed With Light | https://www.youtube.com/shorts/_gbDFq5h9KI |
| 746,324 | 18,460 | 30s | 2024-01-26 | Animagraffs | How airplane "air brakes" (thrust reversers) work | https://www.youtube.com/shorts/4sIIufPqUqY |
| 643,056 | 24,648 | 169s | 2026-10-27 | JerryRigEverything | BE GENTLE WITH YOUR NEW iPHONE DUO | https://www.youtube.com/shorts/-aaxRKDQFeM |
| 463,436 | 16,464 | 56s | 2026-07-09 | Branch Education | Zooming Into a CPU (It's Incredible) | https://www.youtube.com/shorts/Bez-2cvYja0 |
| 311,458 | 10,972 | 58s | 2024-01-26 | Animagraffs | How airplane landing gear works | https://www.youtube.com/shorts/5uoJ5AmL7PQ |

Hard scene-cuts (ffmpeg `scene>0.22`) are near zero on Animagraffs, Zack sharpeners, Branch, and most of ours (FACT). These are continuous-camera pieces; “pacing” is a scale/subject change, not a cut. JerryRig Duo has 13 hard cuts / 79 s (live handheld). Do not treat cut-count as a quality score for 3D how-it-works.

Same-topic long-form (not framed, metadata only): Jared Owen [How Does a Clicky Pen Work?](https://www.youtube.com/watch?v=Zv5Qa2kGL04) 903k / 196 s; [How does a Pin Tumbler Lock work?](https://www.youtube.com/watch?v=smIdInCQ-kU) 5.09M / 185 s; engineerguy [How a Retractable Ballpoint Pen Works](https://www.youtube.com/watch?v=MhVw-MHGv4s) 1.57M / 284 s.

## 3. Findings by dimension

### 3.1 Title

FACT — Zack’s two how-it-works hits use the same skeleton we already use: short everyday noun + “Works” + 🤔 (`How Electrical Outlets Work 🤔`, 34 characters; `How Pencil Sharpeners Work 🤔`, 31). Animagraffs is even plainer and has no emoji (`How airliner brakes work`, 24). Jared often uses “Inside of X” or “How does X work?”.

FACT — Our titles keep keyword-first + 🤔, but several are long compound lines: Crackgate 56 characters, Optimus 59, Roadster 49, cables 57. The pen title (32) is in the Zack-length band. Padlock (44) is mid.

INFERENCE — Length alone is not the ranking driver: Crackgate is our longest public title and our highest views. The split that matches the numbers is **topic**, not emoji: everyday object (pen, padlock) and timely news (Crackgate, Optimus) beat a speculative unreleased car (Roadster).

ASSUMPTION to test: everyday episodes should stay “How [thing] Works 🤔” / “What's Inside A [thing]? 🤔” (≤ ~40 characters). News episodes can keep a short keyword + one-stakes question, but drop the extra clause (`iPhone Duo: Why The Hinge Cracks 🤔` instead of `iPhone Duo Crackgate: Is The Hinge Cracking Screens? 🤔`).

Rule fit: **compatible**. The house rule is keyword-first and ending in 🤔, not “make it long.”

### 3.2 Thumbnail

FACT — Top 3D Shorts covers are almost textless and crop tight on the secret: Zack outlets uses a glowing cutaway machine interior with no words; Animagraffs brakes is a close brake-stack fill with only a small `ANIMAGRAFFS` watermark; Zack sharpeners is a curiosity still (beaver on a pencil inside the mechanism), no title type. Jared’s Shorts cover is just a video frame plus his in-video caption box.

FACT — Ours are a custom vertical card: huge condensed keyword (`CLICKY PEN`, `IPHONE DUO`, `PADLOCK`, `TESLA ROADSTER`, `OPTIMUS HAND`) plus a teal hook line (`HOW IT CLICKS`, `WHY IT CRACKS`, `FLIES ON AIR?`) and a smaller object underneath. On YouTube’s 16:9 `maxresdefault` these sit as a narrow cream strip with dark side bars.

INFERENCE — That layout is closer to long-form thumb language (the 2026-11-03 `research/thumbs_ref/README.md` already noted “Shorts covers = strong mechanism frame, little/no text”). The object loses the frame to the type. Optimus is the strongest of ours because the x-ray hand *is* the secret. Roadster is the weakest: a generic white sports car that does not read as the official Roadster, under large type.

Rule fit: **compatible with a caveat**. No house rule requires big thumb type (the 🤔 rule is for the YouTube title). Changing a `_final.jpg` still needs the owner’s approval before Routinizer sets it.

### 3.3 Hook (first 1–2 s, visual and words)

FACT — Zack outlets frame 0 is a hand pushing a plug into a wall socket (object in use, saturated blue wall). By 1 s the camera has already crossed the wall into a miniature interior. Zack sharpeners frame 0–1 s is a hand feeding a red pencil into a sharpener on a desk. JerryRig’s Duo short frame 0 is two hands peeling a real screen (the damage is visible immediately); auto-caption starts “I peeled” around 2.1 s. Animagraffs brakes holds a photoreal landing gear that fills the frame, with an on-screen title card; the x-ray starts at ~1 s; spoken VO (auto-caption) begins around 4.2 s (“there's a heavyduty carbon brake stack…”).

FACT — Our frame 0 is a cream-studio hero: pen close-up (good fill), folding phone (recognisable, **no crack**), toy-like cars in a jump, static robot hand, a small floating padlock + key, a dark cable filling the frame. Spoken hooks from the storyboards / burned-in captions:

- pen: “this pen makes two clicks every time you press it.” (caption visible by 1 s)
- Crackgate: “iPhone Duo screens are cracking near the hinge, just days after launch.” (caption at 1–3 s) while the picture is an intact phone, then a generic explode — **the crack is not shown in the first 3 s**
- padlock: “Only one key opens this padlock…” — the picture is unchanged from 0 s through 3 s
- Roadster: “Tesla's new Roadster jumped over cars on air alone. What's inside?” — jump is staged at 0 s (good idea) but the cars read as toys
- Optimus: “Tesla's robot is in production. Musk says the hard part is the hand.” — explode by 2 s, silhouette kept (best of our early reveals)
- cables: news open about Taiwan / Hong Kong breaks, then a cut-face; by 2 s a colourful fibre cross-section fills the frame (strong visual, but scale “this is the internet” is not in the first frame)

INFERENCE — The weakest hook pattern we repeat is “name the mystery on a static assembled hero, explode later.” Competitors either start **in use** (Zack, JerryRig) or start **opening the object immediately while it stays large** (Animagraffs x-ray at 1 s). Crackgate’s words promise a crack the first three seconds never pay off.

Rule fit: **mostly compatible**. We can start the explode/x-ray or the in-use action inside 1.0–1.5 s without camera shake, boxed labels, or leaving the cream look. Adding Zack’s blue-wall living room or cartoon workers would fight the cream / clean-product rules — do not copy that part.

### 3.4 Render quality

FACT — Animagraffs looks like product visualisation: metal, rubber, transparency, contact shadows, the object stays sharp when ghosted. Zack is stylized rather than photoreal, but materials, lighting and an environment still read as a finished world (desk, skin, wood, copper pipes). Branch’s GPU card at 1 s is a recognisable commercial product on a dark stage.

FACT — Our cream lighting is consistent and clean (brand-positive). Pen and Optimus materials are the most convincing. Weak spots visible even at 360p: Roadster cars are primitive volumes with almost no Roadster identity (and 0 likes); the padlock key is a flat gold silhouette; Crackgate’s mid-hinge gears (23.8 s) read as toy cogs; when parts fly apart they lose surface detail because they shrink.

INFERENCE — “Clean 3D on cream” can look expensive (Animagraffs is cream-ish and does) or cheap (Roadster). The difference is likeness, materials and whether the subject fills the frame — not the background colour. This lines up with the house rule “real products must be recognisable as in their official photos (no logo).”

Rule fit: **compatible**. Raising likeness and materials is exactly the existing likeness rule.

### 3.5 Flow / structure

FACT — Shared 3D how-it-works spine: hero → inside → one idea per beat → reassemble. Animagraffs is a single continuous take, 29–46 s on the hits, x-ray by ~1 s, VO a bit later. Zack how-it-works hits are **shorter** (24 s and 35 s) than our 39–44 s. Branch is a 56–59 s continuous zoom that opens on a huge number (“28.3 billion transistors”). Our storyboards are 9–12 scenes, ~38–44 s, narration 110–132 words, with a repeated “Now slowly” mechanism hold then a real-speed recap (pen) or reassemble.

FACT — Padlock spends the entire first 3 s on one static composition (only the caption changes). Pen explodes by 1 s (good) but by 2–3 s the parts are tiny in a cream field. The satisfying teaching frames arrive later: pen ghosted cam at 21.7 s (“Its slanted teeth make it turn.”); padlock shear-line cutaway at 21.7 s (the frame that probably earns the 1.78% like rate).

INFERENCE — The spine is right. The leak is **time-to-first-reveal** and **subject scale during the explode**, not the 38–40 s length itself. Shortening toward Zack’s 24 s would fight the “full ~38–40 s narration” and “slow mechanism holds” rules; we should not do that. We should move the “wow, I see the secret” frame from ~20 s to ~1–3 s and keep the slow hold after.

Rule fit: **compatible** if we keep 38–40 s and the slow hold, and only front-load the reveal.

### 3.6 Direction / staging (연출)

FACT — Zack stages a complete miniature drama (hand, wall cross-section, character in an armchair, beaver in a gear train). Animagraffs stages like a museum exhibit: one hero object, slow orbit/push, ghost the shell, call out a named part (`rotors` in a boxed label — we forbid that). Jared stages architecture at human scale and pastes ALL-CAPS boxed captions (also forbidden). We stage a floating object in a cream void, burst-explode, then reassemble.

FACT — When we isolate a mechanism and keep it large (padlock pins on the key at 21.7 s; pen cam ghost at 21.7 s; Optimus explode at 2 s keeping the hand silhouette), the staging works. When we scatter parts to the edges (pen 2 s, Roadster 2 s) or hold a small hero in empty cream (padlock 0–3 s), the eye has nothing to lock onto.

INFERENCE — The Animagraffs move is the one that fits our brand: **ghost the shell, keep the assembly centered and large, push the camera slowly into the named part**. The Zack move we can borrow without breaking cream/no-shake is “start with the object being used” (a press of the pen, a key sliding in, a phone folding) as beat 0, then cross into the cream studio / x-ray. Do not add mascots, wall cutaways with furniture, or camera shake.

Rule fit: ghosting + in-use opener on cream = compatible. Boxed part labels, underlined type, and shake = **conflicts, skip**.

### 3.7 Other significant gaps

**Captions (FACT).** Ours are sentence-case, unboxed, lower-third, and usually a whole clause (“this pen makes two clicks”, “Inside the brass tip sits a metal ball,”). Jared uses 2–4-word ALL-CAPS black boxes. Animagraffs uses a top title card plus occasional boxed callouts. Branch uses boxed lower captions (“Inside this Nvidia Graphics Card”). Zack’s older how-it-works style (2026-11-03 notes) was 1–3 words, white, centered-lower, no box — we did not get English auto-captions for the two Zack how-it-works files this turn (none available).

INFERENCE — Keep our unboxed lower-third (house rule). Shorten the burned-in line to the surprise words; let TTS carry the full sentence. On cables at 2 s the caption sits on a dark cable — contrast risk.

**Narration tone (FACT).** Ours is sourced, calm, and marks estimates (Roadster storyboard ends “Until it ships, it's all Tesla's claims.”). Animagraffs is dry technical VO that starts after a visual beat. Zack is conversational and starts mid-action (“When coming into landing…” / “As it goes in to land…” on the fighter-jet short). JerryRig is first-person and playful.

INFERENCE — Do not copy Zack’s chatty tone if it means dropping sources. The usable piece is starting the first sentence on the action, not on a preamble.

**Sound (FACT).** Ours sit at about −14.5 LUFS with SFX written on storyboard beats (whoosh, click, hit). Animagraffs and Branch have a music bed from the first fraction of a second (APU peak in the first 1 s about −9.7 dBFS). Zack fighter jets is loud (I = −9.3 LUFS) and punchy from 0.1 s. Zack outlets measured unusually quiet (I = −25.2 LUFS) — treat with caution; the 360p audio track may not match the full mix.

INFERENCE — A very low music bed from t=0 plus a louder hook SFX (the two pen clicks, the key in the lock, the screen crack) would match Animagraffs without changing VO level.

**Loop (FACT).** We already design last-frame = first-frame and an unfinished last line (pen). Zack fighter jets and some B1M shorts (2026-11-03 notes) loop the *sentence* as well. Padlock’s last line is a complete sentence (“The right key is just the right heights.”) — weaker loop than the pen.

**Topic / view-to-sub (FACT + INFERENCE).** View-to-sub on an 8-subscriber, 9-day-old channel is not comparable to Zack (29.6M) or Animagraffs (1.94M) — every public video is an outlier on that ratio. Within *our* set, everyday + news (pen, padlock, Crackgate, Optimus) outperform speculative future hardware (Roadster). JerryRig’s two Duo shorts (643k and 1.23M) show the topic itself has demand; our 2,014 views in ~5.5 days on 8 subscribers is not a failure of topic. ArmadaHub’s 2.95M views / 18.3k subs (v/sub ≈ 161) is a small-channel 3D-mechanism outlier, but it is 16:9 and 75 s, so it is a weak format twin.

## 4. Ranked improvements (expected impact)

Each item: what they do vs what we do, then the concrete pipeline change. Conflicts with house rules are called out.

1. **Pay off the hook in the first second (visual).** They start in-use (Zack hand + plug / pencil) or show the damage immediately (JerryRig peel); Animagraffs is already x-raying by 1 s. We often hold a static cream hero and talk about the mystery — Crackgate says “cracking” while the phone is intact; padlock does not move for 3 s. *Change:* storyboard beat 1 (max ~1.5 s) must picture the claim — the pen clicking, the key entering, the fold tearing, the cable’s cut face — and the explode/x-ray must have started by 1.0 s. Engine: require a visual state-change in the first window; QA fail if frame 0 and frame 1.5 are nearly identical. **No rule conflict.**

2. **Explode without shrinking (ghost the shell).** Animagraffs keeps the object large and ghosts the outside; we burst parts into empty cream so the subject becomes a few specks (pen 2–3 s, Roadster 2 s). *Change:* default `explode_engine` to “ghost outer shell + local part motion + auto-fit so the subject covers ~60–80% of the frame.” Save the current fly-away burst for a 4–8 frame accent, not the whole beat. **No rule conflict** (fixes the known “parts look small” issue; still cream, still no shake).

3. **Thumbnails: fill the frame with the secret, cut the big type.** Their covers are a tight mechanism still with little or no text. Ours spend the top third on `CLICKY PEN` / `IPHONE DUO`. *Change:* `tools/thumb_*.py` should crop the hero mechanism (cam teeth, shear line, hinge crack, fibre core) and allow at most 1–3 words, or none. Keep the YouTube title as the keyword + 🤔. **No rule conflict**, but a new `_final.jpg` still needs owner approval.

4. **Stage beat 0 as “in use”, then enter the cream studio.** They give the object a human-scale context in frame 0. We always start with a floating product. *Change:* optional 1 s in-use opener on cream (a hand silhouette pressing the pen, a key at the keyway, the phone folding) then a slow push *into* the object — not a shake and not a Zack living-room set. **Compatible** if the background stays cream. Recreating Zack’s blue wall / furniture / mascots would **conflict** with the cream, clean-product look.

5. **Render likeness and materials on hero products.** Animagraffs/Branch read as real metal and real products. Our Roadster does not look like the official car (and is the only public episode with 0 likes). *Change:* product-library materials (clear, brushed metal, rubber) plus a likeness still check before READY, especially Tesla bodies. Do not approve a hero frame that fails “recognisable from the official photo.” **No rule conflict** — it *is* the likeness rule. Topic side-effect (INFERENCE): speculative unreleased hardware is harder to likeness-match and easier to underperform.

6. **Titles: keep 🤔, shorten the everyday ones.** Zack’s hits are 5 short words plus 🤔. Our pen title already matches; Roadster / Optimus / cables stack a brand, a part, and a second clause. *Change:* everyday backlog titles → `How [Thing] Works 🤔` or `What's Inside A [Thing]? 🤔` (≤ ~40 characters). News titles keep one keyword + one stakes question. **No rule conflict.**

7. **Captions and sound: punch the surprise, don’t caption the whole sentence.** They caption 1–4 words (or a title card we will not copy). We caption nearly every spoken clause. They often have a music bed from t=0; we are VO + spot SFX at −14.5 LUFS. *Change:* burned-in caption = 2–5 words in the lower third (still no box, no underline); TTS keeps the full 38–40 s sourced script. Add a very low music bed and make the hook SFX (two clicks, key bite, crack) louder than the later whooshes. Loop last lines should stay unfinished, like the pen, not wrap up like the padlock. **Boxed/ALL-CAPS/underlined captions would conflict — do not adopt Jared/Animagraffs labels.** Length stays 38–40 s (**do not** copy Zack’s 24 s runtime).

## 5. Evidence frames

Contact sheets (analysis composites, each < 200 KB):

- `research/benchmark_20261110/contact_hooks_0s.jpg` — hook at 0 s: Zack outlets, HS pen, Animagraffs brakes, HS padlock, Zack sharpener, HS Crackgate, Jared Big Ben, JerryRig Duo
- `research/benchmark_20261110/contact_reveal_1to3s.jpg` — reveal: Zack 1 s dive, HS pen 2 s scatter, Animagraffs 1 s x-ray, HS Crackgate 2 s explode-without-crack, Zack 3 s inside-world, HS padlock still-static at 3 s, HS Optimus 2 s, HS Roadster 2 s
- `research/benchmark_20261110/contact_thumbs.jpg` — covers: Zack / Animagraffs / HS pen / HS padlock / Zack sharpener / HS Crackgate / HS Optimus / HS Roadster
- `research/benchmark_20261110/contact_backgrounds.jpg` — backgrounds: Animagraffs cream, Lesics white, approved HS pen, engine-test horizon, Zack room, Branch dark, Jared environment, ArmadaHub slate, HS Model Y thumb, Matt Rittman set, JerryRig desk, recommended `#F4EFE4` swatch
- `research/benchmark_20261110/safezone_hs003_1s.jpg` — Shorts UI safe-zone overlay on hs_003 at 1 s (caption vs title/buttons)

Individual frames: `research/benchmark_20261110/frames/`.

Raw working copies (not committed): `/tmp/hs_bench/frames/`, `/tmp/hs_bench/thumbs/`, `/tmp/hs_bench/meta/*.info.json`. Mp4 downloads deleted.

## 6. Gaps that would change the ranking

- No YouTube Analytics (watch time, average view duration, traffic source, Shorts feed retention). A 403 on `youtubeanalytics.googleapis.com` this turn. If Crackgate’s 2,014 views have a 20% 3-second drop-off vs padlock, item 1 jumps even higher.
- hs_008 had 1 view; scheduled episodes have none. Do not read those as quality signals.
- Zack how-it-works files had no English auto-captions. Hook-line comparison for those two uses picture + title only.
- Measurements are from ≤360p encodes; material quality is a lower bound. Roadster’s toy look is obvious even at that resolution.
- Channel is nine days old with 8 subscribers. Absolute view gaps vs Zack/Animagraffs are not a production-quality verdict.

## 7. Backgrounds (added 2026-11-10 ~09:22 KST)

Why this section: the new explode-engine test stills (`out/engine_test/still_assembled.jpg` and `still_explode.jpg`, rendered 2026-11-10 08:37 KST) show a cool grey upper field, a visible horizon band, and a blown-out white floor. The question is whether our approved cream should stay, and what exact values stop that look.

Hex values below are median samples from edge patches of the frames (FACT, Pillow). A large top-vs-bottom delta plus a `#FFFFFF` floor is the horizon/blow-out signature.

### 7.1 What the reference channels actually use

| Channel / video | Background type | Sampled hex | Floor / horizon | Shadows | Contrast with product | Changes hook → explanation? |
|---|---|---|---|---|---|---|
| **Animagraffs** brakes / APU / reversers 0–3 s | Seamless cream studio void (closest twin to us) | `#EAE2CD` top and bottom (Δ 2) | No visible floor line | Soft, almost no cast blob; object “sits” by shading on itself | Warm cream vs metal/tyre — high | No. Same cream through the x-ray |
| **Lesics family** `SOgoejxzF8c` “How a Differential works?” (LearnEngineering.org watermark; yt-dlp lists the uploader as Sabin Civil Engineering, the Lesics founder’s channel. `@Lesics/videos` 404’d via yt-dlp this turn) | Flat near-white void | `#FDFDFD` at 0 s and 8 s | None | None under the floating car | White vs red body — high, a bit sterile | No. Stays white when the schematic drivetrain appears |
| **Jared Owen** Big Ben Short | Full environment (stone + sky) | sky/stone mix `#A4794D` / `#A97E4E` | Architecture *is* the set; no studio cyc | Hard sunlight shadows on the tower | Product *is* the environment | Stays on the building; captions change, not the world |
| **Jared Owen** long-form clicky pen `Zv5Qa2kGL04` (same object as hs_003) | Contextual workshop | `#1B1B1B` / diamond-plate `#7E7366` | Yes — metal floor | Hard contact shadows on the plate | Workshop vs pen (pen not yet in frame at 0–3 s) | Starts in a location, not a cream void |
| **Zack D. Films** outlets 0 s | Contextual room (hand, blue wall, socket) | wall `#6B93B7`, lower `#2D448E` (Δ 140) | Wall/baseboard, not a studio floor | Real-looking contact under the plug | Saturated blue vs white plug | **Yes** — by 1 s the camera is inside a miniature interior (`#5D7F9F` room) |
| **Zack** sharpeners 0 s | Contextual desk + cyan backdrop | `#3BC4E6` / desk paper `#F0F4F9` | Desk surface | Hand/object shadows on the desk | Cyan vs orange pencil | **Yes** — by 3 s a blue inside-world (`#43A2F5`) |
| **Branch Education** GPU | Dark cinematic studio / void | `#010002` top fading to `#565C79` (Δ ~296) | No hard horizon; vertical falloff | Product self-shadow, no cream disk | Dark vs silver card — high | No. Stays dark while zooming |
| **JerryRigEverything** Duo Short | Real messy room | mixed `#AC8FA8` / `#585155` | Real desk | Live photographic | Not a 3D studio | N/A (live) |
| **Matt Rittman** bowling alley (extra) | Black title card, then a full set | `#000000` then lane wood `#AA764A` | Yes — bowling lanes | Set lighting | Environment *is* the subject | **Yes** — black card → alley |
| **ArmadaHub** bullet (extra, 2.95M / 18.3k subs) | Dark slate studio | `#2B2B37` → `#41404E` (gentle falloff) | No hard line | Soft product self-shadow | Brass/copper pops on slate | No. Same dark studio at 0 s, 3 s, 8 s |

### 7.2 Our approved cream vs the engine test

| Source | Type | Hex | Floor / horizon | Shadow |
|---|---|---|---|---|
| hs_003 published video 0 s / 2 s (`p7deZ63Ws3M`) | Seamless cream void | top `#E8E6DA`, median edge `#DAD8CC`, Δ 21 | **None** | None at 0 s (object fills the frame); explode frames stay on the same cream |
| hs_003 approved thumb `out/thumbs/hs_003_final.jpg` | Same cream | top `#E8E4D9`, edge `#D6D2C9` | None | Faint warm blob under the floating parts |
| hs_012 approved thumb `out/thumbs/hs_012_final.jpg` | Flat cream | `#F3EFE4` (Δ 0) | None | None (car/chassis carry their own contact) |
| Storyboard scrim (hs_003 JSON `scrim_color`) | Designed paper | `#F7F6F2` (247, 246, 242) | — | — |
| Engine constant `CREAM` in `tools/explode_engine.py` | Intended world | `(0.90, 0.865, 0.80)` → `#E6DCCC` | code now says “no visible ground plane” | optional |
| **Engine test** `out/engine_test/still_assembled.jpg` | Broken cyc | top `#E3DED8`, bottom `#FFFFFF`, Δ 100, **75% of bottom samples blown to 255** | **Yes — a horizon band** | Floor reads as a hot white disk, not a shadow |

INFERENCE — The approved look is an *even cream void* (Animagraffs is the same family, just a touch warmer at `#EAE2CD`). The engine-test failure is not “wrong cream hex” so much as a **visible ground plane**: Eevee treated it as an opaque disk, the key light blew it to white, and the seam against the world became a horizon. That matches the comment already in `setup_camera` (lines 1029–1032).

INFERENCE — Evidence does **not** say we should abandon cream. The closest format twin (Animagraffs exploded/x-ray Shorts) and the Lesics-family schematic videos both use a light seamless void. Dark studios (Branch, ArmadaHub) and full environments (Zack, Jared, Rittman) are other genres. Switching our default to a dark studio or a bowling-alley set would fight the cream / clean / premium rule without a views-based reason.

### 7.3 Recommended default background spec (engine)

Keep cream. Make it a void, not a room.

- **Type:** flat world color, no gradient (a vertical gradient recreates a horizon).
- **World hex:** `#F4EFE4` (sRGB). This sits next to the approved hs_012 thumb `#F3EFE4` and the encoded hs_003 top `#E8E6DA`. Blender tuple: `(0.957, 0.937, 0.894)`. World background strength **1.00** (already the note in code: 0.85 read as a cooler grey-beige wash).
- **View transform:** Standard, look None (already).
- **Ground plane:** none. Do not add an opaque cream disk, even as a “cyc.” If a shadow catcher is required, it must be an invisible catcher (`is_shadow_catcher`, Cycles; do not rely on Eevee ignoring that flag).
- **Contact shadow:** optional, very soft. Opacity **0.12–0.18**, tint `#C4BBAE` (warm, not black), large radius. Same faint blob as the hs_003 thumb. Never strong enough to draw a horizon.
- **Vignette:** 0. Animagraffs and our approved episodes do not vignette.
- **Lights:** keep the cream-friendly key/fill/rim already in `setup_camera`; do not aim a hot key at a floor that should not exist.
- **1 s in-use hook:** stay on this same cream. A hand silhouette, a key at the keyway, or a fold can sit *on the cream void*. Do **not** switch to Zack’s blue wall or Jared’s workshop for the default. A contextual room is an optional later experiment, and if tried it must cut back to cream before the explode beat.

QA check: top-edge median and bottom-edge median should stay within about 25 RGB of each other, and no bottom patch should read `#FFFFFF`. The engine-test stills fail that check (Δ 100, 75% blown).

Sheet: `research/benchmark_20261110/contact_backgrounds.jpg`.

## 8. Will a “secret-part close-up, 0–3 words” thumbnail bring more views?

Honest answer: **it is a guess for Shorts-feed views, and a reasonable packaging choice for everything outside the feed.** It is not proven by our numbers or by the reference view counts.

### 8.1 How Shorts actually show a cover (FACT)

- In the Shorts feed the video **autoplays**. The swipe decision is a first-frame / first-second decision, not a tap on a still. YouTube’s own view definition (blog, 2026-08-24) now counts a view from the first frame; an “engaged view” is watching past the opening seconds. Same blog: a thumbnail you only glance at on Home/channel/suggested is an impression, not a view, until playback starts.
- Custom Shorts thumbnails *do* exist, and we already use them. Official Help ([Add custom thumbnails](https://support.google.com/youtube/answer/72431)): verified channels can upload a 9:16 image in YouTube Studio on a computer. That still is what people see on the channel page, search, suggested shelves, playlists, and shared links — not inside the swipe feed.
- YouTube’s Test & Compare / “A/B test titles & thumbnails” **cannot be used on Shorts**. Official Help ([A/B test titles & thumbnails](https://support.google.com/youtube/answer/16391400)): “You are not able to A/B test Shorts, Scheduled Lives, and Premiere videos at this time.” A video that becomes a Short also loses any previous test.

### 8.2 What the reference thumbs actually look like vs their views

From this turn’s covers (see `contact_thumbs.jpg`) plus view counts in §2:

- Zack outlets 72.7M and sharpeners 21.6M: **no text**, mid-video spectacle (the outlet cover is the glowing interior machine, *not* the plug-in first frame). Same channel, same no-text habit, wildly different view counts across their Shorts tab in general (story/fiction pieces on the recent tab range from 244k to 3.7M). INFERENCE: the no-text style rides along with a 29.6M-subscriber machine; it does not isolate “no text → more views.”
- Animagraffs: **little/no title type**, mechanism fill + small watermark. Brakes 1.27M vs landing gear 311k vs airliner frame 46k — **same thumb language, ~27× spread**. INFERENCE: topic/interest dominates thumb style on that channel.
- Jared: a video frame plus his in-video boxed caption. Big Ben 2.40M. Not a designed “secret close-up with 3 words.”
- Branch: dark cinematic product still, in-video boxed caption. GPU 947k vs CPU-zoom 463k — same look, 2× spread.

We cannot honestly say “close-up + 0–3 words caused these view counts.” The pattern that *is* consistent: successful 3D Shorts covers are **readable at a glance** (one object, high contrast, little clutter). That is packaging hygiene, not a views law.

### 8.3 Our own uploads do not give a thumb A/B

All six public episodes use the same v5 card: huge condensed keyword + teal hook line + object on cream (FACT, `maxresdefault` grabs this turn). The view spread is therefore not a thumbnail-style test.

| Episode | Thumb contents | Views | Like rate |
|---|---|---|---|
| hs_005 Crackgate | Exploded phone + `IPHONE DUO` / `WHY IT CRACKS` | 2014 | 0.84% |
| hs_003 pen | Exploded pen + `CLICKY PEN` / `HOW IT CLICKS` | 1780 | 0.62% |
| hs_007 Optimus | X-ray hand (most “secret-part”) + `OPTIMUS HAND` / `NO MOTORS INSIDE?` | 1207 | 1.41% |
| hs_014 padlock | Sliced lock + `PADLOCK` / `WHAT'S INSIDE?` | 1182 | 1.78% |
| hs_006 Roadster | Assembled car + `TESLA ROADSTER` / `FLIES ON AIR?` | 195 | 0% |
| hs_008 cables | (same house card; 1 view — too new) | 1 | — |

The Roadster card is the most “full assembled product,” and it has the worst views — but it is also the weakest likeness, a speculative unreleased car, and the only public episode with 0 likes, with only ~2.5 days public. That is **confounded**. Optimus has the most secret-part thumb and only mid-pack views. Analytics (impressions, CTR, viewed-vs-swiped) is off, so we cannot see whether anyone tapped these tiles outside the feed.

### 8.4 Recommendation

- **Do not expect a thumb restyle to move Shorts-feed views.** Design the **first frame** as the real cover: object filling the frame on the cream void, the claim already visible (click, crack, key, cut-face). That is what the swipe sees.
- **Keep a custom 9:16 thumb** anyway (Help 72431; we are verified). It still works on the channel grid, search, suggested, and shares. For that surface, a tight secret-part crop with 0–3 words (or none) is the cleaner match to Zack/Animagraffs tiles and to our cream brand. It is a **guess with good packaging logic**, not a views forecast. A new `_final.jpg` still needs owner approval.
- **Do not drop the YouTube title’s keyword + 🤔** — that is search/browse text, separate from the image.
- **YouTube Test & Compare is not available for Shorts.** Do not plan an in-Studio thumb A/B.

A test we *can* run later, without pretending it is Test & Compare:

1. **First-frame test (this is the one that matters):** two similar everyday episodes, same title pattern and cream look, posted in the usual Tue/Thu/Sat slot. Vary only beat 0 (static hero vs in-use / paid-off claim). Judge **viewed vs swiped away** and average view duration at a fixed 24-hour mark — not lifetime views. That tests the feed gate.
2. **Shelf-tile test (optional):** on one already-public Short, change only the custom thumb (hold the first frame fixed) after owner approval. Without Analytics this is weak; with Analytics later, compare browse/search CTR before vs after, knowing the feed will not care.

If we can only do one thing next, do (1).

## 9. Overlooked factors (added 2026-11-10 ~09:26 KST)

These are the items from t153u that the earlier sections did not score. Measured this turn with ffprobe / yt-dlp format lists, frame HSV samples, caption bounding boxes, the YouTube Data API for comments, and a 1080×1920 overlay. YouTube does not publish a separate organic-Shorts safe-zone spec; the conservative box below is Google’s **vertical video-ad overlay** ([Universal safe zones for video ads](https://support.google.com/google-ads/answer/13547298), working doc measured as top 288 / bottom 672 / left 48 / right 192 px on 1080×1920). Organic chrome is a bit smaller (title + Subscribe + audio toward the bottom ~20%, action buttons in a right rail).

### 9.1 What we measured

**Lighting / rim / edge separation (FACT).** Engine already places a rim area light (energy 140, warm). On the approved pen 0 s the chrome tip reads, but silver-on-cream does not: padlock 1 s value-contrast (90th−10th percentile) is only 0.21 vs Animagraffs brakes 0.75. When we explode, contrast collapses further (pen 2 s = 0.07) because cream fills the frame and the parts go tiny. Optimus is the exception (black hand, contrast 0.80). Animagraffs stays on cream too — they separate with darker metal values and stronger specular, not a different background.

**Grading / saturation (FACT).** Interior mean saturation: our cream shots 0.06–0.17 (p75 ≈ 0.06); Animagraffs 0.07–0.09; Zack hook 0.26 (p75 0.41) and interior 0.38; Jared 0.43; Branch 0.45. We are in the Animagraffs family, not Zack’s. The gap vs Animagraffs is **contrast**, not saturation. Engine uses view transform Standard, look None — no extra grade.

**Depth of field and motion blur (FACT).** No `cycles.aperture` / DoF and no `use_motion_blur` in `explode_engine.py`. Approved frames are sharp edge-to-edge, same as Animagraffs product-viz. Zack’s interior has more atmosphere. Explode beats look like discrete poses, not a smeared burst.

**Lens / easing (FACT).** Engine lens 40 mm on a 36 mm vertical sensor (~48° vertical FOV) — a mild telephoto, appropriate for product work. Keyframes are Bezier + ease-in-out (`ease_keys`). Not a gap; leaving them.

**Shorts UI safe zones (FACT).** Premium captions use ASS Alignment 2 and `margin_v: 345` (`amp/captions.py`), so the bottom of the text sits at y ≈ 1920−345 = 1575 (about 82% down). On the hs_003 1 s frame the ink bbox measured **y 1524–1557, x 198–879**. That is:

- below Google’s safe floor (y 1248) by ~276 px
- sitting on top of the organic title / Subscribe / audio block (from ~y 1520)
- a long line’s right edge (x 879) kisses the 192 px right-rail reserved to x 888

Two-line captions on pen 2 s reached y 1374–1566. The code comment that 345 px is “clear of Shorts UI” is too optimistic for a 1–2 line title plus handle. Overlay: `research/benchmark_20261110/safezone_hs003_1s.jpg`.

**Scale cues (FACT).** Only verbal: pen “about one millimeter wide.” No hand, coin, or other silent scale object in the public episodes. Zack’s how-it-works hits open with a real-scale hand. Animagraffs uses the whole landing-gear as self-scale. Branch uses a number (“28.3 billion transistors”).

**Material micro-detail (FACT / INFERENCE).** Geometry builder supports an optional bevel; many parts are still smooth primitives. No scratch, fingerprint, or machining-noise maps on the approved episodes. Pen clip/tip have rounding; padlock key is a flat gold silhouette; Roadster reads as toy plastic. Animagraffs bevels and material splits (metal / rubber / carbon) do the work without looking dirty. Heavy scratches would fight our “clean, crisp” rule.

**Export / compression (FACT).** All six public uploads are **1080×1920 @ 30 fps**, same as Jared and Animagraffs (Animagraffs brakes is 24 fps). Zack outlets/sharpeners are **2160×3840 @ 30**. YouTube’s AVC 1080p ladder (format 780) allocated about 341 (pen), 487 (Crackgate), 341 (Roadster), 509 (Optimus), **197 (cables)**, 315 (padlock) kbps. The premium 1080 rung (format 616 / 270) is ~2.0–3.8 Mbps for us vs ~2.4 Mbps Animagraffs and ~3.8 Mbps Jared; Zack’s 4K rung is ~19 Mbps. Cables’ low AVC rate matches a dark, simple frame (YouTube spends fewer bits). Cream flats can band; we did not see heavy blockiness on the 1080-tall snippet of hs_003.

**Description, hashtags, pinned comment (FACT).** Our descriptions are the strong side: 4–5 hashtags (`#shorts` plus topic), sources listed, “Narration: AI voice · 3D animation,” no URL (matches the studio rule). Zack’s two how-it-works hits have empty descriptions in yt-dlp; Jared’s Big Ben is a short paragraph plus `#bigben #london #architecture`. Only hs_003 has a `firstComment` in publish JSON, and the channel account did post it: “Next time you click a pen, listen closely: can you hear both clicks? 👇”. The comments API did not return a pin flag; the text matches the draft. hs_005/006/008/014 have zero comments. hs_007 has one viewer comment (“Wow, that is a very stupid way to build the human hand…”).

**‘Did you know’ / comment bait (FACT).** The pen hook (“this pen makes two clicks”) is already a surprise beat, and the pinned question is bait. Other endings close the loop or add a disclaimer (“Until it ships, it’s all Tesla’s claims,” “Apple hasn’t confirmed the cause”) without asking anything. No on-screen “comment below,” which we should not add.

### 9.2 Ranked overlooked gaps

Cheap for the engine = a lighting/caption/shader/flag change, not a new model or 4K re-render.

1. **Captions sit under the Shorts title and next to the buttons.** They do this; we do “lower third” at 82% height, so the burned-in line is covered by @handle / title / Subscribe on the feed. *Fix:* keep captions unboxed and still in the lower part of the frame, but raise `PREMIUM.margin_v` from 345 to about **520–560** (text bottom near y 1360–1400) and set `MarginR` ≈ 200 so lines stay left of x 888. Prefer one short line (already the 2–5 word direction). House-rule note: this is the *upper* lower-third, not mid-frame — still compatible. **Cheap (captions.py), not even the 3D engine.** Highest confidence, highest feed impact.

2. **Silver and exploded parts lose the cream.** Animagraffs keeps metal darker and glossier than the void; our padlock and scattered pen parts blend into `#E8E6DA`. *Fix:* stronger rim (raise rim energy, slightly cooler than the key), a touch more fill-to-key ratio so the far edge is a bright hairline, and a value floor so “silver” albedos sit below the world color. Pair with the already-recommended invisible contact shadow. **Cheap for the engine.**

3. **No silent scale cue.** They show a hand or a whole known object; we only say “one millimeter.” *Fix:* on the scale beat, park a coin, finger silhouette, or the object in-use (pen clicking, key entering) on the same cream — geometry, not a boxed label. Reuse the 1 s in-use hook. **Mostly storyboard + a small library prop; engine-cheap if the prop exists.**

4. **No pinned question except the pen.** The one we posted is good bait; the other public videos have none, and Optimus already attracted an opinionated comment we could have steered. *Fix:* a `firstComment` on every publish JSON, posted and pinned after the video is public: one specific question that the surprise beat answers or opens (“Can you hear both clicks?”, “Which pin height do you think matters most?”). Not “comment / like / subscribe.” **Cheap, not engine.**

5. **The surprise beat is front-loaded, then we fade out.** Pen and padlock tell the secret early and end on a recap or a complete sentence. Zack/Jared often leave a twist or a named leftover. *Fix:* keep the sourced script, but reserve the last 2–3 s for one leftover fact or unfinished loop line (pen already does “So now you know why”) plus the pinned question. Crackgate’s “Apple hasn’t confirmed” is already a natural debate — pin that. **Cheap storyboard change.**

6. **Primitives look clean but cheap up close.** Missing default bevels and roughness variation, not dirt maps. *Fix:* default a small bevel on library parts and a faint roughness noise; skip visible scratches (conflicts with crisp/clean). **Cheap-to-medium for the engine.**

7. **Explode has no motion blur.** Parts jump to their ghost poses. *Fix:* enable Cycles motion blur at a short shutter (0.25–0.4) on explode/reassemble only; keep mechanism holds sharp. Do **not** add shallow DoF — that would fight “crisp” and make the slow hold harder to read. Animagraffs is also sharp. **Cheap flag in the engine.**

8. **We upload 1080, Zack uploads 4K.** Matching Animagraffs/Jared at 1080×1920 @ 30 is fine. A 4K upload would be a large render cost for a mild sharpness gain after YouTube’s transcode. *Fix if anything:* dither cream exports to reduce banding; don’t move the default render to 2160×3840. **Not cheap if we chase 4K; dither is cheap.**

Checked and not ranked as gaps: 40 mm + Bezier easing (already right); matching Zack’s saturation (would fight the cream look); rewriting descriptions (ours are already better than the empty Zack ones).
