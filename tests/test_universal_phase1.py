"""Phase 1 Universal Multimodal Clipper Verification Suite."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src._provenance import verify_provenance
from src.services.live_clipper.buffer_manager import ActiveLiveSession
from src.services.live_clipper.content_router import (
    detect_content_mode,
    matches_mood_filter,
    should_apply_jump_cuts,
)
from src.services.live_clipper.hook_boundary import snap_hook_to_words
from src.services.live_clipper.jump_cut_editor import compute_keep_intervals
from src.services.live_clipper.moment_evaluator import _parse_candidate_moments_json
from src.services.live_clipper.single_video_clipper import (
    build_vod_windows,
    detect_video_platform,
    validate_video_url,
)
from src.services.live_clipper.story_condenser import should_condense_clip, snap_spans_to_segments
from src.workers.youtube_upload_worker import is_transcript_duplicate, parse_scheduled_datetime
from src.utils.script_virality_scorer import score_clip_script
from src.utils.upload_preflight_checklist import run_preflight


def test_content_router() -> None:
    p_silent = detect_content_mode(has_audio=False, word_count=0, visual_event_count=5)
    assert p_silent.mode == "silent"
    assert not p_silent.requires_audio
    assert not p_silent.allow_jump_cuts
    assert p_silent.ignore_pace_penalty

    p_live = detect_content_mode(has_audio=True, word_count=120, speech_ratio=0.65, visual_event_count=2)
    assert p_live.mode == "live"
    assert p_live.allow_jump_cuts
    assert p_live.jump_cut_min_silence_s >= 0.85

    p_movie_fight = detect_content_mode(has_audio=True, word_count=10, speech_ratio=0.10, visual_event_count=5)
    assert p_movie_fight.mode == "movie"
    assert not p_movie_fight.allow_jump_cuts
    assert p_movie_fight.ignore_pace_penalty

    p_music = detect_content_mode(
        has_audio=True,
        word_count=2,
        speech_ratio=0.02,
        visual_event_count=1,
        prosody_metrics={"onset_cv": 1.1, "burst_ratio": 0.15},
    )
    assert p_music.mode == "music"
    assert not p_music.allow_jump_cuts

    p_override = detect_content_mode(has_audio=True, word_count=90, explicit_mode="podcast", mood_filter="comedy")
    assert p_override.mode == "podcast"
    assert p_override.mood_filter == "comedy"

    assert matches_mood_filter("all", "action_climax")
    assert matches_mood_filter("comedy", "comedy_incongruity")
    assert not matches_mood_filter("comedy", "action_climax")

    # Jump-cuts disabled for comedy/drama/action/silent/music, enabled for standard live commentary
    assert should_apply_jump_cuts(p_live, has_audio=True, emotion_category="debate_hot_take", preserve_pauses=False)
    assert not should_apply_jump_cuts(p_live, has_audio=True, emotion_category="comedy_incongruity", preserve_pauses=False)
    assert not should_apply_jump_cuts(p_live, has_audio=True, emotion_category="sadness_pathos", preserve_pauses=False)
    assert not should_apply_jump_cuts(p_live, has_audio=True, emotion_category="debate_hot_take", preserve_pauses=True)
    assert not should_apply_jump_cuts(p_silent, has_audio=False, emotion_category="physical_comedy", preserve_pauses=False)


def test_virality_scorer_genre_awareness() -> None:
    slow_drama = score_clip_script(
        transcript="I never wanted to hurt you. Please just look at me.",
        duration_seconds=32.0,
        media_mode="movie",
        emotion_category="sadness_pathos",
        content_mode="cinematic_drama",
        topic_niche="family_drama_emotion",
    )
    assert slow_drama["breakdown"]["pace_bonus"] == 8.0, f"Expected pace exemption bonus 8.0, got {slow_drama}"

    slow_chatter = score_clip_script(
        transcript="um okay so yeah just checking the menu here",
        duration_seconds=32.0,
        media_mode="live",
        content_mode="stream_chatter",
    )
    assert slow_chatter["breakdown"]["pace_bonus"] == -6.0, f"Expected -6.0 pace penalty, got {slow_chatter}"


def test_hook_snaps_to_word_boundaries() -> None:
    # "I can't believe he actually did that. Anyway moving on"
    words = [
        {"text": "I", "start": 10.30, "end": 10.45},
        {"text": "can't", "start": 10.45, "end": 10.80},
        {"text": "believe", "start": 10.80, "end": 11.25},
        {"text": "he", "start": 11.25, "end": 11.40},
        {"text": "actually", "start": 11.40, "end": 11.95},
        {"text": "did", "start": 11.95, "end": 12.20},
        {"text": "that.", "start": 12.20, "end": 12.70},
        {"text": "Anyway", "start": 13.40, "end": 13.90},
        {"text": "moving", "start": 13.90, "end": 14.20},
        {"text": "on.", "start": 14.20, "end": 14.50},
    ]
    # LLM said 00:10-00:12 (whole seconds) -> raw cut would chop "that." mid-word
    s, e = snap_hook_to_words(words, 10.0, 12.0, 60.0)
    assert 10.15 <= s <= 10.30, s
    assert e >= 12.70, f"hook must finish the word 'that.' (ends 12.70), got end={e}"
    assert e < 13.40, f"hook must not bleed into next word 'Anyway', got end={e}"

    # LLM start lands mid-word (11.6 inside 'actually') -> must back up to the word's start
    s2, e2 = snap_hook_to_words(words, 11.6, 12.3, 60.0)
    assert s2 <= 11.40, f"hook must not start mid-word, got start={s2}"
    assert e2 >= 12.70

    # Verbatim text alignment overrides inaccurate LLM timestamps
    s3, e3 = snap_hook_to_words(words, 9.0, 10.0, 60.0, hook_text="I can't believe he actually did that.")
    assert s3 <= 10.30 and e3 >= 12.70, (s3, e3)


def test_json_repair_recovers_malformed_moments() -> None:
    # 1. Trailing comma + curly quotes
    curly_raw = '[{"hook_title": "Test \u201cQuote\u201d \ud83d\ude2d", "virality_score": 82,},]'
    res1 = _parse_candidate_moments_json(curly_raw)
    assert len(res1) == 1 and res1[0]["virality_score"] == 82, f"Curly/trailing-comma repair failed: {res1}"

    # 2. Stray unescaped double quotes inside a string value (Expecting ',' delimiter)
    broken_inner = '''[
      {
        "hook_title": "Good Clip 1 😭",
        "virality_score": 85,
        "reason": "He said "no way" and everyone laughed"
      },
      {
        "hook_title": "Good Clip 2 😭",
        "virality_score": 80,
        "reason": "Clean second clip"
      }
    ]'''
    res2 = _parse_candidate_moments_json(broken_inner)
    assert len(res2) == 2, f"Expected both moments recovered, got: {res2}"

    # 3. Completely invalid non-JSON text returns [] cleanly
    assert _parse_candidate_moments_json("Sorry, I cannot process that.") == []


def test_story_condenser_gating_and_snapping() -> None:
    assert should_condense_clip(142.0, has_audio=True, media_mode="live", emotion_category="shock_outrage", segment_count=20)
    assert not should_condense_clip(62.0, has_audio=True, media_mode="live", emotion_category="shock_outrage", segment_count=15)
    assert not should_condense_clip(142.0, has_audio=True, media_mode="movie", emotion_category="action_climax", segment_count=20)
    assert not should_condense_clip(142.0, has_audio=False, media_mode="silent", emotion_category="physical_comedy", segment_count=0)

    segs = [
        {"start": 0.0, "end": 10.0, "text": "Setup sentence one."},
        {"start": 10.5, "end": 22.0, "text": "Setup sentence two."},
        {"start": 25.0, "end": 48.0, "text": "Rambling filler."},
        {"start": 50.0, "end": 65.0, "text": "Strong closing payoff."},
    ]
    spans = snap_spans_to_segments([[0.5, 21.5], [50.2, 64.5]], segs, 70.0)
    assert len(spans) == 2, f"Expected 2 snapped spans, got {spans}"
    assert spans[0][0] == 0.0 and spans[0][1] <= 22.2
    assert spans[1][0] >= 48.0 and spans[1][1] <= 65.2


def test_jump_cut_pause_preservation() -> None:
    sr = 16000
    # 12s tone -> 0.6s pause (MUST be preserved) -> 10s tone -> 2.5s dead air (MUST be cut) -> 12s tone
    def tone(sec: float) -> np.ndarray:
        t = np.linspace(0, sec, int(sr * sec), endpoint=False)
        return (0.4 * np.sin(2 * np.pi * 220.0 * t) * 32767).astype(np.int16)

    def silence(sec: float) -> np.ndarray:
        return np.zeros(int(sr * sec), dtype=np.int16)

    audio = np.concatenate([tone(12.0), silence(0.6), tone(10.0), silence(2.5), tone(12.0)])
    total_dur = len(audio) / sr

    with tempfile.TemporaryDirectory() as tmpdir:
        wav_path = Path(tmpdir) / "beats.wav"
        with wave.open(str(wav_path), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            wf.writeframes(audio.tobytes())

        kept = compute_keep_intervals(wav_path, total_dur, min_silence_s=0.45, preserve_beats=True)
        # Should produce 2 intervals: [0..~22.7] (preserving the 0.6s beat) and [~25.0..total_dur]
        assert len(kept) == 2, f"Expected 2 kept intervals (0.6s pause kept, 2.5s gap cut), got {kept}"
        assert kept[0][1] > 21.5, f"0.6s pause was wrongly cut: {kept}"


def test_preflight_silent_vs_broken_live() -> None:
    ffmpeg_bin = ROOT / ".venv" / "bin" / "ffmpeg"
    ffmpeg_cmd = str(ffmpeg_bin) if ffmpeg_bin.exists() else "ffmpeg"

    with tempfile.TemporaryDirectory() as tmpdir:
        silent_mp4 = Path(tmpdir) / "silent_35s.mp4"
        thumb_jpg = Path(tmpdir) / "thumb.jpg"
        thumb_jpg.write_bytes(b"\xff\xd8\xff\xe0dummyjpg")

        subprocess.run(
            [
                ffmpeg_cmd, "-y",
                "-f", "lavfi", "-i", "color=c=black:s=640x360:r=15:d=35",
                "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                str(silent_mp4),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        desc = (
            "🎮 Streamer: ClassicSilentCinema\n"
            "📺 Watch live: https://example.com\n"
            "Copyright Disclaimer Under Section 107 of the Copyright Act 1976 #Shorts"
        )
        base_clip = {
            "title": "Nobody Expected This Silent Gag 😭 #Shorts",
            "text": "",
            "workflow_meta": {
                "streamer": "classicsilentcinema",
                "media_mode": "silent",
                "emotion_category": "physical_comedy",
            },
        }
        os.environ["APPROVED_STREAMERS"] = "classicsilentcinema"
        ok_silent, res_silent = run_preflight(base_clip, desc, thumb_jpg, silent_mp4)
        assert ok_silent, f"Intentional silent clip should pass preflight, got: {res_silent}"

        live_clip = {
            "title": "Broken Live Clip 😭 #Shorts",
            "text": "",
            "workflow_meta": {
                "streamer": "classicsilentcinema",
                "media_mode": "live",
            },
        }
        ok_live, res_live = run_preflight(live_clip, desc, thumb_jpg, silent_mp4)
        assert not ok_live, f"Broken zero-audio live clip must fail preflight, got: {res_live}"


def test_single_video_clipper_helpers() -> None:
    s_live = ActiveLiveSession(
        streamer_id="s1", streamer_name="Live", platform="youtube",
        stream_url="https://youtube.com/@test/live", task_id="t1", buffer_dir=Path("/tmp"),
    )
    assert s_live.is_vod is False
    s_vod = ActiveLiveSession(
        streamer_id="v1", streamer_name="VOD", platform="youtube",
        stream_url="https://youtube.com/watch?v=abc", task_id="t2", buffer_dir=Path("/tmp"), is_vod=True,
    )
    assert s_vod.is_vod is True

    assert validate_video_url("  https://www.youtube.com/watch?v=vHDZR9dYWTA  ") == "https://www.youtube.com/watch?v=vHDZR9dYWTA"
    for bad in ("", "not-a-url", "ftp://example.com/a.mp4"):
        try:
            validate_video_url(bad)
            raise AssertionError(f"Expected ValueError for {bad!r}")
        except ValueError:
            pass

    assert detect_video_platform("https://www.youtube.com/watch?v=123") == "youtube"
    assert detect_video_platform("https://youtu.be/123") == "youtube"
    assert detect_video_platform("https://www.twitch.tv/videos/123") == "twitch"
    assert detect_video_platform("https://kick.com/xqc/videos/123") == "kick"
    assert detect_video_platform("https://example.com/video.mp4") == "web"

    short_chunks = [Path(f"chunk_{i:04d}.mp4") for i in range(3)]
    w_short = build_vod_windows(short_chunks)
    assert len(w_short) == 1 and len(w_short[0]) == 3

    long_chunks = [Path(f"chunk_{i:04d}.mp4") for i in range(16)]
    w_long = build_vod_windows(long_chunks)
    assert len(w_long) == 3, f"Expected 3 overlapping windows for 16 chunks, got {len(w_long)}"
    assert len(w_long[0]) == 8 and len(w_long[1]) == 8 and len(w_long[2]) == 2


def test_upload_worker_dedup_and_schedule_parsing() -> None:
    uncut_tx = (
        "A brutal beat down all caught on camera right here tonight showing teenagers jumping a woman "
        "on her front porch in Pennsylvania led by a 35 year old woman Shakwana Martin facing "
        "aggravated assault terroristic threats robbery and corruption of minors while judges keep letting them go."
    )
    condensed_tx = (
        "A brutal beat down caught on camera in Pennsylvania where teenagers jumped a woman on her front porch "
        "led by Shakwana Martin facing aggravated assault terroristic threats and corruption of minors."
    )
    unrelated_tx = (
        "Today we are reviewing the new GPU benchmarks and comparing frame rates across three different monitors "
        "during a quiet hardware teardown stream."
    )
    assert is_transcript_duplicate(condensed_tx, [uncut_tx]) is True
    assert is_transcript_duplicate(unrelated_tx, [uncut_tx]) is False

    dt1 = parse_scheduled_datetime("2026-12-09 16:00 IST (05:30 EST)")
    dt2 = parse_scheduled_datetime("2026-12-09T10:30:00+00:00")
    assert dt1 is not None and dt1.hour == 5 and dt1.minute == 30 and dt1.day == 9
    assert dt2 is not None and dt2.hour == 5 and dt2.minute == 30 and dt2.day == 9


def main() -> None:
    verify_provenance()
    test_content_router()
    test_virality_scorer_genre_awareness()
    test_hook_snaps_to_word_boundaries()
    test_json_repair_recovers_malformed_moments()
    test_story_condenser_gating_and_snapping()
    test_jump_cut_pause_preservation()
    test_preflight_silent_vs_broken_live()
    test_single_video_clipper_helpers()
    test_upload_worker_dedup_and_schedule_parsing()
    print("ALL PHASE 1 TESTS PASSED")


if __name__ == "__main__":
    main()
