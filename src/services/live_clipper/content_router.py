"""Universal Content Mode Auto-Router, Pause-Protection, & Mood Filtering."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

VALID_MODES = ("auto", "live", "podcast", "movie", "silent", "music")
VALID_MOOD_FILTERS = ("all", "comedy", "action", "drama", "reaction")

PAUSE_SENSITIVE_EMOTIONS = {
    "comedy_incongruity",
    "physical_comedy",
    "sadness_pathos",
    "tension_confrontation",
    "action_climax",
    "music_performance",
}

PACE_EXEMPT_EMOTIONS = {
    "action_climax",
    "physical_comedy",
    "sadness_pathos",
    "tension_confrontation",
    "music_performance",
}

MOOD_TO_EMOTIONS: Dict[str, set[str]] = {
    "comedy": {"comedy_incongruity", "physical_comedy"},
    "action": {"action_climax", "shock_outrage"},
    "drama": {"sadness_pathos", "tension_confrontation", "wholesome_inspiration"},
    "reaction": {"shock_outrage", "debate_hot_take", "comedy_incongruity"},
}


@dataclass
class ContentProfile:
    """Resolved per-window routing profile controlling gating, scoring, and editing."""

    mode: str
    requires_audio: bool
    requires_transcript: bool
    allow_jump_cuts: bool
    jump_cut_min_silence_s: float
    ignore_pace_penalty: bool
    allow_gameplay: bool
    mood_filter: str


def _build_profile(mode: str, mood_filter: str, allow_gameplay_env: bool) -> ContentProfile:
    if mode == "silent":
        return ContentProfile(
            mode="silent",
            requires_audio=False,
            requires_transcript=False,
            allow_jump_cuts=False,
            jump_cut_min_silence_s=0.0,
            ignore_pace_penalty=True,
            allow_gameplay=True,
            mood_filter=mood_filter,
        )
    if mode == "movie":
        return ContentProfile(
            mode="movie",
            requires_audio=False,
            requires_transcript=False,
            allow_jump_cuts=False,
            jump_cut_min_silence_s=0.0,
            ignore_pace_penalty=True,
            allow_gameplay=True,
            mood_filter=mood_filter,
        )
    if mode == "music":
        return ContentProfile(
            mode="music",
            requires_audio=True,
            requires_transcript=False,
            allow_jump_cuts=False,
            jump_cut_min_silence_s=0.0,
            ignore_pace_penalty=True,
            allow_gameplay=True,
            mood_filter=mood_filter,
        )
    if mode == "podcast":
        return ContentProfile(
            mode="podcast",
            requires_audio=True,
            requires_transcript=True,
            allow_jump_cuts=True,
            jump_cut_min_silence_s=0.85,
            ignore_pace_penalty=False,
            allow_gameplay=allow_gameplay_env,
            mood_filter=mood_filter,
        )
    return ContentProfile(
        mode="live",
        requires_audio=True,
        requires_transcript=False,
        allow_jump_cuts=True,
        jump_cut_min_silence_s=0.85,
        ignore_pace_penalty=False,
        allow_gameplay=allow_gameplay_env,
        mood_filter=mood_filter,
    )


def detect_content_mode(
    has_audio: bool,
    word_count: int = 0,
    duration_s: float = 60.0,
    speech_ratio: Optional[float] = None,
    visual_event_count: int = 0,
    prosody_metrics: Optional[Dict[str, Any]] = None,
    visual_frame_states: Optional[List[str]] = None,
    explicit_mode: Optional[str] = None,
    mood_filter: Optional[str] = None,
) -> ContentProfile:
    """Resolve the ContentProfile for a video/stream window using modality signals or explicit overrides."""
    raw_mode = (explicit_mode or os.environ.get("CLIPPER_CONTENT_MODE") or "auto").strip().lower()
    if raw_mode not in VALID_MODES:
        raw_mode = "auto"

    raw_mood = (mood_filter or os.environ.get("CLIPPER_MOOD_FILTER") or "all").strip().lower()
    if raw_mood not in VALID_MOOD_FILTERS:
        raw_mood = "all"

    allow_gameplay_env = os.environ.get("CLIPPER_ALLOW_GAMEPLAY", "").strip().lower() in ("1", "true", "yes")

    if raw_mode != "auto":
        return _build_profile(raw_mode, raw_mood, allow_gameplay_env)

    states = [s.strip().lower() for s in (visual_frame_states or []) if s]
    pros = prosody_metrics or {}
    onset_cv = float(pros.get("onset_cv", 0.0) or 0.0)
    burst_ratio = float(pros.get("burst_ratio", 0.0) or 0.0)

    if not has_audio:
        resolved = "silent"
    elif sum(1 for s in states if s == "music_performance") >= 2:
        resolved = "music"
    elif sum(1 for s in states if s == "movie_or_cinema") >= 2:
        resolved = "movie"
    elif word_count < 8 and (speech_ratio is not None and speech_ratio < 0.08):
        if (onset_cv >= 0.85 or burst_ratio >= 0.12) and visual_event_count < 3:
            resolved = "music"
        else:
            resolved = "silent"
    elif word_count < 25 and (speech_ratio is None or speech_ratio < 0.22) and visual_event_count >= 3:
        resolved = "movie"
    else:
        resolved = "live"

    return _build_profile(resolved, raw_mood, allow_gameplay_env)


def should_apply_jump_cuts(
    profile: ContentProfile,
    has_audio: bool,
    emotion_category: Optional[str] = None,
    preserve_pauses: bool = False,
) -> bool:
    """Return True only when jump-cutting silence will not damage comedic, dramatic, or action pacing."""
    if not has_audio or not profile.allow_jump_cuts or preserve_pauses:
        return False
    if (emotion_category or "").strip().lower() in PAUSE_SENSITIVE_EMOTIONS:
        return False
    return True


def matches_mood_filter(mood_filter: str, emotion_category: Optional[str]) -> bool:
    """Return True when the detected emotion matches the active user mood filter."""
    mf = (mood_filter or "all").strip().lower()
    if mf == "all" or not emotion_category:
        return True
    return emotion_category.strip().lower() in MOOD_TO_EMOTIONS.get(mf, set())
