"""Word-accurate cold-open hook boundaries.

The LLM returns cold-open times as MM:SS (whole seconds), which almost never line up
with real speech, so cutting on them chops words in half. This module snaps the hook
to Whisper word timestamps so it always starts on the first syllable of a word and
ends after the last word (ideally at the end of a sentence) has fully finished.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

HOOK_MIN_S = 1.2
HOOK_MAX_S = 6.0
LEAD_PAD_S = 0.10      # small breath before the first word
TAIL_PAD_S = 0.30      # Whisper word ends are often early; let the last syllable ring out
NEXT_WORD_GAP_S = 0.04  # never bleed into the next word
_SENTENCE_END = (".", "!", "?")


def _norm(token: str) -> str:
    return re.sub(r"[^a-z0-9']", "", (token or "").lower())


def collect_clip_words(segments: List[Dict[str, Any]], clip_start_s: float, clip_dur_s: float) -> List[Dict[str, Any]]:
    """Flatten Whisper words into clip-relative times, sorted by start."""
    words: List[Dict[str, Any]] = []
    for seg in segments or []:
        seg_s = float(seg.get("start", 0.0))
        seg_e = float(seg.get("end", 0.0))
        w_list = seg.get("words") or []
        if w_list:
            for w in w_list:
                txt = str(w.get("word", "")).strip()
                if not txt:
                    continue
                ws = float(w.get("start", seg_s)) - clip_start_s
                we = float(w.get("end", seg_e)) - clip_start_s
                if we <= 0.0 or ws >= clip_dur_s:
                    continue
                words.append({"text": txt, "start": max(0.0, ws), "end": min(clip_dur_s, max(we, ws + 0.05))})
        else:
            toks = str(seg.get("text", "")).split()
            if not toks:
                continue
            step = max(0.05, (seg_e - seg_s) / len(toks))
            for i, tok in enumerate(toks):
                ws = seg_s + i * step - clip_start_s
                we = ws + step
                if we <= 0.0 or ws >= clip_dur_s:
                    continue
                words.append({"text": tok, "start": max(0.0, ws), "end": min(clip_dur_s, we)})
    words.sort(key=lambda w: w["start"])
    return words


def _match_hook_text(words: List[Dict[str, Any]], hook_text: str, near_s: float, search_radius_s: float = 10.0) -> Optional[Tuple[int, int]]:
    """Find the contiguous word span best matching the LLM's verbatim hook text near near_s."""
    target = [t for t in (_norm(x) for x in (hook_text or "").split()) if t]
    if len(target) < 2 or not words:
        return None
    n = len(target)
    best: Optional[Tuple[float, int, int]] = None
    for i in range(len(words)):
        if abs(words[i]["start"] - near_s) > search_radius_s:
            continue
        for span in (n - 1, n, n + 1):
            j = i + span - 1
            if span < 2 or j >= len(words):
                continue
            cand = [_norm(w["text"]) for w in words[i : j + 1]]
            hits = sum(1 for t in target if t in cand)
            score = hits / n
            # Prefer exact first/last word alignment
            if cand and cand[0] == target[0]:
                score += 0.15
            if cand and cand[-1] == target[-1]:
                score += 0.15
            if best is None or score > best[0]:
                best = (score, i, j)
    if best and best[0] >= 0.75:
        return best[1], best[2]
    return None


def snap_hook_to_words(
    words: List[Dict[str, Any]],
    rel_start_s: float,
    rel_end_s: float,
    clip_dur_s: float,
    hook_text: Optional[str] = None,
) -> Optional[Tuple[float, float]]:
    """Return (start, end) clip-relative hook times that never cut through a word.

    Returns None when no reliable word-aligned hook can be built (caller should skip the hook).
    """
    if not words:
        return None

    span = _match_hook_text(words, hook_text or "", rel_start_s) if hook_text else None
    if span:
        i0, i1 = span
    else:
        # First word that is still being spoken at (or starts after) rel_start_s
        i0 = next((i for i, w in enumerate(words) if w["end"] > rel_start_s + 0.02), None)
        if i0 is None:
            return None
        # Last word that has started before rel_end_s (include it fully even if it overruns)
        i1 = max((i for i, w in enumerate(words) if w["start"] < rel_end_s), default=i0)
        i1 = max(i0, i1)

    # Extend forward to finish the sentence if it ends shortly after, within HOOK_MAX_S
    if not words[i1]["text"].rstrip().endswith(_SENTENCE_END):
        for k in range(i1 + 1, len(words)):
            if words[k]["end"] - words[i0]["start"] > HOOK_MAX_S:
                break
            if words[k]["start"] - words[k - 1]["end"] > 0.9:
                break  # long pause = thought ended
            i1 = k
            if words[k]["text"].rstrip().endswith(_SENTENCE_END):
                break

    # Trim from the end if over max length, but only at word boundaries
    while i1 > i0 and words[i1]["end"] - words[i0]["start"] > HOOK_MAX_S:
        i1 -= 1

    # If we still end mid-sentence (e.g. "...you literally laugh and I"), fall back to the
    # last complete sentence inside the span, as long as it stays long enough to be a hook.
    if not words[i1]["text"].rstrip().endswith(_SENTENCE_END):
        for k in range(i1 - 1, i0 - 1, -1):
            if words[k]["text"].rstrip().endswith(_SENTENCE_END) and words[k]["end"] - words[i0]["start"] >= HOOK_MIN_S:
                i1 = k
                break

    prev_end = words[i0 - 1]["end"] if i0 > 0 else 0.0
    next_start = words[i1 + 1]["start"] if i1 + 1 < len(words) else clip_dur_s

    start = max(prev_end, words[i0]["start"] - LEAD_PAD_S, 0.0)
    end = words[i1]["end"] + TAIL_PAD_S
    end = min(end, max(words[i1]["end"] + 0.06, next_start - NEXT_WORD_GAP_S), clip_dur_s)

    if end - start < HOOK_MIN_S or end - start > HOOK_MAX_S + LEAD_PAD_S + TAIL_PAD_S:
        return None
    return round(start, 3), round(end, 3)
