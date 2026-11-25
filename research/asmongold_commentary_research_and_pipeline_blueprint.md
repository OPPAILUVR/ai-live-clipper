# Asmongold Commentary Research & Separate Pipeline Blueprint

> [!NOTE]
> **Status: Research & Architecture Proposal Only (No Production Code Modified)**
> This report synthesizes **all prior Live Clipper research** alongside a **new empirical YouTube study of 100 Asmongold commentary, political, social, tweet, and reaction clips** (with word-for-word transcripts, `SensoryAnalyzer` scoring, and frame-by-frame visual layout inspections) to audit our current pipeline and specify a **separate, dedicated Asmongold pipeline**.

---

## 1. Synthesis of All Prior Repository Research

Before designing the Asmongold-specific pipeline, here is every confirmed finding already in the Live Clipper research archive:

| Prior Study | Sample / Scope | Key Confirmed Asmongold / Clipper Findings |
| :--- | :--- | :--- |
| [viral_clipper_master_study.md](file:///Users/luv/.gemini/antigravity/scratch/live-clipper/research/viral_clipper_master_study.md) | **408** Shorts total (**54** Asmongold Shorts: **10.61M** total views, **196,539** avg views, **4.03M** peak) | Asmongold's classic winners were deadpan memes (*"man..."*, 1.8M), absurd personal habits (*"drinks water"*, 1.5M), and sharp setup→punchline political/social reactions (*"...but the people are retarded"*, 4.03M). Flops (<200k) were rambling chat bickering (126.5 WPM vs 88.7 WPM on short meme punches). |
| [cutting_skill_mastery_and_transcript_analysis.md](file:///Users/luv/.gemini/antigravity/scratch/live-clipper/research/cutting_skill_mastery_and_transcript_analysis.md) | Live Clipper failed clip `live_004732aa_1794687836_569d1afa.mp4` | Loop-rate squeezing chopped an Asmongold segment at **19.04s** right on `"And let me."` mid-thought. Proved the need for `is_phrase_incomplete()`, dangling connective guards (`and`, `but`, `so`, `because`, `let me`), and extending through the natural verdict/punchline. |
| [livestreams_memes_study/metadata_top20.json](file:///Users/luv/.gemini/antigravity/scratch/live-clipper/research/livestreams_memes_study/metadata_top20.json) | **20** recent `@LivestreamsMemes` Asmongold Shorts (`1080x1920`, `60fps`) | High-performing Shorts (`>=200k` views, `n=10`) averaged **1,011,042 views** and **129.0s** duration (`61–180s`). Low-performing Shorts on the same channel (`<50k`, `n=5`) averaged **21,865 views** and **105.4s** (`60–176s`). |
| [master_multimodal_viral_synthesis.md](file:///Users/luv/.gemini/antigravity/scratch/live-clipper/research/master_multimodal_viral_synthesis.md) & [universal_multimodal_virality_matrix.md](file:///Users/luv/.gemini/antigravity/scratch/live-clipper/research/universal_multimodal_virality_matrix.md) | 408 evergreen + 124 real-time Shorts + OpenCV motion benchmarks | Identified that Asmongold reaction clips show **low kinetic energy (`0.07` avg)** and deadpan stares/head tilts rather than Speed/Kai chair leaps (`9.25–9.61`). Yet the **"Universal Matrix"** still hardcoded Speed/Kai physics into the shared scorer! |
| [ground_truth_calibration_matrix.json](file:///Users/luv/.gemini/antigravity/scratch/live-clipper/research/benchmark_bank/ground_truth_calibration_matrix.json) & [master_operating_ledger_and_directives.md](file:///Users/luv/.gemini/antigravity/scratch/live-clipper/research/master_operating_ledger_and_directives.md) | 500 viral + 200 low clips benchmark | Hardcoded `frame0_motion_threshold` (`<35` = dead zone), `acoustic_flux_threshold` (`>14dB`), `talking_head_no_action_penalty` (cap `<=65` if no expression shift in 2s), and a `28s` target (`38s` cap) in docs—rules built for explosive gaming/IRL hype, **not** Asmongold's daily commentary. |
| [this_week_trending_clipper_study.md](file:///Users/luv/.gemini/antigravity/scratch/live-clipper/research/this_week_trending_clipper_study.md) & [ronald_view_jail_comprehensive_study.md](file:///Users/luv/.gemini/antigravity/scratch/live-clipper/research/ronald_view_jail_study/ronald_view_jail_comprehensive_study.md) | 124 fresh 7-day Shorts + upload hygiene study | Real-time cultural/political/streamer news drives explosive multi-million velocity inside 48–72h when paired with clean metadata, zero tag-stuffing, and 0s dead-air starts. |

---

## 2. New Empirical YouTube Study: Asmongold Daily Commentary (High-View vs. Low-View)

We collected **100** Asmongold commentary, political, social, tweet-reading, and video-reaction clips ([dataset_raw.json](file:///Users/luv/.gemini/antigravity/scratch/live-clipper/research/asmongold_commentary_study/dataset_raw.json)), enriched **25** full records ([dataset_enriched.json](file:///Users/luv/.gemini/antigravity/scratch/live-clipper/research/asmongold_commentary_study/dataset_enriched.json)), downloaded & Whisper-transcribed full vertical Shorts ([analyzed_clips.json](file:///Users/luv/.gemini/antigravity/scratch/live-clipper/research/asmongold_commentary_study/analyzed_clips.json)), parsed YouTube auto-captions across high/low cross-channel clips ([srt_transcripts.json](file:///Users/luv/.gemini/antigravity/scratch/live-clipper/research/asmongold_commentary_study/srt_transcripts.json)), and extracted **39** video frames & thumbnails for visual inspection.

### A. Quantitative Summary (Enriched High `>=200k` vs. Low `<15k` Commentary Dataset)

| Group | Sample Count | Avg Views | Avg Duration | Duration Range | Primary Content Structure |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **High-View Winners (`>=200k`)** | `13` | **4,121,918** | **106.8s** | `44s – 165s` (up to `177s` in `@LivestreamsMemes`) | **Tightly edited Story Arc**: Instant Hook (0–3s) → Concrete Evidence / Source Video or Tweet → Interjected Reactions → Final Moral / Verdict |
| **Low-View Flops (`<15k`)** | `12` | **6,879** | **87.2s** | `5s – 176s` | Unedited solo webcam venting, contextless tweet scrolling, dead air, mid-thought cuts, or static generic moralizing videos |

### B. Controlled Same-Channel & Cross-Channel Case Studies (Transcripts + Metrics)

| Video ID | Views | Dur | WPM | Current `SensoryAnalyzer` Result | Opening Hook (`0–3.5s`) & Closing Cut | Verdict: Why It Won or Flopped |
| :--- | :---: | :---: | :---: | :--- | :--- | :--- |
| `HuYC3porNgM` (*How The Average American Feels*) | **2,443,277** | `165s` | `195.6` | **`49.18` (`sensory_passed=False`)** `motion=14.01`, `face=84.52`, `flux=74.20` | **Start (`0.0s`)**: *"Can the people running this fucking country just shut the fuck up for five minutes?"*<br>**End (`164.3s`)**: *"Yeah, you have to get these people on your side. Because if you don't it's just not gonna happen."* | **WINNER**: Relatable populist political hook at `t=0.0s`, concrete timeline (oil/Iran/Trump/Democrats), Asmon's analytical take spliced mid-way & as the final election verdict. |
| `QOmCvf6sUNo` (*Huge political tiktoker just ruined his life..*) | **2,551,359** | `157s` | `235.8` | N/A (16:9 clip) | **Start (`0.2s`)**: *"Oh, this was crazy..."* → instant narrator/context setup (*"Once again, Dean Withers... committed career suicide"*) → receipts → **End**: *"this will [f**k] me for life."* | **WINNER**: Clear **3-act villain arc**: Stakes setup → Receipt clips (the exact doxxing threat) → Asmon's principled condemnation (*"weaponize CPS"*) → villain's own regret clip. |
| `dEOh-NT7Umk` (*Elon Musk f*cked up real bad..*) | **1,746,628** | `77s` | `136.4` | N/A (16:9 clip) | **Start (`0.3s`)**: Brief context → *"Grok is praising Hitler."* → *"What?!"* → **End (`77s`)**: *"I think AI is going to kill us. I think it might."* | **WINNER**: **Absurd factual escalation** + deadpan punchline ending right on Asmon's comedic doom verdict. |
| `VCmQUYUYDfg` (*Are We Doomed?*) | **1,395,670** | `176s` | `139.1` | **`34.76` (`sensory_passed=False`)** `motion=5.51`, `face=90.49`, `flux=40.52` | **Start (`0.0s`)**: *"We are literally doomed. An American high school English teacher reads real responses..."* → **End (`175.9s`)**: *"stone etchings of Socrates complaining about this... I mean really guys, come on."* | **WINNER**: Opens with the exact X/Twitter caption shown on screen (`@WallStreetApes`) as Asmon reads it, plays tight teacher examples with short reactions, closes with a **30s historical perspective synthesis**. |
| `kTP_0peOHiE` (*Hasan has hit rock bottom..*) | **1,339,729** | `118s` | `178.5` | N/A (16:9 clip) | **Start (`1.0s`)**: *"Oh my god."* → source VOD evidence → Asmon points out exact frame (*"he muted the mic / dog shakes"*) → **End**: punchline (*"Thunder Dome."*) | **WINNER**: **Forensic breakdown + contrast**: Slows/isolates specific receipts in another streamer's clip, alternates Asmon evidence callouts with direct source quotes, ends on a sharp punchline. |
| `GXcmBCGSxoE` (*SpaceX Did It Again*) | **679,458** | `177s` | `115.9` | **`41.67` (`sensory_passed=False`)** `motion=8.57`, `face=95.56`, `flux=53.43` | **Start (`0.0s`)**: *"It is going to start like everything with the launch..."* → **End (`175.7s`)**: *"Can you imagine being there and seeing it? That was insane."* | **WINNER**: High visual spectacle (`Starship` launch/re-entry) paired with genuine awe reactions during visual milestones. |
| `V20fHLSfREM` (*Hasan vs Asmon Midterm Results*) | **296,596** | `44s` | `136.4` | N/A | **Start (`0.0s`)**: Hasan (*"Oh my god, I'm so blue"*) cut back-to-back vs Asmon (*"They've been cheating for years, yeah... Okay."*) | **WINNER (Short-Punch)**: **Split-contrast editing** — juxtaposes opposing political reactions in 44s. |
| `aLzvKgeuF9k` (*The Uncomfortable Truth...*) — **SAME CHANNEL `@LivestreamsMemes`** | **12,461** | `176s` | `190.2` | **`30.86` (`sensory_passed=False`)** `motion=7.81`, `face=76.76`, `flux=34.27` | **Start (`0.0s`)**: *"Why women remain children..."* → **End (`175.6s`)**: *"you will then receive that back."* | **FLOP (Same channel as 2.44M hit!)**: Visuals were **static black-screen white/red stick figures** (low visual retention), repetitive generic gender-war essay with no concrete incident/villain/receipts, and Asmon only added a lukewarm hedged conclusion. |
| `aJ3fBFoHgy8` (*Asmongold TROLLS Pokimane On Twitter*) | **7,454** | `46s` | `60.0` | Slow dead air (`14s` pause) | **Start (`0.5s`)**: *"what is she I mean guys come on..."* → **End**: *"okay so anyway uh let's see here"* | **FLOP**: **Dead air** (`60 WPM`, 14-second silence from `9.8s` to `24.0s` while typing), vague ungrounded narration, **cuts mid-transition** before any payoff happens, plus misleading `(GONE WRONG)` clickbait. |
| `uwq7BYpGDKE` (*Asmongold RAGE QUITS Over Election Fallout*) | **110** | `126s` | `161.0` | N/A | **Start (`0.0s`)**: *"Okay. Okay, I'm going to be honest..."* → **End (`126s`)**: *"I'm pissed. I'm so mad. The chickens have come home to roost."* | **FLOP**: **126s of pure unedited solo facecam venting** with **zero external video, tweet, or news article on screen**; repeats *"I'm frustrated / I'm mad"* 6+ times in circles with no visual anchor or argument progression. |
| `MqRhHPb5YJw` (*The Reason Asmongold gets involved in drama*) | **55** | `42s` | `155.7` | N/A | **Start (`0.8s`)**: ***"and*** *chocolate twitter drama was funny i just uh..."* → **End**: *"it's not really a big deal to me"* | **FLOP**: Starts **mid-conjunction (`"and..."`)**, uncontextualized vague reference (*"that drama yesterday"* — viewer doesn't know what tweet/person!), meandering filler (*"like i think that like"*), flat anti-climax ending. |

---

## 3. Visual Layout & Stream Geometry Findings (Observed Directly From Frames)

### A. What Asmongold's Raw Stream Looks Like
From [sample_asmon_frame.jpg](file:///Users/luv/.gemini/antigravity/scratch/live-clipper/research/sample_asmon_frame.jpg) (`1920x1080`, `60fps`):
- **Asmongold Facecam OBS Box**: Fixed in **bottom-left corner** at **`x = 0..537` (`28.0%` width), `y = 633..1080` (`41.4%` height)** (`537x447`px).
- **Primary Content Zone (Browser / X / YouTube / Reddit)**:
  - Chrome UI bar occupies `y = 0..72`; Windows taskbar occupies `y = 1040..1080`.
  - When reading **X / Twitter**, the active tweet column sits cleanly at **`x = 538..1270`** (`~732px` wide — almost completely to the right of his facecam!), while `x = 230..530` is X's navigation sidebar and `x = 1280..1720` is `"What's happening"` clutter.
  - When watching **YouTube / TikTok / News Videos**, he watches either inside the browser frame or **fullscreen 16:9** with his bottom-left corner cam overlaid (`x=0..537, y=633..1080`).
  - Between clips/tweets, he frequently switches or talks **long-form at the camera** (solo commentary / verdict).

### B. How Top Vertical Clippers (`@LivestreamsMemes`) Actually Frame Asmongold
Inspecting frames across all 7 `@LivestreamsMemes` Shorts (`HuYC3porNgM`, `VCmQUYUYDfg`, `GXcmBCGSxoE`, `MOJHlOJiP9M`, `lSXY6k8olqY`, `rGH0Gd2YIt0`, `7ShIAzD4IOs`) revealed a **100% consistent visual template** — the exact opposite of Live Clipper's current `40_60`:

1. **Top `~55%` (`y = 0..1040`) = SOURCE CONTENT (Video / Tweet Card / Meme)**
   - In [VCmQUYUYDfg_t01.jpg](file:///Users/luv/.gemini/antigravity/scratch/live-clipper/research/asmongold_commentary_study/frames/VCmQUYUYDfg_t01.jpg) (**1.40M views**), the top panel holds BOTH the zoomed TikTok video AND the **full readable X/Twitter post (`@WallStreetApes`)** above a crisp white divider! Zero left/right text truncation.
   - In [MOJHlOJiP9M` (`frame_MOJH.jpg`, 4.58M views)](file:///Users/luv/.gemini/antigravity/scratch/live-clipper/research/livestreams_memes_study/videos/frame_MOJH.jpg) and [GXcmBCGSxoE_t35.jpg](file:///Users/luv/.gemini/antigravity/scratch/live-clipper/research/asmongold_commentary_study/frames/GXcmBCGSxoE_t35.jpg) (**679k views**), the top tile frames the full reacted video cleanly without Chrome tabs or Windows taskbar clutter.
   - Source attribution (`@THE_STILLNESS_PROJECT`, `@MISS.DUGAN1`, `X SPACEX`) sits cleanly in the top-left corner (`8px` bold pill/outline).
2. **Crisp Horizontal White Divider (`2–4px`)** separating Content (Top) from Asmongold (Bottom).
3. **Bottom `~45%` (`y = 1044..1920`) = ZOOMED ASMONGOLD FACECAM**
   - Cropped tightly to `537x447` corner cam (`x=0..537, y=633..1080`) and scaled/centered on Asmon + Shure SM7B mic. Putting Asmon on the **bottom** anchors viewer eye-tracking right above Shorts UI while the **top half** carries the visual hook/tweet/video immediately at eye level on mobile!
4. **Captions Placed at the Center Seam (`y ~ 0.45–0.50`)**
   - Look at [HuYC3porNgM_t01.jpg](file:///Users/luv/.gemini/antigravity/scratch/live-clipper/research/asmongold_commentary_study/frames/HuYC3porNgM_t01.jpg) and [VCmQUYUYDfg_t35.jpg](file:///Users/luv/.gemini/antigravity/scratch/live-clipper/research/asmongold_commentary_study/frames/VCmQUYUYDfg_t35.jpg): bold uppercase/lowercase outlined captions (white + yellow highlight) sit right above the horizontal divider line (`~45–50%` vertical height) — **never** at `y=0.85` where YouTube Shorts' title, channel handle, and description overlay sit!

> [!WARNING]
> **Why Pure Solo Facecam Fails on Asmongold (`uwq7BYpGDKE` — 110 views vs. `HuYC3porNgM` — 2.44M views)**
> Both videos are ~2+ minutes of political commentary. `uwq7BYpGDKE` stayed on a static solo webcam rant for 126s and died at **110 views**. `HuYC3porNgM` kept a concrete external video/voice on the Top tile while Asmongold reacted on the Bottom tile and hit **2.44M views**. For Asmongold, **visual grounding (video/tweet/article/image) + reaction verdict** is the winning unit — never 90 seconds of solo floating-head venting with nothing shown on screen!

---

## 4. Audit of Live Clipper's Current Method vs. Empirical Asmongold Reality

Evaluating each stage of our current live pipeline ([moment_evaluator.py](file:///Users/luv/.gemini/antigravity/scratch/live-clipper/src/services/live_clipper/moment_evaluator.py), [context_trimmer.py](file:///Users/luv/.gemini/antigravity/scratch/live-clipper/src/services/live_clipper/context_trimmer.py), [sensory_analyzer.py](file:///Users/luv/.gemini/antigravity/scratch/live-clipper/src/utils/sensory_analyzer.py), [split_40_60/filter_builder.py](file:///Users/luv/.gemini/antigravity/scratch/live-clipper/src/media/layouts/split_40_60/filter_builder.py), [subtitles_and_titles.py](file:///Users/luv/.gemini/antigravity/scratch/live-clipper/src/services/live_clipper/subtitles_and_titles.py)):

| Current Live Clipper Stage | What Our Code Currently Does | Verdict for Asmongold | Exact Gap / Failure Mode Observed |
| :--- | :--- | :---: | :--- |
| **1. `SensoryAnalyzer` Physics Calibration** | `0.45*motion + 0.35*acoustic_flux + 0.20*facial`, `sensory_passed = score >= 65`; mixed **`0.6*AI + 0.4*sensory`** (`moment_evaluator.py` + `sensory_analyzer.py:211-225`) | **BROKEN / HURTING CLIPS** | **7 out of 7 (100%)** real viral Asmongold Shorts tested (`4.58M`, `2.44M`, `2.28M`, `1.40M`, `679k`, `238k`, `115k`) **FAILED `sensory_passed` (`score = 34.76..49.18`)** because Asmongold sits still (`motion = 4.18..16.09`). Currently penalizing his best political/tweet takes! |
| **2. Rolling Buffer & Analysis Window** | `evaluate_buffer_for_moments()` merges max **`8` chunks (8 minutes)** (`chunks[-8:]`) on a 60s rolling check (`moment_evaluator.py:75`). | **TOO SHORT & STATELESS** | Asmongold's best commentary segments follow a **React Arc** (`Setup -> Watch 1-4m external video / read thread -> Pause & 1-3m verdict -> Related follow-up`). An 8-minute window frequently cuts mid-segment, and each evaluation cycle has no memory of the *topic timeline* across chunks. |
| **3. Speaker / Source Attribution** | Runs plain Whisper `base` on mixed audio without separating **external video/tweet audio** from **Asmongold's voice**, and feeds one flat transcript to Flash (`moment_evaluator.py:118-240`). | **CRITICAL GAP** | Look at `HuYC3porNgM` & `VCmQUYUYDfg`: the transcript contains **two voices** (the reacted TikToker/news clip AND Asmongold). Flat transcripts confuse the LLM about *who said what* (`"Trump says this..."` = source video vs `"By the way, this is what Americans think..."` = Asmongold). |
| **4. Visual Action Pre-Pass** | `analyze_visual_actions(merged_video, 4)` scans for chair jumps, slams, open-mouth screams (`motion_analyzer.py`). | **WRONG SIGNAL** | Asmongold commentary transitions happen via **scene cuts / screen state changes**: `X/Tweet Scroll`, `YouTube Video Playing vs Paused`, `Article Reading`, vs `Solo Cam Rant` — not chair leaps! |
| **5. Duration & Trimming (`context_trimmer.py`)** | `min_duration=30.0`, `max_duration=175.0`, `sweet_spot=60.0`; `apply_context_preroll_and_postroll()` checks `is_phrase_incomplete()` (`context_trimmer.py`). | **PARTIALLY RIGHT, NEEDS ARC LOGIC** | Good `30–175s` bounds and sentence-completeness guards, **but** lacks Asmongold's two distinct archetypes: **(A) Sharp 15–45s Cynical/Comedic One-Liner Punch** vs **(B) Complete 60–175s Evidence → Verdict Commentary Arc**, and lacks **internal dead-air / filler compaction** (trimming 10s+ silent reading/typing stalls inside a clip!). |
| **6. Layout Engine (`split_40_60/filter_builder.py`)** | `build_corner_40_60_filter()` puts **Facecam on TOP (`760px`)** and **Center-Crops Content (`1006x1080`) on BOTTOM (`1160px`)**, `caption_y=0.85` (`filter_builder.py:63-118`). | **INVERTED + CROPS TWEETS** | 1) **Top/Bottom is inverted** vs `@LivestreamsMemes` (all 7 winners put **Content Top 55% / Asmon Bottom 45%**).<br>2) **Fixed `1006x1080` slice crops off edges** of 16:9 reacted videos and includes Chrome tabs (`y=0..72`), Windows taskbar (`y=1040..1080`), and X sidebars!<br>3) **No Tweet/Viewport Zoom**: On X (`x=538..1270`), it fails to isolate the tweet card cleanly so mobile viewers can actually read what Asmongold is reading! |
| **7. Subtitle Placement (`subtitles_and_titles.py`)** | `caption_y=0.85` in `40_60` or `0.80` in `crop_blur`, `HookTitle` `MarginV=220`. | **COLLIDES / MISPLACED** | At `y=0.85`, captions sit over Asmongold's chest/mic near the bottom Shorts UI. Top Asmongold Shorts place captions right at the **seam (`y=0.47–0.51`)** with source/topic context clearly visible above. |
| **8. Hook Title & Thumbnail Philosophy** | Uses generic gamer shock triggers (`0 IQ`, `200 IQ`, `BANNED`, `CAUGHT`). | **MISMATCHED VOCAB** | Asmongold's top commentary titles use **Stakes / Ruin / Absurdity / Relatable Framing**: *"How The Average American Feels"*, *"Are We Doomed?"*, *"Huge political tiktoker just ruined his life.."*, *"Elon Musk f*cked up real bad.."*, *"bro dodged a bullet.."* |

---

## 5. Proposed Architecture: Separate Dedicated Asmongold Pipeline (`asmongold_pipeline/`)

Per your requirement: **every Asmongold buffer clip and every transcript will flow through an Asmongold-specific Timeline + Pipeline**, completely decoupled from Speed/Kai gaming/IRL streamers so improving Asmongold never breaks Speed/Kai/Nick, and vice versa.

### High-Level Pipeline Flow

```mermaid
flowchart TD
    A["Worker 1: Rolling Buffer (zackrawrr)<br/>20-30 min rolling 60s chunks"] --> B["Asmongold Timeline Builder<br/>Persist continuous Timestamped Ledger (transcript + screen state)"]
    B --> C["Screen-State & Scene Classifier (1 fps)<br/>1. X/Tweet Feed  2. External Video  3. Article/Reddit  4. Solo Cam"]
    B --> D["Dual-Signal Audio Attribution<br/>Voice Activity + Acoustic Profile (Asmon Mic vs Desktop Media Audio)"]
    C & D --> E["Asmongold Topic Segmenter (Sliding 12-18 min Window)<br/>Groups buffer into complete Narrative Units: Setup -> Evidence -> Verdict"]
    E --> F{"Archetype & Virality Scorer (AI + Asmon-Calibrated Rules)<br/>(NO high-motion penalty!)"}
    F -->|"Score < Threshold"| G["Log to Asmon Timeline & Skip"]
    F -->|"Archetype A: Short Punch (15-50s)<br/>or Archetype B: Commentary Arc (60-175s)"| H["Asmon Context & Silence Trimmer<br/>Trim dead-air scrolling (>2.5s), enforce 0.0s hook & complete verdict ending"]
    H --> I["Asmongold Smart Layout Compositor (1080x1920)<br/>Top 55% (1040px): Viewport-Cropped Content (Tweet / Video / Article)<br/>Bottom 45% (880px): Zoomed Asmon Facecam (0..537, 633..1080)<br/>Dynamic Switch to Full-Cam on closing solo verdict"]
    I --> J["Seam Captions (y=0.49) + Source Tag + Asmon Hook Title + High-CTR 9:16 Thumb"]
```

---

### Detailed Specification of the 7 Modules in the Asmongold Pipeline

#### Module 1: Persistent Asmongold Stream Timeline (`timeline_store.py`)
Instead of throwing away context after an 8-chunk snapshot:
- Every 60s buffer chunk recorded for Asmongold is transcribed **once** (upgrading to Whisper `small` or `base` with `word_timestamps=True`, cached per chunk ID so we never re-transcribe unchanged chunks!) and appended to a persistent per-stream JSON/DB timeline (`stream_timeline`).
- Each timeline entry stores `(abs_time_s, speaker_guess, screen_mode, text, audio_rms, face_expr_delta)`:
  - Allows the evaluator to look across **12–18 minutes of context** to see where a political/social reaction **started** (e.g., opening a tweet or pressing play on a 3-minute TikTok) and where Asmongold **landed his final concluding verdict**, even if those sit 4+ minutes apart!

#### Module 2: Screen-State & Content Viewport Detector (`screen_classifier.py`)
Runs lightweight 1 fps CV + layout detection tailored to Asmongold's `1920x1080` OBS canvas (`facecam = x:0..537, y:633..1080` verified dynamically via corner edge/face check):
- **Mode 1 — `TWEET_READ` (X / Twitter)**: Detects X dark/light post column geometry (`x≈538..1270, y≈72..1030`) and high text-density lines inside the central column while filtering out Chrome tabs (`y<72`), left nav (`x<530`), right trending bar (`x>1275`), and Windows taskbar (`y>1040`).
- **Mode 2 — `VIDEO_REACT` (YouTube / TikTok / Instagram / Rumble)**: Detects dynamic pixel variance inside either an embedded video box (`x≈540..1270`) OR fullscreen 16:9 media (`x≈0..1920` minus bottom-left facecam overlay).
- **Mode 3 — `ARTICLE_REDDIT`**: Detects article/Reddit card column (`r/LivestreamFail`, news pages) and isolates the readable headline + top paragraph region.
- **Mode 4 — `SOLO_CAM`**: Fullscreen Asmongold webcam (`face_h_frac >= 0.25`) or prolonged unchanged browser frame with Asmongold speaking continuously.

#### Module 3: Dual-Source Audio & Speaker Attribution (`speaker_tagger.py`)
Solves the biggest transcription confusion in reaction streams:
- Distinguishes `[SOURCE_MEDIA]` vs `[ASMONGOLD]` per Whisper segment using two fast local signals (no external API cost):
  1. **Acoustic signature**: Asmongold's Shure SM7B close-mic voice has distinct low-end chest warmth/SNR and aligns with subtle lip/jaw motion inside the bottom-left facecam ROI (`x:0..537, y:633..1080`), whereas an external video playing has audio energy while Asmon's facecam ROI shows closed-mouth listening/watching!
  2. **Pauses & playback transitions**: When the source video pauses (`audio dip -> Asmon speaks -> audio resumes`), tags transitions cleanly:
     `[00:00-00:35 SOURCE_VIDEO] ...` → `[00:35-00:52 ASMONGOLD] "By the way, this is why..."`
- Result: The LLM immediately sees the **Setup (Source)** vs **Reaction/Verdict (Asmon)** structure!

#### Module 4: Asmongold-Calibrated Virality & Archetype Scorer (`asmon_scorer.py`)
Replaces Speed/Kai motion penalties with a **0% optical-flow-jump penalty** and scores clips across **3 Proven Asmongold Archetypes**:

1. **Archetype A — Short Deadpan / One-Liner Punch (`15–50s`, WPM 70–130)**
   - Trigger: Short bizarre video/meme/tweet (`<15s` setup) → sudden pause/stare → devastating cynical or comedic punchline → laugh/cut within `0.5s`. (Proven up to **4.03M–4.58M views**).
2. **Archetype B — Political / Social Commentary & "Receipt" Breakdown (`60–175s`, WPM 130–220)**
   - Trigger: Clear **4-Beat Narrative**:
     1. **Cold Hook (`0–3s`)**: Either an explosive source line (`"Can the people running this f***ing country..."`) OR Asmongold stating the exact premise/headline (`"We are literally doomed..."` / `"Hasan called his dog..."`).
     2. **Concrete Evidence / Receipts**: Real video clip, real tweet, specific policy/event/person named (**reject** vague ungrounded complaining with no on-screen evidence like `uwq7BYpGDKE`!).
     3. **Mid-Clip Reality Check**: Asmon interrupts to reframe why regular people agree or why the target lied.
     4. **Closing Verdict (`final 10–35s`)**: Principled takeaway, historical analogy, or devastating moral summary (`"stone etchings of Socrates"`, `"weaponize CPS"`, `"you have to get these people on your side"`).
3. **Archetype C — Cross-Creator Debate / Contrast (`35–120s`)**
   - Trigger: Comparing two creators/clips or calling out hypocrisy with frame-by-frame proof (e.g., `kTP_0peOHiE` 1.34M, `V20fHLSfREM` 296k).

**Hard Rejection Filters (Eliminating the `<15k` Flop Patterns Found in Research)**:
- Reject clips with **>35% Solo Cam without an active video/tweet visual anchor** unless it's a sharp `<35s` personal story/one-liner.
- Reject **generic gender-war / vague self-help slop** on static black-screen graphics with no real-world news/person/event (the `aLzvKgeuF9k` 12.4k failure pattern).
- Reject **circular repetitive venting** (same emotional phrase repeated 3+ times without new facts, e.g., `uwq7BYpGDKE` 110 views).
- Reject **untrimmed dead air** (`>2.5s` silent typing/scrolling like `aJ3fBFoHgy8` 7.4k) unless compressed via jump-cut!

**New Asmongold Calibration Weights** (replacing `SensoryAnalyzer`'s 45% motion weight):
- **75% Narrative & Topic Virality Score** (LLM evaluation against Archetypes A/B/C, stakes, real-world entity clarity, hook strength, verdict completeness)
- **15% Vocal Clarity & Hook Presence** (`first_word <= 0.6s`, opening acoustic speech presence `>= 45`, zero dead-air start)
- **10% Visual Anchor Variety** (Facecam + Active Video/Tweet present; slight penalty only if top panel is dead/static black screen for >15s)

#### Module 5: Asmongold Context Trimmer & Jump-Cut Compactor (`asmon_trimmer.py`)
Extends our existing [context_trimmer.py](file:///Users/luv/.gemini/antigravity/scratch/live-clipper/src/services/live_clipper/context_trimmer.py) rules specifically for long-form reactions:
- **Start Snap (`0.0s` Hook)**: Never start mid-conjunction (`"and chocolate twitter drama..."`), never start with `"uh / okay so let's see"` — snap cleanly to either the **first syllable of the source video's hook** OR **Asmongold's premise-setting sentence**.
- **Internal Dead-Air Compaction (NEW — crucial for Tweets & Pauses!)**: When Whisper timestamps reveal a **`>= 2.2s` silent gap** while Asmongold silently scrolls/reads chat/opens a tab mid-clip, optionally cut those dead frames out cleanly (`0.15s` audio crossfade) so a 140s clip stays crisp without `aJ3fBFoHgy8`-style dead air!
- **End Snap (Verdict Closure)**: Require complete grammatical closure + semantic resolution (not just end-of-sentence, end-of-*argument*). Supports `15–50s` for Archetype A and `60–175s` for Archetype B.

#### Module 6: Inverted Asmongold Top-Content / Bottom-Cam Layout Compositor (`asmon_layout.py`)
Replaces `40_60` **only for Asmongold** with an adaptive **Top-Content (`55%` = `1080x1040`) / Bottom-Asmongold (`45%` = `1080x880`)** stack separated by a clean `4px` white/light divider, matching all 7 viral `@LivestreamsMemes` references:

| Screen Mode Detected | Top Tile (`1080 x 1040`) Framing Rule | Bottom Tile (`1080 x 876`) Framing Rule |
| :--- | :--- | :--- |
| **`TWEET_READ` (X / Article)** | **Smart Viewport Crop**: Isolates **`x = 538..1270, y = 74..1030`** (removing X sidebar, trending panel, Chrome tabs, Windows taskbar!), scaled cleanly (`force_original_aspect_ratio=decrease` + dark Twitter-matched pad/blur) so **every word of the tweet is 100% readable** on phones! | Zoomed Asmongold Facecam (`x=0..537, y=633..1080` centered dynamically via YuNet face box) + mic. |
| **`VIDEO_REACT` (16:9 / Vertical Media)** | Fits full active media frame cleanly (16:9 letterboxed with ambient match or zoomed video player without slicing off left/right speakers/subtitles!). | Zoomed Asmongold Facecam (`1080x876`), sharp Lanczos upscale + subtle contrast/unsharp. |
| **`SOLO_CAM_VERDICT` (Brief closing rant `<=25s`)** | Optional **Dynamic Cutaway** (like pro clippers!): keeps Top Content visible during evidence, and optionally switches to fullscreen Asmongold zoom (`9:16`) ONLY if a closing 10–20s standalone punchline follows, or keeps split if visual context helps retention. | Same zoomed facecam. |

#### Module 7: Packaging — Seam Captions, Curiosity-Gap Titles & 9:16 Thumbnails
- **Captions**: Rendered at **`y = 0.48–0.51`** (just above the horizontal divider bar, matching `HuYC3porNgM` & `VCmQUYUYDfg`), crisp bold sans-serif white text with active **Electric Yellow (`#FFFF00`)** keyword emphasis (`<= 4 words` per line so it never blocks tweet text below/above).
- **Title Formulas Tested on Asmongold Commentary** (`3–7 words`, max `45` chars, zero clickbait lies):
  - **Doom / Absurdity Question**: *"Are We Doomed?"*, *"Is This Actually Real?"*
  - **Impact / Career Stakes**: *"[Subject] Just Nuked Their Career.."*, *"[Person] F*cked Up Real Bad.."*
  - **Societal Mirror**: *"How The Average American Feels"*, *"You Can't Make This Up"*
  - **Forensic Reveal**: *"Watch What He Just Admitted"*
- **9:16 High-CTR Thumbnail**: Generated from peak emotional frame (shock/disbelief face + the actual tweet headline/entity visual) using our v3 high-CTR 9:16 thumbnail engine.

---

## 6. Recommended Next Steps (Awaiting Your Approval)

If you approve this research and blueprint, here is the clean, isolated implementation plan (zero impact on Kai/Speed/Nick/other streamers):

1. Create a dedicated package `backend/src/pipelines/asmongold/` containing:
   - `timeline_store.py` (12–18 min persistent rolling chunk transcript & state timeline)
   - `screen_classifier.py` (`TWEET_READ` / `VIDEO_REACT` / `ARTICLE_REDDIT` / `SOLO_CAM` + OBS ROI calibration)
   - `speaker_tagger.py` (`[SOURCE_MEDIA]` vs `[ASMONGOLD]` attribution)
   - `asmon_scorer.py` (Asmongold-calibrated virality prompt & scoring without Speed/Kai motion penalties)
   - `asmon_trimmer.py` (0s hook snap, `>=2.2s` silent scroll jump-cut compaction, verdict completion)
   - `asmon_layout.py` (Top 55% smart-cropped Content / Bottom 45% Asmongold Facecam + `y=0.49` seam subtitles)
   - `pipeline.py` (entrypoint routed ONLY when streamer matches `asmongold` / `zackrawrr` / commentary mode)
2. Wire a clean router check in [moment_evaluator.py](file:///Users/luv/.gemini/antigravity/scratch/live-clipper/src/services/live_clipper/moment_evaluator.py) so `asmongold`/`zackrawrr` (or any commentary-flagged streamer) routes into `asmongold_pipeline`, while all other streamers keep the existing pipeline untouched.
3. Run an offline validation test on `sample_asmon_raw.mp4` + existing `research/` clips to verify rendered output visually, layout framing, captions, and virality score calibration before restarting workers.
