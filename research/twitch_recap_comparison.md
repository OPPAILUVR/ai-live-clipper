# Twitch Vertical Format Analysis & Implementation

Comparison between the official Twitch vertical recap (`caseoh_twitch_vertical.mp4`), our previous clip (`caseoh_live_40_60_30s.mp4`), and the updated matched production render (`caseoh_matched_twitch_format.mp4`).

---

## 1. Direct Visual Comparison

````carousel
![Twitch Official Vertical Recap](/Users/luv/.gemini/antigravity/brain/f8c2c488-830f-4375-9e1e-3e37c7a0d8a2/twitch_comparison/twitch_vert_f5.jpg)
<!-- slide -->
![Our Replicated Twitch Format](/Users/luv/.gemini/antigravity/brain/f8c2c488-830f-4375-9e1e-3e37c7a0d8a2/twitch_comparison/recreated_f5.jpg)
<!-- slide -->
![Previous Attempt (Bottom Cam with Gap)](/Users/luv/.gemini/antigravity/brain/f8c2c488-830f-4375-9e1e-3e37c7a0d8a2/twitch_comparison/our_old_clip_f15.jpg)
````

---

## 2. Key Differences Identified & Fixed

| Feature | Twitch Official Format | Our Previous Attempt | Updated Production Implementation |
| :--- | :--- | :--- | :--- |
| **Facecam Position** | **Top 40%** ($1080 \times 760\text{px}$) | Bottom 40% ($1080 \times 768\text{px}$) | **Top 40%** ($1080 \times 760\text{px}$) |
| **Gameplay Position** | **Bottom 60%** ($1080 \times 1160\text{px}$) | Top 60% ($1080 \times 1152\text{px}$) | **Bottom 60%** ($1080 \times 1160\text{px}$) |
| **Divider / Gap** | **Zero gap** (direct seamless stack) | 4px divider border & black gap | **Zero gap** (seamless `vstack`) |
| **Facecam Quality** | High sharpness, exact $1.42:1$ aspect ratio | Soft/blurry, distorted aspect ratio | **Lanczos + Unsharp filter**, 1:1 aspect |
| **Gameplay Screen Width** | **$1004\text{px}$** captured ($52.4\%$ of screen) | $1012\text{px}$ stretched & shifted | **$1006\text{px}$** captured, centered on action |

---

## 3. Pixel-Level Twitch Geometry

Through pixel-level cross-correlation with Twitch's raw stream:
1. **Facecam Extraction**:
   - Raw stream coordinates: $x = 6, y = 152, w = 390, h = 274$.
   - Dest tile: $1080 \times 760$ (exact aspect ratio match: $\frac{390}{274} \approx 1.423 \approx \frac{1080}{760}$).
   - Sharpening: `unsharp=lx=3:ly=3:la=0.6` prevents soft upscaling artifacts.
2. **Gameplay Extraction**:
   - Raw stream coordinates: $x = 480, y = 0, w = 1006, h = 1080$.
   - Captures the entire vertical 1080p game height and over half ($52.4\%$) of the horizontal frame, centered directly on the player vehicle and street.
   - Dest tile: $1080 \times 1160$ (aspect-preserving scale).
3. **Stacking**:
   - `[top][bottom]vstack=inputs=2[vout]` with 0px gap, no black bars.

---

## 4. Production Links & Outputs

- **Replicated Video File**: [caseoh_matched_twitch_format.mp4](file:///Users/luv/.gemini/antigravity/scratch/live-clipper/research/twitch_reference/caseoh_recreated_twitch_format.mp4)
- **Local Web Preview**: [http://localhost:3107/caseoh_matched_twitch_format.mp4](http://localhost:3107/caseoh_matched_twitch_format.mp4)
- **Backend Code**: [streamer_layout.py](file:///Users/luv/.gemini/antigravity/scratch/live-clipper/src/media/streamer_layout.py#L226-L310)
