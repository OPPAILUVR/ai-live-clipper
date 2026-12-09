"""Smart Multi-Span Story Condensation + Blind Completeness Check + 1-Pass Auto-Bridge Repair."""

from __future__ import annotations

import asyncio
import json
import logging
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ...ai import AntigravityDirectModel
from .buffer_manager import _ffmpeg_path

logger = logging.getLogger(__name__)

MAX_FINAL_CLIP_S = 90.0
CONDENSE_TRIGGER_S = 84.0
CONDENSE_TARGET_MIN_S = 45.0
CONDENSE_TARGET_MAX_S = 84.0
CONTINUOUS_ONLY_MODES = {"movie", "silent", "music"}
CONTINUOUS_ONLY_EMOTIONS = {"action_climax", "physical_comedy", "music_performance"}


def should_condense_clip(
    duration_s: float,
    has_audio: bool,
    media_mode: str,
    emotion_category: Optional[str],
    segment_count: int,
) -> bool:
    """Return True only for long dialogue/commentary clips where multi-span condensation won't break motion/music."""
    if not has_audio or duration_s <= CONDENSE_TRIGGER_S or segment_count < 6:
        return False
    if (media_mode or "").strip().lower() in CONTINUOUS_ONLY_MODES:
        return False
    if (emotion_category or "").strip().lower() in CONTINUOUS_ONLY_EMOTIONS:
        return False
    return True


def snap_spans_to_segments(
    raw_spans: Sequence[Sequence[float]],
    rel_segments: Sequence[Dict[str, Any]],
    total_dur: float,
) -> List[Tuple[float, float]]:
    """Snap AI [start, end] spans to Whisper segment boundaries and merge gaps < 2.0s."""
    snapped: List[Tuple[float, float]] = []
    segs = list(rel_segments)
    for pair in raw_spans:
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
            continue
        try:
            rs, re_ = float(pair[0]), float(pair[1])
        except (TypeError, ValueError):
            continue
        if re_ <= rs + 1.0:
            continue
        matched = [s for s in segs if float(s["end"]) > rs + 0.15 and float(s["start"]) < re_ - 0.15]
        if not matched:
            continue
        s_idx = segs.index(matched[0])
        e_idx = segs.index(matched[-1])
        prev_end = float(segs[s_idx - 1]["end"]) if s_idx > 0 else 0.0
        next_start = float(segs[e_idx + 1]["start"]) if e_idx + 1 < len(segs) else total_dur

        clean_s = max(prev_end, float(matched[0]["start"]) - 0.08, 0.0)
        clean_e = min(
            next_start - 0.03 if next_start > float(matched[-1]["end"]) + 0.05 else total_dur,
            float(matched[-1]["end"]) + 0.20,
            total_dur,
        )
        if clean_e > clean_s + 1.0:
            snapped.append((round(clean_s, 3), round(clean_e, 3)))

    snapped.sort(key=lambda x: x[0])
    merged: List[Tuple[float, float]] = []
    for s, e in snapped:
        if not merged:
            merged.append((s, e))
        else:
            ps, pe = merged[-1]
            if s - pe < 2.0:
                merged[-1] = (ps, max(pe, e))
            else:
                merged.append((s, e))
    return merged


def stitch_spans_with_fades(
    input_mp4: Path,
    output_mp4: Path,
    spans: List[Tuple[float, float]],
    has_audio: bool = True,
) -> bool:
    """Stitch multi-span cuts with FFmpeg trim/atrim + 0.02s audio fades at cut junctions."""
    if len(spans) <= 1:
        if len(spans) == 1:
            ks, ke = spans[0]
            cmd = [
                _ffmpeg_path(), "-y", "-ss", f"{ks:.3f}", "-to", f"{ke:.3f}", "-i", str(input_mp4),
                "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18",
            ]
            if has_audio:
                cmd.extend(["-c:a", "aac", "-b:a", "192k"])
            cmd.extend(["-pix_fmt", "yuv420p", str(output_mp4)])
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
            return res.returncode == 0 and output_mp4.exists()
        return False

    parts: List[str] = []
    concat_inputs: List[str] = []
    for idx, (ks, ke) in enumerate(spans):
        seg_dur = max(0.2, ke - ks)
        parts.append(f"[0:v]trim=start={ks:.3f}:end={ke:.3f},setpts=PTS-STARTPTS[v{idx}];")
        if has_audio:
            fade_out_st = max(0.0, seg_dur - 0.025)
            parts.append(
                f"[0:a]atrim=start={ks:.3f}:end={ke:.3f},asetpts=PTS-STARTPTS,"
                f"afade=t=in:st=0:d=0.02,afade=t=out:st={fade_out_st:.3f}:d=0.02[a{idx}];"
            )
            concat_inputs.append(f"[v{idx}][a{idx}]")
        else:
            concat_inputs.append(f"[v{idx}]")

    if has_audio:
        parts.append(f"{''.join(concat_inputs)}concat=n={len(spans)}:v=1:a=1[vout][aout]")
        maps = ["-map", "[vout]", "-map", "[aout]", "-c:a", "aac", "-b:a", "192k"]
    else:
        parts.append(f"{''.join(concat_inputs)}concat=n={len(spans)}:v=1:a=0[vout]")
        maps = ["-map", "[vout]"]

    res = subprocess.run(
        [
            _ffmpeg_path(), "-y", "-i", str(input_mp4),
            "-filter_complex", "".join(parts),
            *maps,
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18",
            "-pix_fmt", "yuv420p", str(output_mp4),
        ],
        capture_output=True, text=True, timeout=180,
    )
    return res.returncode == 0 and output_mp4.exists()


def _extract_text(resp_obj: Any) -> str:
    for p in getattr(resp_obj, "parts", []):
        if hasattr(p, "content") and p.content:
            return str(p.content)
    return str(resp_obj or "")


def _parse_json_obj(raw: str) -> Optional[Dict[str, Any]]:
    m = re.search(r"\{.*\}", raw or "", re.DOTALL)
    if not m:
        return None
    try:
        obj = json.loads(m.group(0))
        return obj if isinstance(obj, dict) else None
    except Exception:
        return None


def _build_stitched_text(rel_segments: Sequence[Dict[str, Any]], spans: Sequence[Tuple[float, float]]) -> str:
    return " ".join(
        str(s.get("text", "")).strip()
        for s in rel_segments
        if any(float(s["end"]) > ks + 0.15 and float(s["start"]) < ke - 0.15 for ks, ke in spans)
    ).strip()


async def _run_blind_check(agent: AntigravityDirectModel, stitched_tx: str, timeout_s: float = 25.0) -> Dict[str, Any]:
    prompt = f"""Read ONLY this stitched transcript as a stranger who has NEVER seen the original video:

"{stitched_tx}"

Does this read as a complete, easy-to-follow story from setup to payoff with ZERO missing context or confusing pronoun/name jumps?
Respond ONLY with JSON:
{{"verdict": "COMPLETE" or "BROKEN", "reason": "1 concise sentence"}}"""
    resp = await asyncio.wait_for(agent.request(prompt), timeout=timeout_s)
    parsed = _parse_json_obj(_extract_text(resp))
    if not parsed:
        return {"verdict": "BROKEN", "reason": "Blind check returned unparseable output"}
    return {
        "verdict": str(parsed.get("verdict") or "BROKEN").strip().upper(),
        "reason": str(parsed.get("reason") or "").strip(),
    }


async def condense_clip_spans(
    segments: Sequence[Dict[str, Any]],
    clip_start_s: float,
    clip_end_s: float,
    streamer_name: str,
    reason: str = "",
) -> Optional[Dict[str, Any]]:
    """Condense a long (>85s) dialogue clip into 2-4 spans (50-85s) and verify with Blind Stranger Check."""
    clip_dur = max(1.0, float(clip_end_s) - float(clip_start_s))
    rel_segments: List[Dict[str, Any]] = []
    for s in segments:
        ss = float(s.get("start", 0.0))
        se = float(s.get("end", 0.0))
        txt = str(s.get("text", "")).strip()
        if not txt or se <= clip_start_s or ss >= clip_end_s:
            continue
        rel_segments.append({
            "start": max(0.0, ss - clip_start_s),
            "end": min(clip_dur, se - clip_start_s),
            "text": txt,
        })

    if len(rel_segments) < 6:
        return None

    numbered_tx = "\n".join(
        f"[{s['start']:06.2f} - {s['end']:06.2f}] {s['text']}" for s in rel_segments
    )
    agent = AntigravityDirectModel(model_name="antigravity:gemini-1.5-flash")

    try:
        # Pass 1: Select 2-4 chronological keep_spans totaling 50-82s
        p1_prompt = f"""You are an elite short-form editor condensing a {clip_dur:.0f}-second clip of "{streamer_name}" into a tight 50 to 82 second YouTube Short WITHOUT losing any story context.

CLIP SUMMARY: {reason[:220]}

TIMESTAMPED SEGMENTS (seconds from clip start):
{numbered_tx}

Select 2 to 4 chronological [start_sec, end_sec] spans ("keep_spans") whose TOTAL duration is 50 to 82 seconds:
1. Keep Setup (who/what/stakes) + Escalation + Final Payoff/Verdict.
2. Cut repetitive filler, stumbling, chat tangents, and unfinished trailing chatter.
3. Align spans to exact segment boundaries so no sentence or person's introduction is broken.

Respond ONLY with JSON:
{{"keep_spans": [[0.0, 20.0], [45.0, 75.0]], "cut_rationale": "What fluff was removed"}}"""

        resp1 = await asyncio.wait_for(agent.request(p1_prompt), timeout=45.0)
        plan1 = _parse_json_obj(_extract_text(resp1))
        if not plan1 or not isinstance(plan1.get("keep_spans"), list):
            return None

        spans = snap_spans_to_segments(plan1["keep_spans"], rel_segments, clip_dur)
        cond_dur = round(sum(e - s for s, e in spans), 2)
        if len(spans) < 2 or not (35.0 <= cond_dur <= CONDENSE_TARGET_MAX_S) or cond_dur >= (clip_dur - 12.0):
            return None

        stitched_tx = _build_stitched_text(rel_segments, spans)
        if not stitched_tx:
            return None

        # Pass 2: Blind Stranger Check
        blind_check = await _run_blind_check(agent, stitched_tx, timeout_s=25.0)

        # Pass 3: 1-Pass Auto-Bridge Repair if BROKEN
        if blind_check["verdict"] != "COMPLETE":
            logger.info("Blind Stranger Check flagged BROKEN (%s); running 1-pass auto-bridge repair...", blind_check["reason"])
            repair_prompt = f"""Your previous condensed cut was flagged by a blind reader as BROKEN:
ISSUE: {blind_check['reason']}
PREVIOUS SPANS: {json.dumps(spans)}

Restore ONLY the missing bridge sentence(s) from the original segments below so the story is 100% clear to a stranger while keeping total duration <= 84 seconds:
{numbered_tx}

Respond ONLY with JSON:
{{"keep_spans": [[0.0, 24.0], [45.0, 75.0]], "cut_rationale": "Updated rationale"}}"""
            resp3 = await asyncio.wait_for(agent.request(repair_prompt), timeout=30.0)
            plan3 = _parse_json_obj(_extract_text(resp3))
            if not plan3 or not isinstance(plan3.get("keep_spans"), list):
                return None

            spans = snap_spans_to_segments(plan3["keep_spans"], rel_segments, clip_dur)
            cond_dur = round(sum(e - s for s, e in spans), 2)
            if len(spans) < 2 or not (35.0 <= cond_dur <= CONDENSE_TARGET_MAX_S) or cond_dur >= (clip_dur - 10.0):
                return None
            stitched_tx = _build_stitched_text(rel_segments, spans)
            blind_check = await _run_blind_check(agent, stitched_tx, timeout_s=20.0)
            if blind_check["verdict"] != "COMPLETE":
                logger.info("Condensation still incomplete after bridge repair (%s); keeping uncut clip.", blind_check["reason"])
                return None
            plan1 = plan3

        return {
            "keep_spans": spans,
            "condensed_duration": cond_dur,
            "stitched_transcript": stitched_tx,
            "blind_check": blind_check,
            "cut_rationale": str(plan1.get("cut_rationale") or "").strip(),
        }
    except asyncio.TimeoutError:
        logger.debug("Story condensation timed out for %s; keeping continuous clip", streamer_name)
        return None
    except Exception as exc:
        logger.debug("Story condensation skipped for %s: %s", streamer_name, exc)
        return None
