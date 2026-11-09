# Hidden Systems — playlist strategy (question-first)

Updated 2026-11-10 KST. Replaces product-bucket playlists (EV/Rockets/Gadgets/Everyday/Infrastructure) with viewer-question playlists. Source: owner doc "분해후조립 쇼츠 콘텐츠 — 무한 확장형 플레이리스트 전략". Live IDs in `publish/playlists.json`.

## Operating rule

Pick **one product**, then invent **3–5 independent Shorts** that land in different playlists. Do not hunt for a new product every episode. Reuse the same 3D model, component library, and animation modules.

One product → multiple Shorts. Each Short answers a different question and therefore belongs to exactly **one primary playlist**.

## The 5 playlists

| Key | Playlist | Viewer question | ID |
|---|---|---|---|
| `inside` | Inside Everything: What's Inside This Object? 🤔 | What's inside this object? | `PLUFb3V9Rlh9w` |
| `mechanical` | Mechanical Secrets: How Does This Mechanism Work? 🤔 | How does this mechanism actually work? | `PLNEtcvF2rYRY` |
| `tech` | Tech Uncovered: What Tech Hides Inside? 🤔 | What tech hides inside? | `PLasXrCn57L4Y` |
| `future` | Future Machines: How Will Future Machines Move? 🤔 | How will future machines move? | `PLXgoYAc2YwAk` |
| `breaks` | Why It Breaks: Why Does It Fail? 🤔 | Why does it break? | `PLRwo7bvTbNNI` |

Legacy key map (same IDs kept): `everyday→inside`, `infrastructure→mechanical`, `gadgets→tech`, `tesla→future`, `spacex→breaks`.

## Product selection criteria

Score a candidate before building it:

1. **3D model availability** — a separable public/ownable model exists.
2. **Part separation** — individual objects (spring, pin, gear, housing), not a single fused mesh.
3. **Visual appeal** — teardown reveals a surprising interior.
4. **Mechanism** — something actually moves.
5. **Derivative count** — same asset yields **≥3 independent** Shorts across playlists.
6. **Verifiability** — real structure/working principle can be checked (mark estimates clearly).

Prefer products that clear all six. Early pipeline should start with simple, easy-to-model objects: **pencil, pen, padlock, zipper, watch**.

## Example: one pencil → five angles

- Inside Everything — What's inside a pencil?
- Mechanical Secrets — How does a pencil sharpener cut wood?
- Tech Uncovered — What is graphite core actually made of? / HB vs 2B
- Future Machines — How does an automatic pencil-making machine work?
- Why It Breaks — Why does the lead keep snapping while sharpening?

Same product, different question and visual explanation. A zipper teardown belongs in Inside Everything; the zipper-teeth mating motion belongs in Mechanical Secrets.

## Asset reuse

Maintain a product database + component library (springs, gears, hinges, motors, pins). Remotion Shorts render engine keeps one design system and animation modules so new episodes reuse prior parts.

## Publish wiring

- Episode publish JSON: `"playlist": ["<key>"]` + `"playlistId": "<id>"` (one primary).
- Helper: `tools/youtube_playlists.py` (`list` / `ensure` / `add` / `add-publish`).
- Routinizer Hidden channel defaults `playlistId` to null and reads the value from each episode meta — keep meta in sync with this file.

See also `research/topics/backlog_by_product.md` for the working backlog.
