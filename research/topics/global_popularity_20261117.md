# What actually performs globally in “how it works inside” Shorts

Access date: **2026-11-17, about 12:42–12:50 KST (Asia/Seoul)**.
Request: find what is performing *now* (2025–2026) in 3D / cutaway / mechanism shorts, using real counts only. The old 10-topic queue is one input, not the limit.

Labels: **FACT** = measured this turn from a cited source. **INFERENCE** = reading of those numbers. **ASSUMPTION** = testable guess. No invented counts.

## Method and limits

- **FACT.** Read-only YouTube Data API v3 (`channels.list`, `search.list`, `playlistItems.list`, `videos.list`) via the Hidden Systems OAuth token. Confirmed the token belonged to Hidden Systems (`UCVmFq5azypW651i7pZJdcUg`) before any call. No uploads, no writes, no Analytics calls.
- **FACT.** Snapshot: 56 handles resolved on purpose, plus high-view channels discovered in search; **320 channels** and **2,597 videos** with statistics written to a local temp file (not committed).
- **FACT.** YouTube’s `subscriberCount` is usually **rounded**. Video `viewCount` and channel total views are exact integers. Subscriber figures below are therefore “about”.
- **FACT.** `publishedAt` from the API is UTC. Dates below are converted to KST (UTC+9).
- **Limits (FACT).** This is not a complete census. `search.list` is biased toward titles that already match the query and toward already-popular videos. Only the latest 50 uploads were pulled for most channels, so older hits were caught only when a search or a known id found them. TikTok and Instagram Reels were **not** independently counted this turn (no reliable public API). The classic `@Lesics` handle returned **404** from both the Data API and yt-dlp.
- **Format filter.** A high view count is not enough. Repair, factory-floor, Minecraft, unboxing, news clips, and fiction Shorts are noted when they share an object with our queue, but they are **not** treated as format evidence for a 3D cutaway explainer.

Our own channel at this fetch (**FACT**, same API): Hidden Systems `@hiddensystemsx`, about **8 subscribers**, **7,116** channel views, **9** videos in `videoCount`. Public how-it-works Shorts on the channel remain in the low thousands (highest in this pull: “iPhone Duo Crackgate” 2,031 views, [S9cHzJWA23I](https://www.youtube.com/watch?v=S9cHzJWA23I)).

---

## 1. Channels actually pulling views in this niche

### A. Short-form 3D / stylized “how it works” (closest to us)

**Zack D. Films** (`@zackdfilms`, UCvz84_Q0BbvZThy75mbd-Dg) — **FACT.** About 29.7M subscribers, 83,344,459,771 channel views, 4,234 videos. The dominant how-it-works Shorts machine. It also posts fiction and nature-oddity Shorts; those are excluded from topic ranking. Stylized 3D, English voice, on-screen captions, “How X Works 🤔” titles, usually 24–43 s.

Top how-it-works Shorts in this pull (views are lifetime as of the fetch):

| Views | Length | Published (KST) | Title | URL |
|---:|---:|---|---|---|
| 255,732,028 | 32s | 2024-02-25 00:30 | How Stitches Work 😯 | https://www.youtube.com/watch?v=ttuKeS5k4Uo |
| 112,777,051 | 31s | 2025-07-28 04:00 | How This Expensive Wood Is Made 🤔 | https://www.youtube.com/watch?v=l1zhga0fi6g |
| 105,519,847 | 29s | 2024-03-24 23:30 | How A Derma Roller Works 🤔 | https://www.youtube.com/watch?v=yy5xxh0wt2U |
| 105,341,055 | 39s | 2025-04-01 02:30 | How Cheating Dice Work 🤔 | https://www.youtube.com/watch?v=tXfQ6cFf9Ek |
| 87,983,016 | 26s | 2024-03-22 23:30 | How Gas Pumps Know When To Stop⛽🤔 | https://www.youtube.com/watch?v=f5q30_MaYpg |
| 79,515,484 | 29s | 2024-01-21 00:30 | How A Bullet Works 🤔 | https://www.youtube.com/watch?v=DNfcjsU_Lx8 |
| 77,141,274 | 25s | 2026-10-18 21:30 | How Electrical Outlets Work 🤔 | https://www.youtube.com/watch?v=0BZ1C83I2R4 |
| 57,338,576 | 43s | 2025-07-26 04:30 | How To Trick Old Vending Machines 😮 | https://www.youtube.com/watch?v=5G_2m87Pfuk |
| 42,967,051 | 24s | 2024-03-13 23:30 | How A Ballpoint Pen Works 🤔 | https://www.youtube.com/watch?v=pUjQmZosqhU |
| 40,197,315 | 27s | 2023-06-22 23:47 | Why Airplane Toilets Are SO Loud 😖🚽 | https://www.youtube.com/watch?v=qXoX2gxMYL8 |
| 23,883,101 | 35s | 2026-10-23 23:30 | How Pencil Sharpeners Work 🤔 | https://www.youtube.com/watch?v=RQ6-QBj-tYE |
| 21,217,248 | 30s | 2026-09-18 02:30 | How Fighter Jets Land On Aircraft Carriers 😮 | https://www.youtube.com/watch?v=ouss9FuL5Lk |
| 16,334,432 | 27s | 2024-04-11 23:30 | How An AC Unit Works ❄️🤔 | https://www.youtube.com/watch?v=YdgUACO9ReY |
| 12,841,721 | 49s | 2026-09-20 02:30 | How A Car Differential Works 🤔 | https://www.youtube.com/watch?v=w-6mTTZgumA |

**INFERENCE.** In the last 14 months the same channel still mints 20M–110M-view mechanism Shorts (wood, dice, outlets, vending, pencil sharpener, carrier landing, differential). Everyday hidden mechanisms and “how does this everyday trick work” outperform prestige machines *and* our current Tesla/news topics.

**Engineer Explain in hindi** (`@engineerexplaininhindi`) — **FACT.** About 503k subscribers, **998,784,861** channel views, 593 videos, country **IN**. Stylized 3D, Hindi voice, often a direct remake of a Zack topic, 15–27 s. View-to-subscriber ratio is extreme.

| Views | Length | Published (KST) | Title | URL |
|---:|---:|---|---|---|
| 73,007,714 | 20s | 2025-07-28 18:17 | Infinite Chocolate Trick Explained (3D Animation in Hindi) | https://www.youtube.com/watch?v=oeBOgv9iU8s |
| 46,865,250 | 20s | 2025-07-29 17:31 | How To Trick Old Vending Machines (Hindi) | https://www.youtube.com/watch?v=ejaHgEgJ5vM |
| 41,074,572 | 27s | 2025-05-03 22:35 | How Far Could Your Bones Draw? | https://www.youtube.com/watch?v=VfGzBKkD-ug |
| 27,965,202 | 20s | 2025-07-22 17:03 | How A Hookah Works | https://www.youtube.com/watch?v=KHMZHRLFYfk |
| 23,671,600 | 18s | 2025-07-26 17:11 | This Trick Opens Any Zipper Bag | https://www.youtube.com/watch?v=sCJZM5b7HkI |
| 16,184,653 | 17s | 2025-02-23 19:43 | How A Well Works | https://www.youtube.com/watch?v=V3TV6pNAnus |

**INFERENCE.** The format travels into Hindi at the same scale as the English original when the object is already part of daily life in India (vending, hookah, zipper bag, well, AC — see Testified below). A wordless English version of these objects can still be aimed at that audience.

**Professor Of How** (`@professorofhow`) — **FACT.** About 16.2M subscribers, 8,377,058,819 channel views, 657 videos, country **IN**. 3D animation Shorts. In this pull: “How Bulletproof Jacket Works? (3D Animation)” **190,388,643** views, 60s, published 2022-04-10 11:45 KST, https://www.youtube.com/watch?v=M9XhqdwSAGI. Other Shorts in the sample include a falling-lift survival piece (30,715,619) and a Hindi brake-fail piece (16,859,990). This is a major India-based 3D how-it-works account, not a one-video fluke.

**Creative Learning** (`@creativelearning3d`) — **FACT.** About 1.26M subscribers, 884,091,269 views, 410 videos, country **IN**. Zack-style remakes: derma roller 29,975,913 views (2024-09-09 13:33 KST, https://www.youtube.com/watch?v=Q_fzWX3E4wE); stitches 26,246,202 views (2024-06-29 15:15 KST, https://www.youtube.com/watch?v=CGW2-_1VaRk). **INFERENCE.** Copies travel in India; the topic is doing the work as much as the original channel.

**Discover Inside** (`@discoverinsideworld`) — **FACT.** About 108k subscribers, 39,840,575 views, 104 videos, country **PK**. “How Does an ATM Count & Dispense Money?” **39,209,658** views, 41s, published 2026-07-25 05:07 KST, https://www.youtube.com/watch?v=NArAKj4zbB8. The next video in the same 50-upload sample has 71,620 views. **INFERENCE.** The ATM topic, not the channel’s usual baseline, created the hit.

**Know Art** (`@knowart`) — **FACT.** About 909k subscribers, 530,273,700 views, 165 videos. Short, almost wordless visual mechanisms, 11–17 s: ratchet straps **19,456,750** (2024-06-19 20:50 KST, https://www.youtube.com/watch?v=VU2d8kh0gLY); tractor “springs” 6,566,568 (12s); tailgate dampers 4,535,848 (16s, 2025-05-02); crosscut vs rip saws 3,449,815 (14s, 2026-01-13). **INFERENCE.** This is the closest high-performing *format cousin* to a wordless 12–18 s Hidden Systems short.

**DrawEngg** (`@drawengg`) — **FACT.** About 45.7k subscribers, 96,932,508 views, 30 videos, country **GB**. One 8-second mechanism loop, “Propeller Mechanical Design,” **96,604,707** views, published 2025-05-05 15:45 KST, https://www.youtube.com/watch?v=TJ13c0homSE. Almost the entire channel’s views sit on that one short. **INFERENCE.** A silent, looping mechanical motion can outperform a full narration when the motion itself is the hook — but it is a single-video outlier.

**CarGala** (`@cargalaofficial`, UC20iajoI-IZ9uHvFLq85fuw) — **FACT.** About 15.4k subscribers, 10,209,602 views, 509 videos, country **US**. Daily 3D cutaway car/machine Shorts, often ~11 s. “How a Hydraulic Clutch Actually Works” **7,292,546** views, 11s, published 2026-08-05 16:00 KST, https://www.youtube.com/watch?v=XTOBMBZ5Ovg. Two later clutch Shorts in the same sample: 180,051 and 14,704 views. **INFERENCE.** Vehicle cutaways can break out from a small channel; one topic can be 10× the next.

**Mechanistic** (`@mechanistic3d`) — **FACT.** About 414k subscribers, 118,448,385 views, 25 videos, country **SG**. “The Deadbeat Escapement Mechanism” **84,834,602** views, 40s, published 2022-10-10 21:35 KST, https://www.youtube.com/watch?v=DGSiZVBe5as. **Engineezy** (`@engineezy`, about 1.38M subscribers, Canada) hit **11,286,892** on “How Does an Escapement Actually Keep Time?” (60s, 2022-09-30 11:49 KST, https://www.youtube.com/watch?v=sk-2NTkRH8g). Watch insides are proven, even if the biggest hits are a few years old.

**TESTIFIED TECHNOLOGY** (`@testifiedtechnology`) — **FACT.** About 298k subscribers, 305,567,896 views, 308 videos, country **IN**. “How does ac works in Hindi animation shorts” **42,969,878** views, 37s, published 2025-04-30 23:30 KST, https://www.youtube.com/watch?v=VbjJqCrUN3o.

**Gun Mechanics** (`@thegunmechanics`) — **FACT.** About 111k subscribers, 482,656,977 views, 18 videos, country **IN**. “Beretta AR70223 3D Animation” **59,544,444** views, 11s, published 2025-03-30 12:02 KST, https://www.youtube.com/watch?v=a3ZjEr2BK2A. Firearms 3D is still a huge 2025 category, especially in India-based accounts.

Other India / SE Asia / LatAm accounts with hard Shorts evidence in this pull:

- **Fact2Fact** (`@fact2fact`, about 9.61M subscribers, IN): airplane evacuation slide 21,192,412 (2023-09-17 13:32 KST, https://www.youtube.com/watch?v=lNXTTPrrEQo); airplane toilet 10,723,681 (2023-09-18 13:32 KST, https://www.youtube.com/watch?v=UQdVU8r8R6U).
- **Indian scientist** (`@indianscientist137`, about 2.18M subscribers, IN): “How sewing machine works” 21,783,841, 19s, 2023-11-29 17:20 KST, https://www.youtube.com/watch?v=d4qLZSV6M8U.
- **Knowledge Park** (`@kknowledgeparkk`, about 45.7k subscribers, IN): “How Ball Work In Pen ?” 33,711,256, 32s, 2025-04-15 16:30 KST, https://www.youtube.com/watch?v=wc1KoYxu0qs.
- **Automobile Sinhala** (`@automobilesinhala4084`, about 38.6k subscribers): scooter “CVT Transmission” 20,704,002, 15s, 2025-10-28 23:55 KST, https://www.youtube.com/watch?v=dtnsxaK0ZBg.
- **Cris Kenji Aleatório** (`@criskenjialeatorio`, about 1.32M subscribers, country **BR**): “Como funciona um Derma Roller” 15,938,072, 26s, 2025-10-05 01:00 KST, https://www.youtube.com/watch?v=ONLQjm2-l60. **FACT.** A Portuguese remake of a proven English topic still does mid-tens of millions in Brazil.
- **singgih apriono** (`@singgihapriono`, about 66.1k subscribers, country **ID**): “begini cara kerja mesin jahit” 7,740,729, 11s, 2023-12-25 13:09 KST, https://www.youtube.com/watch?v=hPv2zyfMow0. The title also has `#reaction`, so this may be a reaction to someone else’s sewing-machine clip, not an original 3D film. Treat as **object interest in Indonesia**, not as a clean format comp.
- **VIDEOS YOUR CHOICE**: Hindi 3D “How ATM Works? / ATM Machine Kaise Kaam Karti Hai” 12,225,517, 56s, 2026-04-11 00:08 KST, https://www.youtube.com/watch?v=SZt6i-xg5pI.
- **A.k invention** (`@a.kinvention`, about 3,920 subscribers): “How Lock Works | 3D Animation” 4,696,342, 6s, 2025-10-03 00:06 KST, https://www.youtube.com/watch?v=_g5a1xYmyRY.
- **Inside Machines-TK** (`@insidemachines-tk`, about 10.1k subscribers, country **TN**): “How a Manual Gearbox Works” 5,668,777, 11s, 2026-10-16 02:57 KST, https://www.youtube.com/watch?v=gmA6wSPwjSQ.
- **Multicrafthub** (`@multicrafthub`, about 28.4k subscribers): “How a CVT Clutch System Works Under Acceleration” 6,667,561, 5s, 2026-09-26 21:00 KST, https://www.youtube.com/watch?v=ND99no00AKk.

### B. Prestige 3D long-form (weaker Shorts, still useful for topics)

**Jared Owen** (`@jaredowen`) — **FACT.** About 4.45M subscribers, 546,683,755 views, 122 videos, country **US**. Clean Blender cutaways. Long-form still leads: spacesuit 7,238,493 (2025-11-01 06:15 KST, https://www.youtube.com/watch?v=VRpHuznm0j0); pin-tumbler lock 5,097,768 (2017-08-25, https://www.youtube.com/watch?v=smIdInCQ-kU). Best Shorts in this pull: “Inside of Big Ben” 2,396,511 (60s, 2024-06-14 21:15 KST, https://www.youtube.com/watch?v=unQjxm7DGAk); “A Typical Space Shuttle Mission” 2,303,547 (60s, 2025-06-20 22:15 KST, https://www.youtube.com/watch?v=r8WOK_m8UVI). The spinoff `@jaredowenshorts` has only about 7,830 subscribers and 425,596 views. **INFERENCE.** Photoreal prestige 3D on Shorts usually lands in the 50k–2.5M band, not the 20M–100M Zack band.

**Animagraffs** (`@animagraffs`) — **FACT.** About 1.94M subscribers, 185,620,329 views, 48 videos, country **US**. Closest *visual* long-form to a photoreal cutaway. Long-form hits: car engine 19,699,562; jet airliner 19,480,433; mechanical watch 6,279,716 (2019-11-21 07:58 KST, https://www.youtube.com/watch?v=9_QsCLYs2mY). The Shorts tab is almost all aircraft systems from 2024-01-27 KST: airliner brakes 1,267,921 (https://www.youtube.com/watch?v=tNLV1n2-vCM); APU 1,212,417 (https://www.youtube.com/watch?v=06ByuQugBpU).

**Matt Rittman** (`@mattrittman`) — **FACT.** About 2.30M subscribers, 470,778,596 views, **16** videos, country **US**. Photoreal firearm and machine cutaways, mostly 2–8 minutes (some under 3 minutes, so they appear in a “≤180 s” Shorts cut). “How an AK-47 Works” 238,122,687 (142s, 2017-11-16 05:30 KST, https://www.youtube.com/watch?v=_eQLFVpOYm4); “How a Glock Works” 94,013,360 (175s, 2019-07-02 23:58 KST, https://www.youtube.com/watch?v=V2RDitgCaD0); pump shotgun 42,444,193; Kar98k 34,879,171. **INFERENCE.** Weapons-history cutaways have enormous long-tail demand. Whether Hidden Systems should enter that category is a brand/policy choice, not a demand question.

**Sabin Civil Engineering** (`@sabincivil`) — **FACT.** About 6.96M subscribers, 1,131,103,950 views, 273 videos, country **IN**. This is the current home of the former Learn Engineering / Lesics operation (the `@Lesics` handle itself 404’d this turn). Mostly long-form civil/structural explainers now. Not a Shorts leader in this pull.

Also resolved, but used only as context: Branch Education (about 2.78M, US; strong long-form chips/GPU, Shorts in a prior 2026-11-10 pull were under 1M), Deconstructed (443k, CA; Colosseum long-form 9,738,991; a 39s water-clock Short 3,100,941 on 2025-06-11), saVRee (278k, GB; industrial 3D, Shorts in the 100k band), 3D Living Studio (213k, US; ship/oil long-form, several 3–6M), Prof MAD (246k, LK; electronics long-form, top ~1.1M), The Engineering Mindset (4.50M), Practical Engineering (4.85M), Real Engineering (5.12M), Nucleus Medical Media (6.91M, body animation, long-form library).

---

## 2. Patterns (what the numbers actually say)

1. **The winning object is familiar, and the hook is a hidden surprise. (INFERENCE, from FACT views.)** “How does this thing I already touch actually work?” plus one unexpected trick: the pump that knows when to stop (88.0M), the outlet most people use every day (77.1M, and still climbing in Oct 2026), the ATM that counts notes (39.2M in 2026), the loud airplane toilet (40.2M + later remakes), the vending machine you can trick (57.3M / 46.9M Hindi), loaded dice (105.3M), stitches under the skin (255.7M). Prestige-only machines (a new Tesla, a named rocket) did not show up in the 10M+ Shorts list.

2. **India, Pakistan, and Brazil already run this exact format, often as remakes, and the view counts are not small. (FACT.)** Hindi 3D explainers regularly do 16M–73M in 2025. A Pakistan-based channel’s ATM short did 39.2M in July 2026. A Brazil channel’s Portuguese derma-roller remake did 15.9M in Oct 2025. Indonesia shows sewing-machine interest (7.7M), with the reaction caveat above. Scooter CVT is a South-Asia hit (20.7M in Oct 2025). **INFERENCE.** Wordless 1–2 word English labels are a good global strategy, *if* the object is already common in India, SE Asia, and LatAm (ATM, AC, scooter CVT, well pump, hookah, zipper, sewing machine, pressure cooker, ceiling fan as an object). English-only “derma roller / cheating dice” also remake well, so they are not off-limits.

3. **Length: the very biggest narrated hits cluster around 24–40 seconds; the wordless loop hits are often 5–18 seconds. (FACT.)** Among niche Shorts in this pull with ≥1M views and a parsed duration (n=212), the median length is **35 s**, the mean is **44 s**, and the largest buckets are 16–30 s and 31–45 s. Zack’s current monsters (outlets 25s, wood 31s, dice 39s, vending 43s, pencil 35s) sit there. Know Art, CarGala, DrawEngg, hookah, zipper, well, sewing, lock, and CVT clips that work are often **5–20 s**. **INFERENCE.** Hidden Systems’ 12–18 s wordless target matches the visual-loop cluster, not Zack’s narrated cluster. Going to ~25 s is justified when a mechanism needs one more beat; stretching to 40 s without a voice may be harder.

4. **A small channel can still break out on the right object. A big 3D channel can still miss on Shorts. (FACT.)** Discover Inside (108k) 39.2M on ATM vs ~70k on the next video. CarGala (15.4k) 7.3M on one clutch short. DrawEngg (45.7k) 96.6M on one 8 s loop. A.k invention (3.9k) 4.7M on a 6 s lock. Meanwhile Jared Owen Shorts and Animagraffs Shorts, with much higher production, usually stay in the low millions or below. **INFERENCE.** Topic choice and the first two seconds matter more than photoreal prestige. Our padlock short already existing at ~1.2k views does not kill the topic; the 3D lock short at 4.7M and Jared’s long-form 5.1M still support it — but it is mid-pack, not top.

5. **Loops, short literal titles, and a clear payoff are the repeated package. (FACT / INFERENCE.)** Winning titles are short and literal: “How Electrical Outlets Work,” “How Gas Pumps Know When To Stop,” “How Does an ATM Count & Dispense Money?,” “How A Hookah Works.” Emoji is common on Zack and Hindi remakes, and absent on Animagraffs and many visual-loop clips. Reuploads of Zack’s outlet short already have 5.7M–8.2M views within weeks of the original, so a hot topic gets crowded fast. A slightly different angle still works: Zack’s own follow-up “How Overloaded Outlets Start Fires 😱” has **13,029,543** views, 30s, published 2024-09-25 23:30 KST, https://www.youtube.com/watch?v=ZHp7uUqm218.

---

## 3. The old 10-topic queue, ranked by 3D-explainer evidence

Rank is by *format-matched* Shorts (3D / animation / cutaway “how it works”), not by repair, factory, or DIY views. Those other formats are mentioned only as object-interest signals.

1. **Fuel nozzle auto shut-off — strong. (FACT.)** Zack, “How Gas Pumps Know When To Stop,” **87,983,016** views, 26s, 2024-03-22 23:30 KST, https://www.youtube.com/watch?v=f5q30_MaYpg. This is the single strongest queue topic. Other “gas pump” hits in the pull were live mishap clips, not cutaways, and were not added to this rank.
2. **ATM cash dispenser — strong, and fresh. (FACT.)** Discover Inside, “How Does an ATM Count & Dispense Money?,” **39,209,658** views, 41s, 2026-07-25 05:07 KST, https://www.youtube.com/watch?v=NArAKj4zbB8 (the same channel’s next sampled video: 71,620 views). Hindi 3D remake: VIDEOS YOUR CHOICE, **12,225,517** views, 56s, 2026-04-11 00:08 KST, https://www.youtube.com/watch?v=SZt6i-xg5pI. Chocolate/DIY “ATM” science projects also do tens of millions in India, but those are crafts, not our format.
3. **Airplane toilet — strong and durable. (FACT.)** Zack, “Why Airplane Toilets Are SO Loud,” **40,197,315** views, 27s, 2023-06-22 23:47 KST, https://www.youtube.com/watch?v=qXoX2gxMYL8. Later remakes still work: Tech Master “What inside the Airplane washroom,” **13,455,127** views, 55s, 2025-09-07 17:25 KST, https://www.youtube.com/watch?v=jBhvtLCqX_Y; Fact2Fact “Why Airplane Toilet Is So Fast,” **10,723,681** views, 29s, 2023-09-18 13:32 KST, https://www.youtube.com/watch?v=UQdVU8r8R6U.
4. **Mechanical watch / escapement — strong but older. (FACT.)** Mechanistic, “The Deadbeat Escapement Mechanism,” **84,834,602** views, 40s, 2022-10-10 21:35 KST, https://www.youtube.com/watch?v=DGSiZVBe5as. Engineezy, **11,286,892** views, 60s, 2022-09-30 11:49 KST, https://www.youtube.com/watch?v=sk-2NTkRH8g. DailyWatch Talks, “This is how a mechanical watch works,” **4,546,051** views, 12s, 2022-10-20 20:35 KST, https://www.youtube.com/watch?v=Wb8d7pI4j3I. Animagraffs long-form: **6,279,716** views, https://www.youtube.com/watch?v=9_QsCLYs2mY. No 2025–2026 short in this pull reached those levels, but the mechanism itself is proven.
5. **Scooter CVT (not the brake) — solid, especially in South Asia. (FACT.)** Automobile Sinhala, “CVT Transmission” with a scooter emoji, **20,704,002** views, 15s, 2025-10-28 23:55 KST, https://www.youtube.com/watch?v=dtnsxaK0ZBg. Multicrafthub, “How a CVT Clutch System Works Under Acceleration,” **6,667,561** views, 5s, 2026-09-26 21:00 KST, https://www.youtube.com/watch?v=ND99no00AKk. **Scooter brake as a standalone topic had no comparable 3D-explainer hit** in this pull (the only brake-adjacent short found was an airplane multi-disc brake at 63,391 views).
6. **Padlock / pin tumbler — mid. (FACT.)** A.k invention, “How Lock Works | 3D Animation,” **4,696,342** views, 6s, 2025-10-03 00:06 KST, https://www.youtube.com/watch?v=_g5a1xYmyRY. Scienceverse “Padlock working Process,” **1,425,812** views, 38s, 2024-08-08 21:01 KST, https://www.youtube.com/watch?v=o-5FegqH-Y0. Jared Owen long-form pin tumbler: **5,097,768** views, https://www.youtube.com/watch?v=smIdInCQ-kU. Hidden Systems’ own padlock Short in this pull: **1,184** views (https://www.youtube.com/watch?v=P-fHdBOYnxA). The topic can work; it is not a top-tier Shorts winner in 2025–2026.
7. **Pressure cooker valve — modest. (FACT.)** The only clear how-it-works animation in the pull is Dynamic Yog, “Pressure Cooker कैसे work करता है?,” **2,164,276** views, 33s, 2024-04-14 01:15 KST, https://www.youtube.com/watch?v=wWbBMymB8AE, plus an older 16s animation at 426,766 views (https://www.youtube.com/watch?v=eCc3BXB-HhM). A 4,114,597-view short about preventing cooker explosions is a safety warning, not a cutaway. India interest is real; format evidence is only mid.
8. **Ceiling fan motor — weak format evidence, strong object interest in India. (FACT.)** No 3D “how the motor works inside” short in this pull reached a comparable level. High-view ceiling-fan Shorts were repair, winding, and factory clips (for example R.S Electrical Adviser “Ceiling Fan Coil Repair,” 83,465,338 views — different format). Science ABC’s long-form “Why Do Ceiling Fans Get So Dirty” had only 10,865 views. **INFERENCE.** The object is popular in India, but this search did not prove the cutaway-motor angle.
9. **Power bank — no 3D-explainer evidence. (FACT.)** Hits were product reviews and DIY builds (Harish Shorts 7,738,495; others lower). A 3D x-ray short found in the pull had 1,148 views. Hidden Systems’ own scheduled/private power-bank files showed 0 views and are not public evidence.
10. **Mosquito racket — no 3D-explainer evidence. (FACT.)** Hits were a holder idea (4,545,084) and a repair clip (3,352,279), not cutaway explainers.

---

## 4. Fifteen evidence-backed topics, any category

Ranked by 3D / animation / cutaway Shorts evidence, with 2025–2026 given extra weight. The old queue is marked. Views are lifetime counts at this fetch; copies are listed separately and are not added together.

1. **Fuel nozzle auto shut-off** (already in the queue) — Zack 87,983,016 (2024). Everyday, global, one-surprise hook.
2. **Electrical outlet** — Zack 77,141,274 (2026-10-18 KST 21:30, still very recent) plus a 13,029,543-view fire follow-up and several multi-million remakes. The hottest everyday object in this pull.
3. **ATM cash dispenser** (already in the queue) — 39,209,658 (2026) + Hindi 3D 12,225,517 (2026).
4. **Vending machine (how it takes money / old trick / first machine)** — Zack 57,338,576 (2025), Hindi remake 46,865,250 (2025), “How The First Vending Machine Worked” 30,130,320 (2025-02-26 22:30 KST, https://www.youtube.com/watch?v=3c1sjLnzO1M), “The Dollar Vending Machine Hack” 26,503,173 (2025-09-29 05:00 KST, https://www.youtube.com/watch?v=rnvEUqoyBeU).
5. **Cheating / loaded dice** — Zack 105,341,055 (2025) and “How Dice Switching Works” 24,172,490 (2025-10-11 21:30 KST, https://www.youtube.com/watch?v=C4SX363-HCs). A curiosity/trick mechanism, not an appliance, but the 2025 evidence is among the strongest in the niche.
6. **Airplane toilet** (already in the queue) — 40,197,315 + 13,455,127 (2025) + 10,723,681.
7. **Ballpoint pen** — Zack 42,967,051 (2024) and Knowledge Park (India) 33,711,256 (2025). Closer to our existing pen episode than pencil sharpeners, with fresh India proof.
8. **Derma roller** — Zack 105,519,847 (2024), Creative Learning India 29,975,913, Cris Kenji Aleatório Brazil 15,938,072 (2025). A body tool with proven global remakes.
9. **Home air conditioner** — Zack 16,334,432 (2024) and TESTIFIED TECHNOLOGY Hindi animation 42,969,878 (2025). Especially relevant to India, SE Asia, and LatAm heat.
10. **Pencil sharpener** — Zack 23,883,101 (2026-10-23, current). An older Curlykidlife short on the same object, “How A Pencil Sharpener REALLY Works,” has **247,538,037** views, 19s, published 2021-09-30 23:00 KST, https://www.youtube.com/watch?v=kluR4rpHmr8. That 2021 clip is cited only as object-interest history; it was not re-checked here as a 3D cutaway. The clean current 3D-explainer proof is Zack’s 23.9M.
11. **Stitches / wound closure** — Zack 255,732,028 (2024) and Creative Learning 26,246,202. The biggest single how-it-works short in the pull; slightly graphic, so a brand choice.
12. **Scooter CVT** (replace “scooter brake” in the queue) — 20,704,002 (2025) + 6,667,561 (2026).
13. **Mechanical watch / escapement** (already in the queue) — 84,834,602 / 11,286,892 / 4,546,051, plus Animagraffs long-form 6,279,716.
14. **Car differential or hydraulic clutch** — Zack differential 12,841,721 (2026-09-20) and CarGala clutch 7,292,546 (2026-08-05, 11s, small channel). Vehicle insides are working *now* in short cutaway form.
15. **Hookah, zipper, or well pump** (pick one India-weighted everyday object) — Engineer Explain in hindi: hookah 27,965,202 (2025), zipper-bag trick 23,671,600 (2025, 18s), well 16,184,653 (2025, 17s). These are the cleanest “objects people in India actually use” hits in the Hindi 3D set.

**Strong runners-up, not in the 15 so the list stays tight:** sewing machine (Indian scientist 21,783,841, 19s); ratchet strap (Know Art 19,456,750, 17s — closest wordless-loop cousin); “how expensive wood is made” (Zack 112,777,051, more of a process film than a cutaway); fighter-jet carrier landing (Zack 21,217,248, 2026); airplane evacuation slide (Fact2Fact 21,192,412); padlock (keep, but mid); propeller mechanism loop (DrawEngg 96,604,707 in 8s — motion hook, thin explanation).

**Firearms, listed because the views are real, not because they should be auto-queued. (FACT.)** Zack bullet 79,515,484; silencer 52,502,202; Gun Mechanics Beretta 59,544,444 (2025, 11s); Professor Of How bulletproof jacket 190,388,643; Matt Rittman Glock 94,013,360 and AK-47 238,122,687 (longer cutaways). Demand is not in doubt. Whether Hidden Systems should make this is a brand and policy decision for the owner.

**Topics from the old queue that should be demoted, not lead the next batch:** ceiling fan (object interest in India, weak cutaway proof), pressure cooker (only modest how-it-works views), power bank, mosquito racket, and scooter brake as a standalone lead.

---

## 5. Recommended production order for Hidden Systems

This order mixes hard 2025–2026 view proof, fit to a wordless 12–18 s cutaway with 1–2 word English labels, and objects that already work in India / SE Asia / LatAm. It is a recommendation, not a change to `queue_20261117.json`.

1. Fuel nozzle auto shut-off (already in the queue; strongest single proof)
2. Electrical outlet (hottest 2026 everyday object)
3. ATM cash dispenser (already in the queue; 2026 proof plus Hindi)
4. Airplane toilet (already in the queue; multi-year remakes)
5. Vending machine
6. Ballpoint pen, with pencil sharpener as a close pair
7. Home AC
8. Scooter CVT (not just the brake)
9. Mechanical watch / escapement (already in the queue)
10. One India-weighted everyday object: hookah, zipper, or well pump
11. Derma roller or stitches (body topics; owner taste)
12. Cheating dice
13. Car differential or clutch
14. Padlock (keep, mid evidence)
15. Sewing machine or ratchet strap (simple visual loop)

Stay at 12–18 s for the visual-loop topics (clutch, CVT, lock, zipper, well, sewing, ratchet). Allow ~25 s when the mechanism needs one more beat (outlet, ATM, fuel nozzle, toilet, AC). Do not stretch to 40 s without a voice unless a preview shows the loop still holds.

---

## 6. Evidence gaps

- **FACT.** TikTok and Instagram Reels were not independently counted this turn. Zack D. Films has a TikTok presence (`@zackdfilms92` appears in public web results), but no view counts from that app are used here.
- **FACT.** YouTube Analytics was not called (a 2026-11-10 attempt on this project returned 403). Channel `country` is the creator’s registered country, not the audience map. India/Brazil/Indonesia conclusions are from creator country, language in the title, and remake behavior, not from official geo analytics.
- **FACT.** `@Lesics` 404’d. Sabin Civil Engineering `@sabincivil` is the current related channel, and it is no longer a Shorts leader in this niche.
- This is not an exhaustive search of every object. Absence of a 3D ceiling-fan, power-bank, or mosquito-racket hit means “not found in this pull,” not “cannot work.”
- Lifetime view counts can include later re-promotion. Reuploads are cited separately and must not be summed with the original.
- Some high-view mid-tier clips may later be removed or reassigned; the ids and counts above are what the Data API returned at this fetch.

## Sources

- YouTube Data API v3, read-only, fetched 2026-11-17 about 12:42–12:50 KST, authenticated as Hidden Systems `UCVmFq5azypW651i7pZJdcUg`. Every view count, duration, and publish time in this file comes from that pull, unless a sentence explicitly points at a limit or a non-API check.
- Non-API checks this turn: yt-dlp against `https://www.youtube.com/@Lesics` returned HTTP 404, consistent with the Data API. Web search was used only to find handles and candidate titles, then those were verified with the API before a number was written down.
- Supporting context only, not a source for the counts above: `research/benchmark_20261110.md` (earlier competitor sample from 2026-11-10).
- Old queue used as one input: `research/topics/queue_20261117.json`.
