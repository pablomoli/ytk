# The experiment record — index to `docs/assets/`

The project is `ytk`, my personal knowledge system: it ingests YouTube videos,
Instagram posts and web articles into an Obsidian vault — a folder of markdown
notes — enriches them with a language model, and indexes everything for
semantic search. Roughly half the sections below are about rendering that
collection as a 3D map; the other half are about measuring whether the
collection's structure is real. Each section stands on its own and defines its
own terms; a few recur often enough to name here. The **corpus** is the set of
notes being measured. An **embedding** is the vector a text encoder produces
for a note, and **cosine similarity** between two of them is the usual stand-in
for "how related are these". **The cone** is this corpus's most consequential
geometric fact, found in section 12: every note leans in one shared direction,
so a large part of any two notes' apparent similarity is something the entire
collection has in common. **The gate** is the automated retrieval check that
nothing ships past. And a **null model** — the thing that turns most of these
numbers into findings — is the same measurement run on deliberately meaningless
data, so a score has something to be compared against.

`docs/assets/` is the chronological visual-experiment record of this project:
sixty-one numbered sections, each one folder with one `README.md`, holding the
figures, animations, sidecar data and working notes for a question that was
actually measured. The order is the order the work happened in, which is the
point — early sections do not know what later ones found, wrong predictions
stayed on the page, and the corrections are annotated in place rather than
edited away. Every section is reproducible from a script in `scripts/`, every
number was measured against real data, and no figure was redrawn to agree with
a later result.

Two files in `docs/assets/` are not sections:

- **[`docs/assets/README.md`](assets/README.md)** — the visualization
  house-style contract, and it is binding rather than advisory: design intent
  (maximize visibility and expression, geometry over labels, self-reporting),
  the palette with what each colour means, composition and framing rules, the
  manim cairo traps, and the checkpoints-vs-assets split. Read it before
  drawing any figure or chart anywhere in this repo.
- **[`docs/assets/README-two-lenses-program.md`](assets/README-two-lenses-program.md)**
  — the reconciled ledger for sections 22-25, re-read from the artifacts on
  disk and cross-checked across sections. Where those four sections disagree,
  the ledger is the arbiter. **Start there for anything about the two-lenses
  program.**

## The sections

| # | section | what it asked | what it found |
|---|---|---|---|
| 01 | [fog](assets/01-fog/README.md) | can the knowledge map's density field be rendered, and its filaments traced? | predictor-corrector ridge tracing turns 27 chained fragments into continuous strands; 98.3% of 4,067 notes sit within 2h of a 225-vertex skeleton (18x compression) |
| 02 | [picking](assets/02-picking/README.md) | does GPU colour-ID picking do what the shader claims, and is it faster? | an independent matplotlib reimplementation agrees with the block read; real headless-Chromium runs measure idle FPS and hover cost before and after |
| 03 | [flow-pulses](assets/03-flow-pulses/README.md) | what wavelength and speed should the strand pulse use? | one line of arithmetic over walked arclength; motion verified by pixel-diffing two frames, never by exit code |
| 04 | [ribbons](assets/04-ribbons/README.md) | `gl.LINES` cannot vary width — does the quad-expansion geometry hold on paper? | the vertex shader's screen-space perpendicular expansion recomputed and drawn without a GPU in the loop; density controls width |
| 05 | [bloom](assets/05-bloom/README.md) | is the numpy tuning pipeline a faithful model of the bloom shader? | the numpy side mirrors the shader's own approximations (9-tap kernel, same spacing, same downsample) and is compared against real GPU captures |
| 06 | [semantic-domains](assets/06-semantic-domains/README.md) | is the map's grouping axis a directory axis wearing semantic labels? | measured mass per candidate rule, provenance path slugs against grove buckets, with null-model separation |
| 07 | [time-machine](assets/07-time-machine/README.md) | what do note birth dates look like before a scrubber is built against them? | the distribution vetoes the obvious design — dates are piled at one end of the vault's life, not spread across it |
| 08 | [eval-gate-freeze](assets/08-eval-gate-freeze/README.md) | can the retrieval gate stop measuring corpus growth and start measuring quality? | frozen scoring on a grown corpus, with a deliberately injected regression as the red control |
| 09 | [heatmap-key-moments](assets/09-heatmap-key-moments/README.md) | do Claude-generated key moments land where people actually rewatch? | +0.044 lift over a per-video null (76.3% win rate) and about a third of an uploader's +0.121; the tempting "too many marks dilutes" story was noise (p = 0.060, R² = 0.040) |
| 10 | [tag-coherence](assets/10-tag-coherence/README.md) | do enrichment tags name real categories? | 58 of 69 scorable tags cohere beyond z = 2; the failures are format and utility labels, and `reference` scores z = −3.4 because it describes the reader, not the text |
| 11 | [animations](assets/11-animations/README.md) | can the two overnight experiments be explained in motion? | two manim scenes built entirely from the real sidecars — the size-matched null, and the replay curve |
| 12 | [embedding-geometry](assets/12-embedding-geometry/README.md) | 69 tag concepts in 1024 dimensions — is the space crowded? | not crowded, offset: every note sits at cosine 0.51 from one shared direction, and behind it a genuinely ~104-dimensional cloud |
| 13 | [space-3d](assets/13-space-3d/README.md) | a still 3D scatter is ambiguous — does the claim survive a moving camera? | three orbiting scenes over the same frozen coordinates; the camera is held across the highlight swap so only membership changes |
| 14 | [garden-allometry](assets/14-garden-allometry/README.md) | what scale and branching geometry should the garden trees use? | eight experiments against the real buckets and the renderer's own skeleton dump — taper, trunk allometry, tropism, persistence, roots |
| 15 | [plane-geometry](assets/15-plane-geometry/README.md) | two documents span a plane — is drawing it worth anything? | an arbitrary pair-plane inherits the offset and casts shadows 8.4x longer than chance; fitting axes to the neighbourhood beats picking better points, 3.3x vs 1.7x |
| 16 | [corpus-primer](assets/16-corpus-primer/README.md) | what do "the mean is 11x chance", the participation ratio and z = 17 actually mean? | three pedagogical figures, one concept each, companions to sections 12 and 15 |
| 17 | [corpus-growth](assets/17-corpus-growth/README.md) | do the geometric claims survive 15% more corpus? | the geometry holds (‖mean‖ 0.5104 → 0.5106, tag z at r = 0.984) and the roads do not pave themselves — 75 new notes moved path support by 0.008 |
| 18 | [sae-fingerprints](assets/18-sae-fingerprints/README.md) | can the shared cone, the tags and the roads be read as named SAE features? | the cone is 31 always-on features; 9 of 10 large tags have coherent feature sets; roads read as monotone vocabulary handover (rho = −1.0) — and production search was never touched |
| 19 | [rank-metrics](assets/19-rank-metrics/README.md) | do rank-based metrics beat cosine on an anisotropic space? | the night the null models won: rank metrics lose to cosine, CSLS flattening splits its prediction, and the cross-space correlation is taken back by its own shuffle |
| 20 | [query-spaces](assets/20-query-spaces/README.md) | what queries can a road between two interests express? | the highway runs through the densest country (support 0.750 vs 0.259) with zero bridge stops; no meaningfully weak bridges exist at tag level; extrapolation's usable leash is t ≤ 1.25 |
| 21 | [geometry](assets/21-geometry/README.md) | do toy-model polytopes and road intersections exist at production scale? | the digon: twelve cone features on the 1/2 plateau in six antipodal decoder pairs; 19 notes answer all 45 roads; the roundabout construct killed by its own criterion |
| 22 | [two-lenses](assets/22-two-lenses/README.md) | would a second embedding space see a different person? | yes — the same 532 notes sort by topic in Qwen (purity 0.718) and by register in the SAE space (0.949); side finding, the profile eval carries a ~0.19 noise floor |
| 23 | [style-lens](assets/23-style-lens/README.md) | can a purpose-built style embedder be the voice axis, and does voice survive inside one medium? | StyleDistance is a better and 20x cheaper voice meter with no topic bleed; structure survives inside YouTube, but the two voice lenses then stop agreeing (ARI 0.047) |
| 24 | [native-sae](assets/24-native-sae/README.md) | can a SAE trained on the production space make it natively interpretable? | annotation layer yes, replacement no: the head of the dictionary reproduces across runs and names subject matter, but a reconstructed index fails the retrieval gate at every config |
| 25 | [shared-private](assets/25-shared-private/README.md) | can the two lenses be decomposed into shared, topic-net-of-voice and voice-net-of-topic? | a large real shared subspace (25/25 held-out correlations beat a 200-permutation null) that is *topical*, so stripping it destroys the topic axis instead of de-biasing it |
| 26 | [medium-signal](assets/26-medium-signal/README.md) | does the profile's ranking change when the medium confound is removed from the save signal? | materially — production's #1 theme falls to 11th, 0/1000 medium-preserving shuffles move the ranking as far; the corrected signal shipped as `interest.medium_controlled` |
| 27 | [alpha-sensitivity](assets/27-alpha-sensitivity/README.md) | does the inherited alpha=7 still matter once the signal is medium-corrected? | yes — corrected tau(0,31) = 0.235, alpha<=1 beats 995+/1000 medium-preserving shuffles, 4 of 5 top slots are alpha's to give; the honest refit stays data-blocked (7 cross-source saves) |
| 28 | [honest-ladder](assets/28-honest-ladder/README.md) | the owner's playlist is curated — what happens when that intent is finally recorded? | the alpha thread dissolves: 322 "passive" YouTube notes were deliberate, honest tau(0,31) = 0.882 inside its own shuffle band, max share move 0.006; `medium_controlled` retired, playlist cache + coverage guard shipped |
| 29 | [planet-continents](assets/29-planet-continents/README.md) | can `/orb`'s radial layout be de-overlapped without destroying its continents? | yes, nearly for free — tangent repulsion converges by 40 iterations to 0% buried at the render threshold, keeping 49.7 of 52.2 points of ocean, silhouette 0.108 of 0.117, anchor 1.000, trust 0.8626 of 0.8646; slot-assignment k4 is second, every haversine arm dominated; the legacy `score()` gate measures a threshold the renderer doesn't draw (its theta 4.19° vs `TILE_HALF` 3.15°), and satisfying both costs a measured 4.6 points of ocean |
| 30 | [coastlines](assets/30-coastlines/README.md) | can the planet's land/sea boundary be drawn without a density knob? | yes — E29's ocean calibration is a contour level, not just a scalar: the coast is the iso-distance line at 5.09°, land covers 48% of the sphere, and the 32 wrap-aware continents name themselves from tile themes (the largest, 30% of the sphere, is agentic coding + systems engineering; discipline/self-taught learning is its own continent) — `continents.json` ships for a future /orb layer |
| 31 | [theme-planets](assets/31-theme-planets/README.md) | does each theme deserve its own survey, and how do sibling planets stay visually distinct? | refit beats slice on all five top themes (mean trust +0.039) so the #78 recursion justifies per-planet refits; refit worlds are Pangeas (71-85% land) while slices keep more ocean; the Sudarsky-translated taxonomy (activity→class, cohesion→saturation, n^(1/3)→size) degenerates on the top five — all hot, Batalha's caution realized — so size and saturation carry the separation |
| 32 | [galaxy](assets/32-galaxy/README.md) | does the sky over the theme planets need its own de-overlap pass, or is the centroid layout already legible? | the galaxy is free — planet centroids under the map's own projection hold hidden disc area under 5% up to K* = 3.00° per n^(1/3) (the tile-size floor is 1.34°), with map agreement rho 0.710 clear of the shuffled null (0.139) and the self-fitted control's floor (0.482); spreading (B) buys a near-triple sky (K* 8.50°) at measured anchor cost; the mid-tail delivers classes III and IV but 16 of 18 planets are still class V — `galaxy.json` ships arm A |
| 33 | [channels](assets/33-channels/README.md) | which orbital channels — moons, rings, spin — carry real structure, when each must beat its own null before it renders? | moons: 9/18 planets reproduce internal hierarchy geometry but only 2 bear a discrete satellite (gradients-not-clusters, one level down); rings: 8/18 earn a partner pair against the per-planet max-z permutation null (strongest: neural network geometry → transformer internals, z 13.4) after the registered share-gate was reported as inverted by construction; spin: 4/18 outside their date-permutation band (the two dormant are exactly the class III/IV worlds) and independent of hue (rho −0.45) — `channels.json` ships exemplar-backed moons so the build can draw them as thumbnails |
| 34 | [individual-lens](assets/34-individual-lens/README.md) | can a single real note carry a finding the record has only stated statistically? (three remixes in the Welch Labs grammar, after studying "The Dark Matter of AI") | yes, with a disclosed readout: seriated by corpus \|mean\|, one note's row profile exits the random-order null band (rows 0-2 mean 0.037 vs ±0.02) and centering flattens it to 0.0015 — but in native order the cone is invisible, the checkpoint that shaped the section; the video's own note traced end-to-end is a typical citizen (L0 5370 vs median 5282) whose loudest SAE feature is "CNN capabilities" and whose neighbors are its own reference list; the ai-agents→machine-learning road drawn as deltas-from-start shows top-1 changing hands 4x with no bridge spike — a handover, not a fade; figure 04 stands the same field up as terrain (height instead of brightness): the mean is a ramp, the note is weather on the ramp, and centering removes the ramp but not the weather |
| 35 | [the-knob](assets/35-the-knob/README.md) | do section 24's exemplar-named latents actually steer retrieval when clamped — the video's intervention loop run on the production space? | asymmetrically: clamping latent 977 "EpicMap" into an unrelated philosophy query takes over the top-10 (0% → 30% at 0.5x its corpus max, 90% at 1x, saturated at 2x onto a single attractor note — the babble analog); but on a genuine EpicMap query where 977 is the loudest latent, killing it — or its whole family, or all eight loudest — leaves retrieval EpicMap (1.0/1.0/0.6): the knob adds the concept but the concept is not the knob; and 21's cos −0.99 antipodal decoder pairs, invisible in native order, become mirrored gradients + an anti-diagonal scatter once seriated |
| 36 | [six-rulers](assets/36-six-rulers/README.md) | what do 19's six metrics do to one concrete note — the corpus's biggest hub? | the hub ("Turn Claude Into A Design GENIUS...", in 63 of 568 top-10 lists) keeps its own neighbours under every ruler (L1/Spearman 10/10, centred 9/10, CSLS 7/10) while its ubiquity collapses under any cone-removing transform — centring alone halves it (63 → 27), CSLS cuts it to a third (21): hubness rides on the cone, not just on CSLS's fix; the six full 568×568 matrices under one shared seriation show the same blocks in every panel — the rulers disagree about the background light, not the map |
| 37 | [two-families](assets/37-two-families/README.md) | 22 said the two lenses file notes differently — what does that look like for one note you can read? | "A New Era of Python GUIs", picked by rule (zero neighbourhood overlap, strongest own-family cohesion): its Qwen family is marimo posts and agentic-coding notes (topic — two share its exact theme), its SAE family is LangGraph/p5js/Electron/TouchDesigner tutorials (register — each annotated with its shared named feature); zero notes in both lists, and the corpus median overlap is 3/10, so the drift is the ordinary condition, not a stunt |
| 38 | [warmstart-identity](assets/38-warmstart-identity/README.md) | #83's threshold sweep ended on a ceiling — 5-7 lifecycle events on quiet days come from the KMeans refit itself; does warm-starting the daily refit from yesterday's centroids remove them, and at what cost? | 12x: 8.0 → 0.67 events/transition and 49% → 2.6% daily note-lineage churn (20 paired seeds, 9 real transitions through the production `identity.reconcile`), with warm's only surviving events being births at k-growth days — the honest signal; the price is inertia +1.4% creeping to +1.9% over ten days, silhouette −0.002 on 0.039, and max cluster share 10.6% → 15.5% (the 07-17 collapse direction at mild scale); ten days bounds nothing long-run, lock-in is the mirror risk, and adoption reshapes the geometry grove/map/portrait share — the section sizes the trade, it does not take it |
| 39 | [trace-inventory](assets/39-trace-inventory/README.md) | #96 rung 1: before designing telemetry, what do the traces the brain already leaves actually hold? | a census of seven traces and the first acceptance report: the 60k-row retrieval log is 98.6% the system examining itself (1904 eval replays, 152 pipeline bursts, 137 smoke probes, 76 fixtures) and the residue is 33 genuine searches in 15 days — 21 agent-confirmed, 0 from the hub (2 hub searches ever typed, both predating the log); capture outruns genuine search 18:1 (554 hub captures, one 344-event bulk-drain day disclosed), 55 of 671 notes were ever served to real demand while 153 were read inside Claude sessions via unlogged vault_read; the vocabulary corrections found, not guessed: actor needs user/agent/system, zero-result searches are never written, the agent's dominant access path is invisible to ytk, and instrument traffic must self-identify at write time |
| 40 | [reuse-ladder](assets/40-reuse-ladder/README.md) | #96 rung 2: was anything captured ever reused — and through which channel? | yes, and through the channel nobody instrumented: 45 elective source-note-reading sessions since May (57 distinct source notes), 26 of which modified work outside the vault, with the mass in the last five weeks — while the "strongest" channel the issue named, brief citations, holds 1 source-note reference across 56 briefs (briefs describe work produced, not knowledge consumed); two corrections drive every number — session-level joins (observation level shows 49/55 vault-housekeeping) and ritual-vs-elective reads (pooling inflates reuse 3x, 125 vs 45 sessions); the fix that turns the emptiest rung into the strongest is free: the brief template asks for sources consulted; outcome model v0 written from these baselines at docs/telemetry-outcome-model.md |
| 41 | [vector-search](assets/41-vector-search/README.md) | the index we depend on is a black box we never built once — brute-force 10M real-geometry vectors on a 16GB MacBook, then earn the speed back stepwise, recall priced at every step | the cliff is the disk (98s a query, 20 batched cost one sweep); int8 keeps 98% of the truth for 3x; and the weekend-2 scoreboard is two hits, three misses, one split — centering and random rotation are provable no-ops on PQ (the cone is a direction, not a coordinate), PQ128 doubles recall to 0.337 but codes stay candidate generators, IVF's curve never reaches 0.90-inside-5% while the cone taxes its lists at 10x isotropic skew (Gini 0.091 vs 0.009), hnswlib at 1M is fast and *wrong* (0.602 at ef 200 — the graph index is not solved on this geometry either), and the Rust kernel passes both bars: 5.8s int8 sweep (5.5x numpy), 0.32s ADC gather (7.5x) |
| 42 | [atlas-inventory](assets/42-atlas-inventory/README.md) | #183 rung 0: before the activation atlas builds anything, do its inputs exist, how far do they reach over today's corpus, and which latent is the protagonist? | every input exists: 12.1% of the 18,755 live vectors postdate the Aug-8 SAE checkpoint (kept for rungs 0-5, per the epic's lean — every cell will disclose its OOD fraction), segments cover 99.5% of video notes, thumbnails 11.7% of map points so the wall will be mostly `[T]` tiles; the native dictionary has no cone — zero dead latents, zero always-on, the widest latent reaches 15.8% of the corpus and the median serves 218 documents, so section 18's 31-latent subtraction list dissolves into the excess-over-base-rate null; the protagonist, announced by measurement: the AlexNet note's loudest latent is #1597 "educational breakdown of language model mechanics" (activation 0.219, 1.9% breadth, named through the head's own Haiku pipeline), runners-up #1211 sparse-autoencoders-and-interpretability and #1310 transformer-architecture-and-tokenization |
| 43 | [feature-wall](assets/43-feature-wall/README.md) | #183 rung 2: are the top-100 latents coherent objects that survive retraining — and how much of their evidence can be pictures? | the head is the stable part of the dictionary: 59/100 survive retraining at decoder cosine 0.8 and 89/100 at 0.5, against 7% and 20% over the full 2048 — frequency buys stability, and every tile wears its own badge; the wall's evidence is 55.9% real thumbnails (rung 0's map-coverage number predicted mostly-`[T]`, but head exemplars skew to YouTube segments); the coherence null makes the names' grounding visible — each latent's own exemplars read as one topic while shuffled assignment reads as the corpus, with the protagonist's tile (badge 0.57, stated like everyone else's) outlined in its CYAN thread |
| 44 | [atlas-binning](assets/44-atlas-binning/README.md) | #183 rung 3: bin the frozen map into cells with latent identities — and how much of each identity survives retraining, is head-explained, or was never seen? | 62 cells carry 52 distinct identities (the map has local vocabulary; #977 EpicMap labels a five-cell continent while the content side fragments); the gate passes 36/62 at decoder cosine 0.5 (20 at 0.8) and the instability is geography, not noise — stable cells sit where head-explained mass is high (up to 50% work-side vs ~10% content-side), rung 2's frequency-buys-stability one level up; median head mass 25% makes the dark-matter caveat a per-cell number; the protagonist postdates the frozen layout so its cell is a disclosed 10-NN estimate — and #1597's excess terrain has exactly one ridge (1/62 cells outside null) with that estimated home sitting on it, two independent instruments agreeing unasked |
| 45 | [segment-strips](assets/45-segment-strips/README.md) | #183 rung 4: the flagged wall — do segment codes aggregate back to their document, and does timeline order carry signal? | no wall, and the premise was off: the SAE trained mostly on segments (11,412 of 16,483 vectors), so the feared distribution shift was unlikely by construction — but the gates ran anyway and both pass: segment-mean codes point at their own document (median cosine 0.67 vs 0.02 mismatched, 18/314 inside null reach) and order is signal (lag-1 autocorr 0.28 real vs -0.04 shuffled, 307/314 videos above their own null); the protagonist's strip splits register from material — its document code led with #1597's educational-breakdown while its segments speak #1206 neural-network-mechanics, #114 neuron-activation-interpretability, #729 residual-connections: the document sees the lecture, the segments see the material |
| 46 | [protagonist-trace](assets/46-protagonist-trace/README.md) | #183 rung 5: the missing genre — one real note traced through every representation the system holds | the AlexNet note end to end: 1024 numbers drawn 32x32, 32 lit pixels of 2,048 (60% of code mass named, 32% head — dark matter stated, not footnoted), an atlas cell independently labeled mechanistic-interpretability, top-5 neighbors that the topic lens and register lens share 3/5 (corpus median 3/10) — Blum's mini-ChatGPT livecode, "Let's build GPT", "The Scaling Hypothesis" — and a great-circle journey into an EpicMap note where #977 rises from exact zero at t=0.33 and overtakes #1597 near the midpoint: interpolation is a feature handover, not a fade, watchable on one pair of real notes |
| 47 | [gen-gate](assets/47-gen-gate/README.md) | #183 rung 7: can a linear Qwen-to-CLIP translator earn the right to render latents as images? | no — the fourth registered loss: mean top-10 neighbor agreement 0.22 on 1,015 held-out notes against the bar of 0.40 that was committed before the translator existed; the signal is real (23x the shuffled-pairs control, with a tail of notes above 0.7) but a renderer right about a minority cannot stamp its images trustworthy, so GEN mode stays closed, no unCLIP weights were ever downloaded, and the atlas keeps its two honest modes — TEXT is measurement, IMG is evidence, and there is no paraphrase |
| 48 | [semantic-compass](assets/48-semantic-compass/README.md) | rung 7 replacement, part 1: can zero-parameter contrast axes give every object — note, latent, cell, corpus — one signature glyph? | a registered loss with a surviving instrument: 3 of 5 axes pass their held-out gates (scroll-sit 0.90, mine-world 0.97, fresh-settled 0.92, shuffle nulls ~0.50) against a bar of 4 — spoken-written scored 0.95 but died of a 21-note pole, code-prose was degenerate at 10 positives; signature stability passed (0.92 across disjoint defining halves) and the surviving near-orthogonal compass reads true on real objects (the AlexNet note reads SIT+WORLD, EpicMap's direction reads MINE, the corpus mean collapses to a dot); adoption and re-registration are owner calls, and no bar moved after the data |
| 49 | [latent-portraits](assets/49-latent-portraits/README.md) | rung 7 replacement, part 2: if a latent's portrait is composited purely from its exemplars' real thumbnails, is it an identity or mush? | the fifth registered loss, and the first caught by eye: the gate scored 0.97 and the owner asked why the same image kept appearing in the hub — segments inherit their parent video's thumbnail, 40% of a typical latent's top-24 exemplars were one image repeated, and "disjoint halves" were scoring a thumbnail's agreement with itself; deduplicated to one exemplar per note the AUC collapses 0.97 -> 0.43 and same-latent halves (r 0.16) are no more alike than strangers (0.20), so composited portraits are dead as an instrument; the same one-per-note rule now governs section 43's mosaics (45.9% distinct-image coverage, not the inflated 55.9%) and the hub's feature cards, and the passport keeps only an honest face — the most central real exemplar, evidence displayed, nothing derived |
| 50 | [constellations](assets/50-constellations/README.md) | owner's conjecture: canonicalize the code image's dimension and the 32 lit latents become a shape — is the shape real? | yes, at 89% against a 60% bar: with every latent frozen at its PCA-of-decoder position, a note's active latents huddle (activation-weighted decoder coherence, median 0.029) far beyond 100 frequency-matched null draws per note (median p95 0.014); drawn as edges past decoder cosine 0.15 the property becomes connectivity — a work note webs at 45 edges, the protagonist holds 25, a listicle frays to 12, chance is dust at 4; the section also ships the owner's share transform — softmax over ranked winners at T = the measured background-pair std (0.106), raw cosine always printed beside it, the temperature carried as data so it is never re-typed |
| 51 | [clip-identity](assets/51-clip-identity/README.md) | 49R (#192): was section 49's portrait claim wrong, or just its pixel judge? re-run the identical gate with the perceptually aligned judge | both — FAIL at AUC 0.60 vs the fresh 0.80 bar (pixel judge scored 0.43): same-latent halves cosine 0.894, cross pairs 0.887, because in CLIP space every YouTube thumbnail resembles every other — the genre is its own cone; disclosed post-hoc diagnostics show centering lifts only to 0.64 and the rest is structural, 505 unique images serving 2,045 latents with 11% image overlap between random pairs — a ~500-item visual vocabulary cannot individuate a 2,048-concept dictionary under any judge, so the portrait metaphor closes for good and the passport's face stays a real exemplar |
| 52 | [compass-regrow](assets/52-compass-regrow/README.md) | 48R (#193): section 48 lost the compass 3-2 on two thin poles — did those axes die of the corpus, or of their recipes? | of their recipes, and one of them died of its name: re-pulled from the live store the old loss replicates exactly (growth moved the written pole 21 -> 28 and the code pole 10 -> 10), and Chroma turns out to embed a YouTube note's enrichment rather than its transcript, so every doc vector is composed prose and section 48's spoken-written contrast — 39 written to 3 spoken in a blind pilot — could not have been measuring register at all, only provenance; rebuilt as a within-video contrast (a video's transcript segments against that same video's note, split by video) and with code-bearing asked of Haiku over full text instead of grepped from a 900-character head, all five axes pass at 0.91-0.995 against 200-shuffle nulls on 0.50, and signature stability rises to 0.9565; the register axis then had to survive the confound the gate could not see — its poles are nearly disjoint in length and length alone scores 0.977 — which caliper matching kills, dropping length to 0.678 while the probe holds 0.961, with a blind judge reading segments spoken 191 to 9; disclosed against the win: the five spokes are not five directions (mine-world/code-prose abs cosine 0.544) and the code pole is sample-derived |
| 53 | [jev-second-look](assets/53-jev-second-look/README.md) | rung 0 of the Jev program: when TypeSafe's decision model scores today's top-20 for 28 real agent searches, does it put the right note first more often than served rank does? | against the agent's own clicks, no: brightest cell on the clicked note 9/22 and 8/22 vs rank-1's 6/22 — but blind full-text grading of all 440 served candidates showed the click was the worst ranker in the room (grade-3 note 7/22); against those grades Jev's Noul on the stored text lifts mean nDCG@20 from 0.816 to 0.958 (null 0.604), wins 19/22 searches, bootstrap gain [+0.07, +0.22], while on the 200-char snippet the agent sees it adds nothing the interval can detect; two identical runs agree to |ΔP| 0.000 median; abstention is clean (none on 5/5 absent ids); every call under 400 ms against a 1 s budget |
| 54 | [jev-gate-replay](assets/54-jev-gate-replay/README.md) | rung 1, registered before the first request: does Jev's Noul over the stored text earn the reranker slot #86 measured and could not fill — the local model's gain (hit@1 0.79, hit@5 0.93) inside the +1 s budget, with at most 3 golds demoted? | a registered loss: hit@1 0.776 and hit@5 0.917 against bars of 0.79 and 0.93 (three quarters of the local model's hit@1 gain, half its hit@5 gain), while speed passed (median 261 ms, slowest 939 ms) and damage passed (3 demoted, 6 promoted, nDCG@10 0.658 -> 0.757 against a null of 0.369, wins 117/156, paired gain [+0.078, +0.123]); the stability bar also failed as written (median |ΔP| 0.010 vs 0.005) though post hoc the jitter moved the top-1 in 2 of 20 queries; the slot stays empty: on the gate's own gated metrics the gain (hit@5 +0.019, hit@10 +0.006) is inside its 0.02 tolerance, so no honest re-registration on these queries passes; bars stand, decision recorded, follow-ups in #219 |
| 55 | [jev-second-arm](assets/55-jev-second-arm/README.md) | rung 1, second registered arm against section 54's standing bars: titles beside the stored text, MemSearch's stricter wording, and reciprocal rank fusion of served rank with the Noul (k = 60, no tuning) — does a Jev second stage that keeps the retriever's vote clear the local model's gain inside the budget? | a second registered loss, on hit@1 alone: the fused arm reaches hit@5 0.936 (the bar's 0.93, the local model's own number), passes speed (median 318 ms), passes damage with zero golds demoted (nDCG@10 +0.072 [+0.059, +0.086]), and passes the rank-space stability bar (top-1 unchanged 20/20) but scores hit@1 0.750 against 0.79; the Noul alone with titles reaches 0.769 / 0.936 / 0.955 and carries no verdict; no third arm is registered, and whether the slot should be judged on hit@1 when the gate gates on hit@5 and hit@10 is left to the owner in #219 |
| 56 | [jev-connect-slot](assets/56-jev-connect-slot/README.md) | rung 4 of the Jev program, registered before any call: when a note lands and the linker proposes up to five neighbours, can one Noul per pair replace Sonnet's generated decision about which candidates deserve a link, judged against three blind full-text readers and the owner's own approvals, and does letting Sonnet think change its decisions? | a registered loss on B1, B2 and B3: at the registered 0.5 threshold Jev says yes to 25 of 81 pairs where the shipped model argued 66, keeps 17 of the owner's 39 approved links against a bar of 37, and scores 0.605 against the readers where the shipped replay scores 0.753; speed (0.18 s per landed note, sixty times the incumbent's) and stability (20/20) passed, and the probability ordering is the best instrument in the room (AUC 0.92 vs the cosine's 0.82, the interval touching zero); post hoc a 0.14 threshold would keep 37/39 and score 0.815, above every Sonnet arm, and is left for a held-out registration; the thinking question answered itself: thinking off links 35 and scores 0.63, adaptive 0.75, forced 0.79 with intervals clear of zero, at twice the latency |
| 57 | [jev-grader-bouncer](assets/57-jev-grader-bouncer/README.md) | the grader slot, after an inventory of every decision ytk makes through a model or a threshold pointed at it: the curator's free layer before the Opus grade was meant to hold the owner's thirteen house rules and regex could express two, so can Jev stand at that door as a bouncer, one yes-or-no per rubric section and per house rule at P >= 0.8, blocking drafts before the 58 s Opus call without sending good drafts back, and does it side with the owner where the owner overruled Opus? | a registered loss on both verdicts: at the registered threshold the bouncer blocks 78 of 98 drafts, catching 72 of the 85 Opus bounces (72 of the record's 187 minutes, the named section agreeing with Opus 49 of 72 times) but also 6 of the 13 Opus passes against a bar of 1, and scores 0.604 [0.458, 0.750] on the owner's 48 rulings where Opus scores 0.667 and the rate null spans 0.50 to 0.69; speed (0.26 s for 24 questions) and stability (20/20) pass; Jev's section probabilities run high on nearly every draft, and as a ranker it is fair (per-section AUC 0.70 to 0.84, Tags 0.95), so no threshold clears safety and worth together; the grader door stays lint, deterministic checks, then Opus, and across sections 53 to 57 the pattern is that Jev orders well and decides poorly at any fixed threshold against a ruler written in the owner's words |
| 58 | [encoder-anatomy-d1](assets/58-encoder-anatomy-d1/README.md) | the first dissection of the production encoder, registered before any call: is the cone (section 12's shared direction) carried by a few loud coordinates of the shipped 1024-float vector or spread across many, and does subtracting it move the retrieval gate, the question section 19 handed to the gate? | spread, and nearly as flat as noise: over all 20,676 stored vectors the mean's top 3 coordinates carry 4.3% of its squared length and the top 100 carry 49.9%, against 3.1% and 43.3% for an isotropic mean of the same n and d (rogue bar 50% in 3, spread bar 60% in 100), with the lean unanimous (91-98% sign agreement on the ten loudest) rather than loud; centring the vectors and sitting the gate's 156 frozen queries reproduces the stamp exactly for raw cosine (0.712 / 0.904 / 0.942) and scores 0.686 / 0.904 / 0.929 centred, paired bootstrap hit@1 -0.025 [-0.064, +0.006], hit@10 -0.013, so the slot is not earned and production stays raw cosine; the centring thread open since section 12 closes |
| 59 | [encoder-anatomy-d3](assets/59-encoder-anatomy-d3/README.md) | the third dissection, on the specimen alone: with last-token pooling one position carries the note, so which of the encoder's 448 heads fill it, how much of each head's attention goes to the sink at token 0, and how far does the note move when one head is zeroed? | the summary is not written by the top: from block 4 on most heads park over half their mass on token 0 (8 of 9 late blocks' median above 0.5, block 27 at 0.36), late heads individually move the note by under 0.022, and the four heads that pass the bar (3 of 10 neighbours changed and above the block's matched null) sit in blocks 3, 1, 18 and 1; sink share and displacement are rank-correlated at -0.67 (bar -0.3): the heads that read the words are the ones that move the note; block 3 head 6 alone drops the shipped vector to cosine 0.22 and throws it out of the cone (cosine 0.15 to the shared direction, where no vector lives), so one early head carries the cone; one of three predictions held as written; the run cost 51 minutes against a registered 5 because batched ablation scales linearly on Metal. The population run (59.3, 20 notes one per tag, 885 minutes) made it true: block 3 head 6 is the top head on 17 of 20 notes, the only head to pass the registered bar (3 of 10 neighbours moved on 16 of 20, runner-up block 1 head 3 on 14), moves a note by a median cosine of 0.345 to itself, pushes the median cosine to the cone from 0.50 to 0.34, and with it zeroed the sink is gone, the median head's share on token 0 over blocks 4 to 28 falling from 0.64 to 0.007; the cone and the sink are one mechanism written in block 3. The trace (59.4, 23 s) says how: at position 0 the head writes one fixed vector (norm 24 against 0.65 elsewhere, cosine 0.997 across 21 notes with different first tokens), block 3's feed-forward turns it into a massive activation (position 0's residual norm 17 to 6,146; 26 without the head), every later head parks on it, and the cone's direction enters the last position only at depths 22 to 28 through those heads (cosine to the shared direction under 0.06 through depth 21, 0.56 at 28; 0.15 without the head); the head's direct share of the shipped vector is nil, so it is the keystone, not the writer |
| 60 | [encoder-anatomy-d2](assets/60-encoder-anatomy-d2/README.md) | the second dissection, the residual stream across depth: for every tagged note, where would it land if the encoder stopped after each of its 28 blocks, where is the cone born, where do topics separate, and would the retrieval gate prefer an earlier stop? | the cone is not born, it is eroded: at the token table every note's last position is the same end-of-text token (mean length 1.00), content flows into it slowly (0.94 after block 16, 0.91 after 21, 0.74 after 27) and block 28 alone takes it to 0.51; tag accuracy over 84 tags is 16% after block 1, 38% at 18, 53% at 21, 71% at the top, reaching 90% of final only at depth 26 against a registered bar of 20, with every depth separating topics beyond z = 24; mean pooling leads until block 20 then loses (65% vs 71%); both rung A predictions failed in the same direction, the note is written in the last third of the network; rung B sat the gate at every depth on the frozen corpus (11,029 documents, 156 queries, 119 min): every hit rate is zero through depth 9, hit@1 is 10% at depth 18, 25% at 21, 56% at 25, 71% at the top, memory notes trail the other buckets by two blocks; no earlier depth ships (best hit@1 before the top 0.635 at depth 26) and the last-four mean is inside tolerance (0.699 / 0.917 / 0.949), so prediction 3 holds: block 28 is load-bearing for hit@1 and dispensable for hit@5 and hit@10; one of three held |
| 61 | [encoder-anatomy-d4](assets/61-encoder-anatomy-d4/README.md) | the fourth dissection, registered after the literature pass that followed 59.4: one head writes a fixed vector at position 0 of every note that becomes the sink every later head parks on and the route by which the cone enters the note, so is that register a label the late heads retrieve, which would make the cone carry meaning, or a bias the model needs only for the sink? | a bias: the cone's weight is the same for videos, memories and segments after length matching (pairwise differences 0.000 to 0.035 over 11,029 frozen documents) and the buckets differ from each other entirely across the cone (0.21 to 0.38) and not along it (under 0.03); tags differ along it at the strength of an ordinary content direction (0.66 against 0.44 for a random direction and 0.82 for the first principal direction); the compression valley the literature predicts is there (the token matrix's effective rank falls from 246 to 12 at block 3 and recovers to 238 at the top, no valley with the head zeroed, 17 of 17 depths) and it is position 0's norm alone, since dropping that token or normalising every token leaves the rank flat at 240 to 260; the position split on 21 notes shows the head's whole effect passes through position 0 (the position-0 cut equals the whole-head cut on sink 0.001, activation 35, cone 0.34, displacement 0.63 against 0.66), the content writes sit inside their null (displacement 0.0010 against 0.0015), and the mean register swapped in reproduces the shipped vector to 0.000006; of the registered predictions 1 holds by the letter and fails in substance, 2 holds, 3c holds, 3a and 3b fail by the letter on clauses the registration wrote against the wrong reference and hold against the right one |
| 62 | [subject-vs-cover](assets/62-subject-vs-cover/README.md) | the first picture of the taste-library rework: do saves that sit together by subject also sit together by look, with the look taken from the one cover image each save has? | they share 14.3% of 15 nearest neighbors against 2.6% with covers re-dealt inside each source (713 saves), 17.8% share none, and on YouTube the agreement survives dropping same-creator neighbors (0.180 to 0.163, chance 0.035); the owner's reading the same day is that this does not measure look: a cover is an advertisement for the video, and the image model reads what is depicted, so the one tight island (fight study) may be subject read from pixels; the comparison's shape stands, the look half is to be rebuilt from frames |
| 63 | [subject-vs-footage](assets/63-subject-vs-footage/README.md) | with the look taken from the footage itself, 95,852 sprite tiles across 426 saved videos, does how a video looks follow what it is about? | the thumbnail and the footage agree on only 19.8% of 15 nearest neighbors (3.6% shuffled), so a cover is a different object from its video; what an image model sees in the footage follows the subject as much as the cover did (19.5% against 18.1%), because it reads what is depicted; pixel statistics of the same tiles (light, color, texture, change) are close to independent of subject (8.5% against 3.5% by chance, 7.0% with same-creator neighbors dropped); by eye that measured space sorts by the kind of screen (dark interface, white on black, bright live footage) and nothing finer has been shown |
| 64 | [moments-and-describer](assets/64-moments-and-describer/README.md) | a saved video is not one look: cut into its distinct looks, and with a model describing real frames of them, does a describer that can see what was already described reuse its words? | 426 videos hold 8,585 looks and 19,968 moments (median 13 looks, 30 videos a single one, 495 black tiles dropped by rule); in a 20-video pilot on full-resolution frames the blind describer used 239 distinct terms for 59 frames and gave the most alike frame pairs 2% of their terms in common, inside chance, while the describer shown the growing vocabulary and its nearest described frames used 106 and gave them 36%; the look text still follows what is depicted (0.408 of 10 nearest neighbors shared with the shown text, 0.097 shuffled), agreement is not correctness, and reuse cut style terms from 36 to 4; against the owner's first 32 term marks an image-text check ranks true terms above wrong ones in 90% of pairs, and the one false description opened and verified had been copied from neighbors that share a subject, not a look |
| 65 | [describer-prompts](assets/65-describer-prompts/README.md) | the describer wrote about venue lighting on every fight frame: given the transcript, the title and permission to leave the look empty, which of three differently built prompts stops that, and what does it cost? | all three do: on 54 frames, one per call, look text on the frames the owner wants for the info falls from 62 words to none and light-or-palette terms from 42% to 2-4%, while the two frames whose look he marked right keep theirs; names now come off the scorebug with a source (19 of 20 text-sourced names found in the text for the kind-first prompt); on the one frame where his own note says which fighter stands where, the kind-first prompt declined to assign names to sides and the other two assigned them the wrong way round; a video he saved for its looks is mostly one person talking, so what he called execution cannot live in a note about one frame |
| 66 | [video-note](assets/66-video-note/README.md) | a video saved for content, execution and looks at once is mostly one person talking: can a note composed from the notes on its moments see why it was kept? | it sees how the video is made and not that the making is good: the film essay's note names the host on camera for half the running time, the film clips, a split-screen comparison and a staged web-page graphic, and still scores execution 1 and look 1 of 3, the same as a math animation and a software tutorial, at all three levels of evidence (moment notes, plus how it is cut, plus the frames); the single-look videos score 0 and 0; shown the frames the composer lowered a video synth tutorial's look from 1 to 0; whether a video is well made is the owner's call, and the note's description of how it is made is what that call can be compared across |
| 67 | [edit-rhythm](assets/67-edit-rhythm/README.md) | the owner rates one film essay for its editing rhythm and its writing, and neither is in a still: with cuts taken from the picture and a time for every spoken word, does the video cut on the sentence? | more than chance: 35% of its 166 cuts fall within half a second of a sentence end against 20% when the same cuts are slid anywhere along the video (above all 500 slides); the picture cuts 9.7 times a minute with a median shot of 1.8 s, where a frame every ten seconds had counted 3.6 changes of look; the two explainers set beside it have 0 and 5 cuts, so there is no rated-against-unrated comparison yet, and the film clips' own cuts are counted with the essayist's |
| 68 | [colors-over-black](assets/68-colors-over-black/README.md) | the owner names a look he loves as "colors over black": written as a measurement, share of near-black pixels times how saturated and bright the rest is, what does it pick out of 8,428 looks? | mostly the wrong thing: a high score is rare (median 0.004, 1 in 100 above 0.31) and most of the 18 highest-scoring looks are a logo, a title or colored text on a black card, with a few of what he means (a torus, a glowing brain render, a curve on black); of the two looks he had marked right one fills the frame with color and is not over black at all (79th percentile), the other sits at the 97th; the sentence leaves out how much of the frame the colored thing fills and whether it is a shape or type, which is composition |
| 69 | [taste-test-set](assets/69-taste-test-set/README.md) | a fresh sample of the owner's saves on disk at native resolution, 10 YouTube videos, 20 reels, 10 carousels and 10 TikToks: what is in it and how is each item cut? | all 50 downloaded with none missed; 417 frames kept, one from the middle of each video's twelve longest shots and every carousel slide; 10 of the 40 videos never cut and the most-cut has 460 cuts, with median shots of 3.0 s on YouTube, 2.4 s in reels and 7.9 s on TikTok; each frame carries pixel statistics, the same per cell of a 4 x 4 grid, measures of its colored region, and SigLIP-2 pooled and patch-level features at three depths |
| 70 | [measurement-families](assets/70-measurement-families/README.md) | reading every test frame whole at its own size with a wide bank of measurements, 19 families of light, color, texture and layout beside 7 from the image model: which say something about a frame, and which say something the image model does not? | all of them say something: every family keeps a frame's nearest frames inside its own item far above the 2% of random numbers, from 15% for stroke width to 83% for the pooled image model; the pixel families barely follow the image model's neighbors (4 to 9%, random 3%), and the image model's own patches summarized at depth 9 hold together at 72% while sharing only a fifth of the pooled vector's neighbors, rising to 45% at depth 27; holding together is not style, since frames of one item share a camera, an encoder and a format, and frame size alone lifted one family from 32% to 49% |
| 71 | [maps-moving-together](assets/71-maps-moving-together/README.md) | with every measurement kept as a map over the whole frame and nothing averaged to one number, does how the maps vary together across the frame say more than the averages did? | yes: 22 maps per frame and the correlation of every pair across all pixels hold a frame with its own item 63% of the time against 51% for the best averaged family, while following the image model's neighbors as little as the averaged families do (10%, against 19% for the image model's early layers); it forms its own block, agreeing little with either; colored type on black shows nearly every map moving with every other where live footage shows separate blocks for color and for detail; not yet compared with the owner's judgment of what looks alike |
| 72 | [look-or-file](assets/72-look-or-file/README.md) | frames of one item share a file, so do the readings that hold an item together follow the look or the file, and what does a direction in the co-movement space look like? | the look, with one defect: saved again at JPEG quality 40 the strong families keep 83 to 92% of their neighbors across items, so none is an encoder fingerprint, but at half size the pixel-anchored ones fall (maps together 63%, edges 44%, detail by scale 20%), which corrects section 70's claim that every measure was relative to the frame; about half of a type card's dense correlation matrix was the black around it; and one direction can be read off real frames and said plainly, whether detail is carried by light or by darkness (light with fine detail averages -0.60 at one end and +0.71 at the other), though it does not tell letters from geometry |
| 73 | [content-themes](assets/73-content-themes/README.md) | sorting 3,545 saved short videos and photo posts by what they show and say, never by caption: what themes fall out? | 24 groups, every one far tighter than chance: 3D and visual tools (587), AI and code (474), relationship skits (338), boxing (277), cooking (265), then books and film, self-help, hardware builds, math explainers, New York, shopping, music, interiors, science, games, trading, maps and smaller ones; cooking, boxing and trading stand apart while the rest share borders; the frames nearest each center agree with the names; one group of 75 is a hole, posts the vision pass never saw |
| 74 | [save-timeline](assets/74-save-timeline/README.md) | the same 24 content themes laid along the dates the saves carry: what changed over time? | Instagram saves rose to 100-200 a week from July; within Instagram, 3D and visual tools climbed from under 10% to about 40% of weekly saves in November while AI and code fell from about 25% to 10%; on TikTok, skits fell from 14% to 5% after July and trading rose from 1% to 8%; over the same months Instagram is 3D, code and math, TikTok cooking, trading and self-help, with skits even on both |
| 76 | [word-eyes](assets/76-word-eyes/README.md) | the owner's ten taught words against five ways of seeing the same posts (text and four image encoders, equal capacity, held out by creator): is each word a look or a subject? | text is never the best eye; the averaged picture eyes beat text clearly on four words (point clouds +0.18 AUC, low-poly fantasy +0.13, node graphs +0.10, hub look +0.02) and text beats them on none; the lead is what the pictures show, not style: CSD loses to SigLIP 2 on blender, hand tracking and artsy and wins only on tutorial (+0.065), the one word about format; the order holds on posts the page drew at random |
| — | [memory-field](assets/memory-field/README.md) | what is the free baseline on memory-capture data quality? | rung 0 of #150: duplicate density, timestamp integrity, memo bursts with launch-day test traffic named in the caption, plus the E- and R-series follow-ups |

## Reading paths

**How the map is rendered** — 01, 02, 03, 04, 05, 07, then 14 for the garden.
Start with the fog and its filament tracing, then each shader feature and its
independent witness. The recurring lesson is the method, not the effect: never
trust only the renderer you also wrote, and verify motion by pixel-diff.

**Does the embedding space have structure** — 10, 12, 16, 15, 17, then 21.
Tags first, because they are the ground truth everything else is scored
against; then the cone that was distorting the tag numbers; the primer if the
statistics need unpacking; the plane as the consequence for drawing; growth as
the out-of-sample test; and 21 for the geometry at the far end.

**The two-lenses program** — read
[the ledger](assets/README-two-lenses-program.md) first, then 22, 23, 24, 25,
26 in order. The ledger carries the reconciled numbers and the two corrections
the sections themselves could not make; the sections carry the method and the
caveats; 26 is the close-out that turned the program's confound into a
production fix, and 27-28 are the aftermath: 27 measured the one thread 26
left open and recorded it blocked; 28 dissolved it by recording the intent
the pipeline had never written down, and retired 26's correction with its
job done.

**The activation atlas** — 42, 43, 44, 45, 46 in order, then 47, 48, 49, 50,
51. The first five are the ladder (inventory, feature wall, cell binning,
segment strips, the protagonist trace), each rung gated before the next built
on it; the last five are the paraphrase hunt — four registered losses and one
pass (50, constellations), with 49 the rare case of a passing gate that was
itself the bug, caught by eye in the hub rather than by any null.

**How this project decides things** — 08, 09, 18's pre-registration section, 19,
20, 21. The gate that stops growth being mistaken for quality, the null model
that turns a number into a finding, the registered predictions, and three
sections where the registered prediction lost and the loss was published with
the same prominence as a confirmation.

## Corrections and supersessions

Every retroactive annotation inserted into the record, newest evidence last.
Each is a blockquote in the affected section, marked **Later:**, sitting
alongside the original claim — which was never edited.

- **08** ← 24. An independent numpy mirror of the ranking reproduced the frozen
  baseline exactly, then rejected an SAE-reconstructed index at every config.
- **10** (`reference` z = −3.4) ← 12. Centred, `reference` scores positive; the
  stable reading is the observed +0.003, orthogonality rather than
  anti-correlation. Both geometries agree on the substance.
- **10** (the merge list) ← 12. Recomputed on centred vectors the merge
  conclusion holds but the numbers were inflated: ~0.93 not >0.97, the order
  shifts, and `education + learning` drops out.
- **10** (the z ranking) ← 17. Re-measured after 15% growth: r = 0.984, mean
  |dz| 0.56, only boundary crossers. The "one corpus" caveat is now tested.
- **12** (participation ratio 104) ← 17. Not an encoder ceiling but an n-limit;
  at matched n = 493 the grown corpus measures 103.6.
- **12** (centring as an actionable retrieval result) ← 19. Measured at +1.2 on
  tag-match@10 — the only gain anywhere — but it did not clear the registered
  bar, so production search stays cosine and the question stays open.
- **17** (hubness is mild) ← 21. On tag-centroid roads the regime inverts: 19
  notes answer all 1215 stop slots, the top one serving 37 of 45 roads.
- **17** (the E6 duplicate wrinkle) ← 19.3. Duplicates here are re-ingestions
  with different enrichment texts, so geometry cannot catch them; dedup must
  use content identity.
- **18** (the whole gemma instrument) ← 22, 24. The fingerprint space sorts by
  register and medium, not subject; "the corpus voice" is literal. A natively
  trained SAE reads subject matter instead.
- **18** (full-corpus coverage) ← 25. The corpus-wide rebatch failed twice, so
  22-25 all run on 532 of 604 themed notes; the instrument aged exactly as 18
  warned it would.
- **18.5** (monotone handover) ← 21.4. The single-crossing premise does not
  generalize — 31 of 45 roads — so handover is a per-road readout, not a law.
- **18** (the 31 always-on latents) ← 42. A different SAE over a different
  vector set: the natively trained TopK dictionary has no always-on latents —
  the shared cone direction lands in the decoder bias and pre-activation
  offsets — so the subtraction list dissolves into the excess-over-base-rate
  null.
- **18 pre-registration, 18.4b** ← 19. The bar was cleared at r = 0.832 and the
  control collapsed at 0.757; the interpretation was withdrawn.
- **18 pre-registration, 19.1** ← 19. Failed: rank metrics lose to cosine, no
  metric cleared 2 points, Phase B not earned.
- **18 pre-registration, section 20** ← 20. 20.1(c) failed (zero bridge stops),
  20.2 confirmed at exactly the bar, 20.3 failed with the leash measured at
  t ≤ 1.25, 20.4 failed and the empty acquisition list is the answer.
- **18 pre-registration, 21.2** ← 21. The skeptical registration lost: twelve
  features on the 1/2 plateau in six antipodal pairs, against a null of zero.
- **18 pre-registration, 21.4** ← 21. Killed by its own criterion, 31 of 45.
- **19.1** (the failure) ← 22. Given a mechanism: "a space organized by voice
  cannot find topical neighbors across media."
- **20.1** (the itinerary as artifact) ← 21. That itinerary's first stop is the
  note serving 37 of 45 roads; a tag-road overlay would funnel everything
  through the same interchanges.
- **22** (the 0.335 "measured ceiling") ← 25. One draw from a 0.31-0.48 band;
  "% of ceiling" readings retracted, the direction of the gap kept. *(This
  annotation predates the pass and was reformatted for consistency.)*
- **22** ("the SAE lens reads how it speaks") ← 23, 25. Most of that agreement
  was the medium; strip it and the two voice lenses disagree. The shared
  subspace is overwhelmingly topical.
- **23** (34% and 71% of ceiling) ← 25. Same retraction: the ordering stands,
  the ratios do not.
- **24** (the deliberate-save confound) ← 25. The prediction it generated — that
  shared structure would be medium — is refuted; medium is one dimension of 25,
  and it reads as document furniture.
- **ledger** (doors now open: the r-label confound, E4 redesign) ← 26. Both
  closed: the confound measurably owned the profile ranking, and the corrected
  signal shipped; what stays open is alpha's own fit target.
- **ledger** (still open: alpha's own fit target) ← 27. Measured rather than
  refit: the corrected ranking is still alpha-sensitive beyond its
  medium-preserving null, so the inherited slope does real unjustified work —
  and the refit itself is data-blocked until deliberate saves exist that are
  not collinear with source.
- **26** (alpha fitted against the confounded target) ← 27. The sweep answers
  it: sensitivity survives the correction; see section 27 for the verdict and
  the unblock conditions.
- **26** (`medium_controlled` as the production fix) ← 28. Retired, job done:
  with playlist intent recorded on the YouTube side, the subtraction would
  re-create the confound mirrored. The medium repair it bought is preserved
  by honest bookkeeping (YouTube pays 0.73 of the top-5 under both).
- **27** (the refit as a blocking prerequisite, "years, not weeks") ← 28.
  Dissolved rather than unblocked: the "passive" corpus was 322 curated
  playlist adds the ladder never recorded. With r near-uniform, alpha cancels
  out of the shares (tau(0,31) 0.882, inside its shuffle band) and there is
  no ranking-relevant slope left to fit.
- **30** (the coast is parameter-free) ← 30, figures 04-07. The deferred
  cosmetic option was exercised same-day on the owner's circle verdict: the
  default rule is now the organic composite (metaball softmin, warped
  domain, Perlin fBm), land area still pinned by the E29 calibration, the
  hard contour kept as `--coast hard`, and a `--shuffle-seed` that rerolls
  the shoreline without moving a tile. One instrument correction inside:
  box-counting fractal dimension is invalid on an archipelago (disconnected
  islands collapse to lone boxes; D came out below 1) — the committed
  numbers use the Richardson divider on the longest single coast.

- **33** (the registered ring share-gate) ← 33, same-day. The #178 gate
  compared each planet's cross-theme NN share against full label
  permutations — a null that destroys all coherence and therefore sits near
  1, so the observed share can only fall below it. Its 0/18 is a theme-
  coherence confirmation, structurally unable to detect a ring. Reported in
  the section, replaced by the per-planet max-z pair-excess gate; the
  registered result ships alongside the corrected one in `channels.json`.

- **32** (K\* 3.00°, rho 0.710) ← its notebook, 2026-12-09. The measured map
  was overwritten by an 08-12 rebuild; re-asked on that sibling, on December's
  data under August's and October's themes, and on eight UMAP seeds, the
  clause holds everywhere and both numbers sit inside seed-to-seed refit noise
  (K\* 3.25-3.75°, rho 0.698-0.750). Three planets drifted past that noise.
  First section with a then/now notebook (`32-galaxy/notebook.py`).

The 2026-12-09 notebook pass re-asked nine more sections on today's store,
each against its own null; every section's `notebook.py` and **Later:**
blockquote carry the numbers and the hashed inputs under
`~/.ytk/replications/`.

- **12** (the cone) ← its notebook. Holds to three decimals on 63% more
  notes (mean length 0.5104 to 0.5105). New: from 06-18 to 07-17 the
  participation ratio sat below its same-size band at 12 consecutive cuts, so
  the early cone's shape depended on what was ingested first, not only how much.
- **15** (the 8.4x pair) ← its notebook. Holds; the record's pair is a high
  draw (beats 91% of 400 random pairs), the vault-wide median is 7.5x, and k,
  never swept by the record, moves separation from 6.7 to 2.2.
- **17** (the geometry survives growth) ← its notebook. Weakened: the mean
  length holds to four decimals, but the cone's axis turned 4.6° against a
  chance 2.5° (3.2° with the source mix held), and the record's own 2.3° turn
  was already outside a null it never drew (1.8°). Roads pave where notes are
  already dense on short roads, and the opposite on long ones.
- **22** (two lenses) ← its notebook. Holds, and the record's 532-note input
  was recovered by replaying its own keying (0.949 / 0.718 / 0.605, ARI 0.239).
  Under October's themes the voice-lens gap is inside a null that re-cuts the
  topic partition.
- **25** (the residual stays source-neutral) ← its notebook. Weakened: three
  clauses hold, but the record's own sidecar contradicts its sentence — with
  25 shared directions removed the residual is more source-mixed than random
  removal (purity 0.639 against controls 0.650-0.703), not equally neutral.
- **31** (refit wins everywhere) ← its notebook. Flipped: refit beats slice
  almost as much on random same-size item sets as on themes, and on both
  December skies the shader theme loses (a coin flip across seeds). Pangea
  holds. The taxonomy flipped from class V to class I because only 8 of 799
  map items are dated September or later: a calendar effect, not a finding.
- **62** (subject and cover disagree) ← its notebook. Holds exactly (all 713
  per-save overlaps, 0.143 against a within-source 0.026). The November map's
  seed does not replay today, but the map sits inside seed-to-seed variation.
- **63** (shown follows subject as much as cover) ← its notebook. Weakened to
  undecided: shown sits +0.014 above cover at every k, but the interval holds
  zero under 34% of bootstrap seeds and a creator-cluster bootstrap spans
  -0.002 to +0.029. The other two sentences hold bit for bit.
- **71** (maps move together) ← its notebook. Holds on every sibling of the
  record's 417 frames (recomputed, JPEG q40, half size, cropped); no fresh
  sample yet, so this is robustness, not new data.

- **43** (the wall's evidence is 55.9% pictures) ← 49. Segments inherit their
  parent video's thumbnail, so the mosaics overstated their evidence;
  re-rendered one exemplar per note, distinct-image coverage is 45.9%. The
  same one-per-note rule now governs the hub's feature cards.

- **48** (spoken-written was real signal killed by a thin pole) ← 52. Chroma
  embeds a YouTube note's enrichment, not its transcript, so both poles of that
  contrast were composed prose — a blind pilot labels the doc corpus 39 written
  to 3 spoken. The 0.95 was provenance wearing a register label, and no amount
  of pole growth could have redeemed it; rebuilt as a within-video contrast the
  axis passes at 0.995 and survives a length control. The loss recorded in 48
  stands and its bar did not move.

One program-level correction has no earlier section to annotate, and is
recorded here instead. Section 24 found the deliberate-save label is a
disguised medium label — `ytk/signals.py` assigns r ≥ 1 from the source folder,
so every r ≥ 1 note is Instagram/TikTok/web and every r = 0 note but seven is
YouTube. Any pipeline weighting by r-levels is partly weighting by medium,
**the profile's alpha = 7 signal weighting included**. No section in
`docs/assets/` leans on r-level weighting, so nothing here needed annotating;
the implicated consumer is the profile pipeline, and the open question is
carried in
[the two-lenses ledger](assets/README-two-lenses-program.md). Section 26 then
closed it: the ranking the profile renders was substantially the medium's
(0/1000 medium-preserving shuffles reproduce the movement), and the corrected
signal now feeds the weight path in production.
