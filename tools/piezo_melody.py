"""Whirlpool WINDY Passive Piezo Melody Toolkit (stdlib-only).

Compiles readable score files (.melody / JSON), RTTTL strings, Standard MIDI
files (.mid), or existing firmware YAML MelodyNote[] arrays into piezo-balanced
ESP32 LEDC C++17 tables, validates acoustic/timing constraints, and renders
raw or piezo-bezel-modeled WAV previews for PC auditioning before flashing.

Target hardware: Whirlpool FFB 8248 BV IL passive SMD piezo (~4 kHz resonance)
driven by ESP32 LEDC on GPIO13 through 150 Ohm -> UI NPN base.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
import json
import math
from pathlib import Path
import re
import struct
import sys
from typing import Iterable, Sequence
import wave


# ---------------------------------------------------------------------------
# Data models & music theory helpers
# ---------------------------------------------------------------------------

NOTE_SEMITONES = {
    "C": 0,
    "D": 2,
    "E": 4,
    "F": 5,
    "G": 7,
    "A": 9,
    "B": 11,
}

PITCH_NAMES_SHARP = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
PITCH_NAMES_FLAT = ("C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B")

NOTE_TOKEN_RE = re.compile(
    r"^(?P<head>R|REST|[A-Ga-g][#b]?-?\d)"
    r"(?::(?P<dur>\d+)(?P<dots>\.{0,2})(?P<tuplet>t)?)?"
    r"(?:@(?P<ms>\d+)ms)?"
    r"(?P<mods>(?:,[a-z]+=\d+|!|_|~)*)$"
)

# Whirlpool SMD passive piezo (~3.5-4.2 kHz resonance) hardware sweet spot
SWEET_SPOT_MIN_HZ = 1800
SWEET_SPOT_MAX_HZ = 4500
USABLE_MIN_HZ = 1000
USABLE_MAX_HZ = 4800
HARD_MIN_HZ = 500
HARD_MAX_HZ = 6000


@dataclass(frozen=True)
class MelodyNote:
    freq_hz: int
    dur_ms: int
    gap_ms: int
    duty_pct: int
    label: str = ""
    bar: int = 0

    @property
    def slot_ms(self) -> int:
        return self.dur_ms + self.gap_ms


@dataclass
class LintMessage:
    level: str  # "ERROR" | "WARN" | "INFO"
    message: str


@dataclass
class Melody:
    name: str
    bpm: float
    notes: list[MelodyNote]
    time_sig: tuple[int, int] = (4, 4)
    key_hint: str = ""
    bar_boundaries: list[int] = field(default_factory=list)

    @property
    def total_ms(self) -> int:
        return sum(n.slot_ms for n in self.notes)

    @property
    def sounded_notes(self) -> list[MelodyNote]:
        return [n for n in self.notes if n.freq_hz > 0 and n.duty_pct > 0]

    @property
    def freq_range(self) -> tuple[int, int]:
        freqs = [n.freq_hz for n in self.sounded_notes]
        return (min(freqs), max(freqs)) if freqs else (0, 0)

    @property
    def octave_span(self) -> float:
        lo, hi = self.freq_range
        if lo <= 0 or hi <= 0:
            return 0.0
        return math.log2(hi / lo)


def midi_to_hz(midi_note: int) -> int:
    return int(round(440.0 * (2.0 ** ((midi_note - 69) / 12.0))))


def hz_to_midi(freq_hz: int) -> int:
    if freq_hz <= 0:
        return -1
    return int(round(69.0 + 12.0 * math.log2(freq_hz / 440.0)))


def midi_to_name(midi_note: int, prefer_flats: bool = True) -> str:
    names = PITCH_NAMES_FLAT if prefer_flats else PITCH_NAMES_SHARP
    return f"{names[midi_note % 12]}{(midi_note // 12) - 1}"


def parse_pitch_to_midi(token: str) -> int:
    m = re.fullmatch(r"([A-Ga-g])([#b]?)(-?\d)", token.strip())
    if not m:
        raise ValueError(f"Invalid pitch token: {token!r}")
    letter, acc, oct_s = m.groups()
    semitone = NOTE_SEMITONES[letter.upper()]
    if acc == "#":
        semitone += 1
    elif acc == "b":
        semitone -= 1
    octave = int(oct_s)
    return (octave + 1) * 12 + semitone


def piezo_balanced_duty(freq_hz: int, profile: str = "piezo_balanced") -> int:
    """Return 0-50% LEDC duty leveled for a ~4 kHz SMD passive piezo bezel."""
    if freq_hz <= 0:
        return 0
    if profile == "flat_50":
        return 50
    if profile == "soft_music_box":
        if freq_hz <= 2600:
            return 25
        if freq_hz <= 3250:
            return 22
        if freq_hz <= 3800:
            return 20
        return 16
    if profile != "piezo_balanced":
        raise ValueError(f"Unknown duty profile: {profile!r}")
    if freq_hz <= 2600:
        return 50
    if freq_hz <= 2950:
        return 45
    if freq_hz <= 3250:
        return 38
    if freq_hz <= 3650:
        return 35
    if freq_hz <= 3950:
        return 30
    return 25


def default_gap_for_slot(slot_ms: int, base_gap_ms: int, articulation: str = "staccato") -> int:
    """Compute a clean silence gap subtracted from slot_ms without breaking grid timing."""
    if slot_ms <= 0:
        return 0
    if articulation == "legato":
        desired = min(15, base_gap_ms)
    elif articulation == "normal":
        desired = min(25, base_gap_ms)
    elif articulation == "staccato":
        desired = base_gap_ms
    else:
        raise ValueError(f"Unknown articulation: {articulation!r}")
    if slot_ms <= 40:
        return max(0, min(desired, slot_ms // 4))
    # Keep fast 1/32 or 1/16 ornaments articulate without swallowing the tone
    if slot_ms < 100:
        return min(desired, 20, max(12, slot_ms // 3))
    if slot_ms < 180:
        return min(desired, 24, max(15, slot_ms // 4))
    return min(desired, max(15, slot_ms - 25))


def sanitize_cpp_ident(name: str) -> str:
    parts = re.findall(r"[A-Za-z0-9]+", name)
    if not parts:
        return "kMelody"
    camel = "".join(p[:1].upper() + p[1:] for p in parts)
    if camel[0].isdigit():
        camel = "M" + camel
    return "k" + camel


# ---------------------------------------------------------------------------
# Transposition helper
# ---------------------------------------------------------------------------

def choose_best_transpose(
    midi_notes: Sequence[int],
    *,
    allow_any_key: bool = False,
) -> int:
    """Find semitone shift placing the melody squarely inside the piezo sweet spot."""
    pitches = [m for m in midi_notes if m >= 0]
    if not pitches:
        return 0
    candidates = range(-36, 49) if allow_any_key else range(-36, 49, 12)
    best_shift = 0
    best_score = float("inf")
    target_center_log = math.log2(2900.0)
    for shift in candidates:
        freqs = [midi_to_hz(m + shift) for m in pitches]
        lo, hi = min(freqs), max(freqs)
        penalty = 0.0
        for f in freqs:
            if f < HARD_MIN_HZ:
                penalty += 250.0 + (HARD_MIN_HZ - f) * 0.25
            elif f < USABLE_MIN_HZ:
                penalty += 50.0 + (USABLE_MIN_HZ - f) * 0.05
            elif f < SWEET_SPOT_MIN_HZ:
                penalty += 3.0 + (SWEET_SPOT_MIN_HZ - f) * 0.004
            if f > HARD_MAX_HZ:
                penalty += 300.0 + (f - HARD_MAX_HZ) * 0.25
            elif f > USABLE_MAX_HZ:
                penalty += 120.0 + (f - USABLE_MAX_HZ) * 0.15
            elif f > SWEET_SPOT_MAX_HZ:
                penalty += 45.0 + (f - SWEET_SPOT_MAX_HZ) * 0.05
        center_log = 0.5 * (math.log2(lo) + math.log2(hi))
        penalty += abs(center_log - target_center_log) * 10.0
        # Slight preference for smaller shifts on ties
        penalty += abs(shift) * 0.02
        if penalty < best_score:
            best_score = penalty
            best_shift = shift
    return best_shift


# ---------------------------------------------------------------------------
# 1. Compact Score DSL (.melody text or JSON)
# ---------------------------------------------------------------------------

def _expand_repeats(text: str) -> str:
    """Expand `( tokens )xN` repeat groups (supports non-nested or nested repeats)."""
    pattern = re.compile(r"\(([^()]+)\)\s*[xX]\s*(\d+)")
    prev = None
    cur = text
    while prev != cur:
        prev = cur
        cur = pattern.sub(lambda m: " ".join([m.group(1).strip()] * int(m.group(2))), cur)
    return cur


def _parse_time_sig(value: str | Sequence[int]) -> tuple[int, int]:
    if isinstance(value, (list, tuple)) and len(value) == 2:
        return (int(value[0]), int(value[1]))
    s = str(value).strip()
    num_s, den_s = s.split("/", 1)
    return (int(num_s), int(den_s))


def parse_score_text(
    raw_text: str,
    *,
    name_override: str | None = None,
    bpm_override: float | None = None,
    transpose: int = 0,
    auto_transpose: bool = False,
    allow_any_key: bool = False,
    duty_profile: str | None = None,
) -> Melody:
    """Parse a `.melody` text score (key: value headers + token stream) or JSON spec."""
    stripped = raw_text.lstrip()
    if stripped.startswith("{"):
        spec = json.loads(raw_text)
        return parse_score_dict(
            spec,
            name_override=name_override,
            bpm_override=bpm_override,
            transpose=transpose,
            auto_transpose=auto_transpose,
            allow_any_key=allow_any_key,
            duty_profile=duty_profile,
        )

    headers: dict[str, str] = {}
    body_lines: list[str] = []
    in_body = False
    for raw_line in raw_text.splitlines():
        # Strip comments only at start-of-line or after whitespace so sharps like F#7/G#6 stay intact
        line = re.split(r"(?:^|\s)#", raw_line, maxsplit=1)[0].strip()
        if not line:
            continue
        if not in_body and re.match(r"^[A-Za-z_][A-Za-z0-9_]*\s*:", line):
            key, val = line.split(":", 1)
            k = key.strip().lower()
            if k in {
                "name",
                "bpm",
                "time_sig",
                "key",
                "default_dur",
                "default_gap_ms",
                "articulation",
                "duty_profile",
                "transpose",
                "auto_transpose",
            }:
                headers[k] = val.strip()
                continue
        in_body = True
        body_lines.append(line)

    spec = {
        "name": headers.get("name", "Untitled Melody"),
        "bpm": float(headers.get("bpm", "120")),
        "time_sig": headers.get("time_sig", "4/4"),
        "key": headers.get("key", ""),
        "default_dur": int(headers.get("default_dur", "8")),
        "default_gap_ms": int(headers.get("default_gap_ms", "30")),
        "articulation": headers.get("articulation", "staccato"),
        "duty_profile": headers.get("duty_profile", "piezo_balanced"),
        "transpose": int(headers.get("transpose", "0")),
        "auto_transpose": headers.get("auto_transpose", "false").lower() in ("1", "true", "yes"),
        "score": " ".join(body_lines),
    }
    return parse_score_dict(
        spec,
        name_override=name_override,
        bpm_override=bpm_override,
        transpose=transpose,
        auto_transpose=auto_transpose,
        allow_any_key=allow_any_key,
        duty_profile=duty_profile,
    )


def parse_score_dict(
    spec: dict,
    *,
    name_override: str | None = None,
    bpm_override: float | None = None,
    transpose: int = 0,
    auto_transpose: bool = False,
    allow_any_key: bool = False,
    duty_profile: str | None = None,
) -> Melody:
    name = name_override or str(spec.get("name", "Untitled Melody"))
    bpm = float(bpm_override if bpm_override is not None else spec.get("bpm", 120.0))
    if bpm <= 0:
        raise ValueError(f"BPM must be positive, got {bpm}")
    time_sig = _parse_time_sig(spec.get("time_sig", "4/4"))
    key_hint = str(spec.get("key", ""))
    default_dur = int(spec.get("default_dur", 8))
    default_gap_ms = int(spec.get("default_gap_ms", 30))
    articulation = str(spec.get("articulation", "staccato")).lower()
    profile = duty_profile or str(spec.get("duty_profile", "piezo_balanced")).lower()
    base_transpose = int(spec.get("transpose", 0)) + transpose
    do_auto_transpose = bool(spec.get("auto_transpose", False)) or auto_transpose

    # Support explicit tuple list or compact score string
    if "notes" in spec and isinstance(spec["notes"], list):
        raw_notes = []
        for idx, item in enumerate(spec["notes"]):
            if isinstance(item, dict):
                f = int(item.get("freq_hz", 0))
                d = int(item["dur_ms"])
                g = int(item.get("gap_ms", 0))
                u = int(item.get("duty_pct", piezo_balanced_duty(f, profile) if f > 0 else 0))
                lbl = str(item.get("label", midi_to_name(hz_to_midi(f)) if f > 0 else "REST"))
            else:
                f, d, g, u = (int(x) for x in item)
                lbl = midi_to_name(hz_to_midi(f)) if f > 0 else "REST"
            raw_notes.append(MelodyNote(f, d, g, u, label=lbl, bar=0))
        return Melody(name=name, bpm=bpm, notes=raw_notes, time_sig=time_sig, key_hint=key_hint)

    score_str = str(spec.get("score", "")).strip()
    if not score_str:
        raise ValueError("Score contains no notes")

    expanded = _expand_repeats(score_str)
    # Pad barlines so `C7:8|Eb7:8` and `C7:8 | Eb7:8` both split cleanly
    expanded = expanded.replace("|", " | ")
    tokens = [tok for tok in expanded.split() if tok]

    # First pass: parse tokens into symbolic events so auto_transpose & ties work cleanly
    quarter_ms = 60000.0 / bpm
    symbolic: list[dict] = []
    bar_idx = 1
    saw_barline = False

    for tok in tokens:
        if tok == "|":
            saw_barline = True
            if symbolic and symbolic[-1]["kind"] != "bar":
                symbolic.append({"kind": "bar"})
                bar_idx += 1
            continue
        m = NOTE_TOKEN_RE.match(tok)
        if not m:
            raise ValueError(f"Unrecognized score token: {tok!r}")
        head = m.group("head")
        is_rest = head.upper() in ("R", "REST")
        midi = -1 if is_rest else parse_pitch_to_midi(head)

        if m.group("ms") is not None:
            exact_ms = float(int(m.group("ms")))
        else:
            denom = int(m.group("dur")) if m.group("dur") else default_dur
            if denom <= 0:
                raise ValueError(f"Invalid note duration denominator in {tok!r}")
            exact_ms = quarter_ms * (4.0 / denom)
            dots = m.group("dots") or ""
            if dots == ".":
                exact_ms *= 1.5
            elif dots == "..":
                exact_ms *= 1.75
            if m.group("tuplet") == "t":
                exact_ms *= (2.0 / 3.0)

        mods = m.group("mods") or ""
        gap_override = None
        duty_override = None
        tok_artic = articulation
        tie_next = "~" in mods
        if "!" in mods:
            tok_artic = "staccato"
        elif "_" in mods:
            tok_artic = "legato"
        for kv in re.finditer(r",([a-z]+)=(\d+)", mods):
            k, v = kv.group(1), int(kv.group(2))
            if k in ("g", "gap"):
                gap_override = v
            elif k in ("d", "duty"):
                duty_override = v
            else:
                raise ValueError(f"Unknown token modifier {k!r} in {tok!r}")

        symbolic.append(
            {
                "kind": "event",
                "midi": midi,
                "exact_ms": exact_ms,
                "gap_override": gap_override,
                "duty_override": duty_override,
                "artic": tok_artic,
                "tie_next": tie_next,
                "bar": bar_idx,
            }
        )

    # Resolve ties across consecutive same-pitch events
    merged: list[dict] = []
    for ev in symbolic:
        if ev["kind"] == "bar":
            merged.append(ev)
            continue
        if (
            merged
            and merged[-1]["kind"] == "event"
            and merged[-1]["tie_next"]
            and merged[-1]["midi"] == ev["midi"]
        ):
            merged[-1]["exact_ms"] += ev["exact_ms"]
            merged[-1]["tie_next"] = ev["tie_next"]
            if ev["gap_override"] is not None:
                merged[-1]["gap_override"] = ev["gap_override"]
            if ev["duty_override"] is not None:
                merged[-1]["duty_override"] = ev["duty_override"]
        else:
            merged.append(ev)

    # Apply manual + optional auto transposition
    pitch_list = [ev["midi"] + base_transpose for ev in merged if ev["kind"] == "event" and ev["midi"] >= 0]
    auto_shift = choose_best_transpose(pitch_list, allow_any_key=allow_any_key) if do_auto_transpose else 0
    total_shift = base_transpose + auto_shift

    # Second pass: quantize cumulative grid timestamps to exact integer ms (zero drift!)
    notes: list[MelodyNote] = []
    bar_boundaries: list[int] = []
    cum_exact_ms = 0.0
    cum_quant_ms = 0
    prefer_flats = "b" in key_hint or "minor" in key_hint.lower() or "m" in key_hint

    for ev in merged:
        if ev["kind"] == "bar":
            if notes and (not bar_boundaries or bar_boundaries[-1] != len(notes)):
                bar_boundaries.append(len(notes))
            continue
        cum_exact_ms += ev["exact_ms"]
        next_quant_ms = int(round(cum_exact_ms))
        slot_ms = max(1, next_quant_ms - cum_quant_ms)
        cum_quant_ms = next_quant_ms

        if ev["midi"] < 0:
            notes.append(MelodyNote(0, slot_ms, 0, 0, label="REST", bar=ev["bar"]))
        else:
            shifted_midi = ev["midi"] + total_shift
            freq = midi_to_hz(shifted_midi)
            if ev["gap_override"] is not None:
                gap_ms = min(ev["gap_override"], max(0, slot_ms - 10))
            else:
                gap_ms = default_gap_for_slot(slot_ms, default_gap_ms, ev["artic"])
            dur_ms = max(1, slot_ms - gap_ms)
            duty = (
                ev["duty_override"]
                if ev["duty_override"] is not None
                else piezo_balanced_duty(freq, profile)
            )
            notes.append(
                MelodyNote(
                    freq_hz=freq,
                    dur_ms=dur_ms,
                    gap_ms=gap_ms,
                    duty_pct=duty,
                    label=midi_to_name(shifted_midi, prefer_flats=prefer_flats),
                    bar=ev["bar"],
                )
            )

    if saw_barline and notes and (not bar_boundaries or bar_boundaries[-1] != len(notes)):
        bar_boundaries.append(len(notes))

    return Melody(
        name=name,
        bpm=bpm,
        notes=notes,
        time_sig=time_sig,
        key_hint=key_hint,
        bar_boundaries=bar_boundaries if saw_barline else [],
    )


# ---------------------------------------------------------------------------
# 2. RTTTL Importer
# ---------------------------------------------------------------------------

def parse_rtttl(
    rtttl: str,
    *,
    transpose: int = 0,
    auto_transpose: bool = True,
    allow_any_key: bool = False,
    default_gap_ms: int = 30,
    duty_profile: str = "piezo_balanced",
) -> Melody:
    """Parse standard RTTTL (`Name:d=4,o=6,b=120:8c,8d#,p...`) into a Melody."""
    parts = rtttl.strip().split(":")
    if len(parts) != 3:
        raise ValueError("RTTTL must have 3 colon-separated sections: Name:defaults:notes")
    name, defaults_s, notes_s = (p.strip() for p in parts)
    default_dur = 4
    default_oct = 6
    bpm = 120.0
    for item in defaults_s.split(","):
        item = item.strip()
        if not item:
            continue
        k, v = item.split("=", 1)
        k = k.strip().lower()
        v = v.strip()
        if k == "d":
            default_dur = int(v)
        elif k == "o":
            default_oct = int(v)
        elif k == "b":
            bpm = float(v)

    dsl_tokens: list[str] = []
    for raw_tok in notes_s.split(","):
        tok = raw_tok.strip().lower()
        if not tok:
            continue
        m = re.fullmatch(r"(\d+)?([a-gp])(#?)(\.?)(\d?)(\.?)", tok)
        if not m:
            raise ValueError(f"Invalid RTTTL note token: {raw_tok!r}")
        dur_s, pitch, sharp, dot1, oct_s, dot2 = m.groups()
        dur = int(dur_s) if dur_s else default_dur
        dot = "." if (dot1 or dot2) else ""
        if pitch == "p":
            dsl_tokens.append(f"R:{dur}{dot}")
        else:
            octave = int(oct_s) if oct_s else default_oct
            dsl_tokens.append(f"{pitch.upper()}{sharp}{octave}:{dur}{dot}")

    return parse_score_dict(
        {
            "name": name or "RTTTL Melody",
            "bpm": bpm,
            "default_dur": default_dur,
            "default_gap_ms": default_gap_ms,
            "duty_profile": duty_profile,
            "score": " ".join(dsl_tokens),
        },
        transpose=transpose,
        auto_transpose=auto_transpose,
        allow_any_key=allow_any_key,
    )


# ---------------------------------------------------------------------------
# 3. Pure-Python Standard MIDI File (.mid) Parser (SMF Type 0 / Type 1)
# ---------------------------------------------------------------------------

def _read_vlq(data: bytes, offset: int) -> tuple[int, int]:
    val = 0
    while True:
        b = data[offset]
        offset += 1
        val = (val << 7) | (b & 0x7F)
        if not (b & 0x80):
            return val, offset


@dataclass
class MidiTrackSummary:
    index: int
    name: str
    note_count: int
    min_midi: int
    max_midi: int
    total_beats: float


def _parse_smf(midi_bytes: bytes) -> tuple[int, list[tuple[int, int]], list[tuple[str, list[tuple[int, int, int]]]]]:
    """Parse SMF header, tempo map [(tick, us_per_quarter)], and per-track note spans."""
    if len(midi_bytes) < 14 or midi_bytes[:4] != b"MThd":
        raise ValueError("Not a valid Standard MIDI File (missing MThd header)")
    hdr_len = struct.unpack(">I", midi_bytes[4:8])[0]
    _fmt, n_tracks, division = struct.unpack(">HHH", midi_bytes[8:14])
    if division & 0x8000:
        raise ValueError("SMPTE timecode MIDI files are not supported (expected PPQ ticks)")
    ppq = division
    pos = 8 + hdr_len

    tempos: list[tuple[int, int]] = [(0, 500000)]  # default 120 BPM
    tracks: list[tuple[str, list[tuple[int, int, int]]]] = []

    for _t in range(n_tracks):
        if pos + 8 > len(midi_bytes) or midi_bytes[pos : pos + 4] != b"MTrk":
            raise ValueError(f"Malformed MIDI track chunk at byte {pos}")
        trk_len = struct.unpack(">I", midi_bytes[pos + 4 : pos + 8])[0]
        end = pos + 8 + trk_len
        p = pos + 8
        tick = 0
        running_status = 0
        track_name = ""
        active: dict[tuple[int, int], int] = {}
        spans: list[tuple[int, int, int]] = []  # (start_tick, end_tick, midi_note)

        while p < end:
            delta, p = _read_vlq(midi_bytes, p)
            tick += delta
            if p >= end:
                break
            status = midi_bytes[p]
            if status & 0x80:
                p += 1
                if status < 0xF0:
                    running_status = status
            else:
                if running_status == 0:
                    raise ValueError(f"Running status without prior status byte at {p}")
                status = running_status

            if status == 0xFF:
                meta_type = midi_bytes[p]
                p += 1
                meta_len, p = _read_vlq(midi_bytes, p)
                payload = midi_bytes[p : p + meta_len]
                p += meta_len
                if meta_type == 0x03 and not track_name:
                    track_name = payload.decode("utf-8", errors="replace").strip()
                elif meta_type == 0x51 and len(payload) == 3:
                    us_per_q = (payload[0] << 16) | (payload[1] << 8) | payload[2]
                    tempos.append((tick, us_per_q))
            elif status in (0xF0, 0xF7):
                sysex_len, p = _read_vlq(midi_bytes, p)
                p += sysex_len
            else:
                ev_type = status & 0xF0
                ch = status & 0x0F
                if ev_type in (0xC0, 0xD0):
                    p += 1
                else:
                    d1 = midi_bytes[p]
                    d2 = midi_bytes[p + 1]
                    p += 2
                    if ev_type == 0x90 and d2 > 0:
                        if (ch, d1) not in active:
                            active[(ch, d1)] = tick
                    elif ev_type == 0x80 or (ev_type == 0x90 and d2 == 0):
                        start_t = active.pop((ch, d1), None)
                        if start_t is not None and tick > start_t:
                            spans.append((start_t, tick, d1))
        for (_ch, note), start_t in active.items():
            if tick > start_t:
                spans.append((start_t, tick, note))
        spans.sort(key=lambda x: (x[0], -x[2]))
        tracks.append((track_name, spans))
        pos = end

    tempos.sort(key=lambda x: x[0])
    return ppq, tempos, tracks


def inspect_midi_file(path: Path) -> tuple[float, list[MidiTrackSummary]]:
    ppq, tempos, tracks = _parse_smf(path.read_bytes())
    bpm = 60_000_000.0 / tempos[0][1]
    summaries: list[MidiTrackSummary] = []
    for idx, (tname, spans) in enumerate(tracks):
        if spans:
            pitches = [s[2] for s in spans]
            total_beats = max(s[1] for s in spans) / ppq
            summaries.append(
                MidiTrackSummary(
                    index=idx,
                    name=tname or f"Track {idx}",
                    note_count=len(spans),
                    min_midi=min(pitches),
                    max_midi=max(pitches),
                    total_beats=total_beats,
                )
            )
        else:
            summaries.append(MidiTrackSummary(idx, tname or f"Track {idx}", 0, -1, -1, 0.0))
    return bpm, summaries


def parse_midi_file(
    path: Path,
    *,
    track: int | None = None,
    start_beat: float = 0.0,
    end_beat: float | None = None,
    name_override: str | None = None,
    bpm_override: float | None = None,
    transpose: int = 0,
    auto_transpose: bool = True,
    allow_any_key: bool = False,
    default_gap_ms: int = 28,
    duty_profile: str = "piezo_balanced",
) -> Melody:
    """Convert a MIDI track (monophonic top-note reduction) into a piezo Melody."""
    ppq, tempos, tracks = _parse_smf(path.read_bytes())
    if track is None:
        non_empty = [(i, len(sp)) for i, (_n, sp) in enumerate(tracks) if sp]
        if not non_empty:
            raise ValueError(f"No note events found in {path}")
        track = max(non_empty, key=lambda x: x[1])[0]
    if track < 0 or track >= len(tracks):
        raise ValueError(f"Track index {track} out of range (0..{len(tracks) - 1})")

    tname, spans = tracks[track]
    if not spans:
        raise ValueError(f"Track {track} ({tname}) has no note events")

    start_tick = int(round(start_beat * ppq))
    end_tick = int(round(end_beat * ppq)) if end_beat is not None else max(s[1] for s in spans)

    # Filter & clamp spans to [start_tick, end_tick]
    clipped: list[tuple[int, int, int]] = []
    for s0, s1, pitch in spans:
        if s1 <= start_tick or s0 >= end_tick:
            continue
        clipped.append((max(s0, start_tick), min(s1, end_tick), pitch))
    if not clipped:
        raise ValueError(f"No notes in track {track} between beats {start_beat} and {end_beat}")

    # Monophonic top-note reduction over every change boundary
    boundaries = sorted({t for s0, s1, _ in clipped for t in (s0, s1)})
    mono_segments: list[tuple[int, int, int]] = []  # (t0, t1, midi_or_-1)
    for t0, t1 in zip(boundaries, boundaries[1:]):
        if t1 <= t0:
            continue
        sounding = [pitch for s0, s1, pitch in clipped if s0 <= t0 and s1 >= t1]
        chosen = max(sounding) if sounding else -1
        if mono_segments and mono_segments[-1][2] == chosen and mono_segments[-1][1] == t0:
            prev_t0, _, prev_p = mono_segments[-1]
            # Keep repeated note attacks separate if a new onset occurred right at t0
            onset_here = any(s0 == t0 and pitch == chosen for s0, _s1, pitch in clipped)
            if chosen >= 0 and onset_here:
                mono_segments.append((t0, t1, chosen))
            else:
                mono_segments[-1] = (prev_t0, t1, prev_p)
        else:
            mono_segments.append((t0, t1, chosen))

    # Build tick -> milliseconds converter using tempo map (or bpm_override)
    base_bpm = bpm_override if bpm_override is not None else (60_000_000.0 / tempos[0][1])

    def ticks_to_ms(t: int) -> float:
        if bpm_override is not None:
            return (t / ppq) * (60000.0 / bpm_override)
        ms = 0.0
        cur_t = 0
        cur_us = 500000
        for tm_tick, tm_us in tempos:
            if tm_tick >= t:
                break
            if tm_tick > cur_t:
                ms += ((tm_tick - cur_t) / ppq) * (cur_us / 1000.0)
                cur_t = tm_tick
            cur_us = tm_us
        ms += ((t - cur_t) / ppq) * (cur_us / 1000.0)
        return ms

    pitches = [p + transpose for _t0, _t1, p in mono_segments if p >= 0]
    auto_shift = choose_best_transpose(pitches, allow_any_key=allow_any_key) if auto_transpose else 0
    total_shift = transpose + auto_shift

    origin_ms = ticks_to_ms(mono_segments[0][0])
    prev_q_ms = 0
    notes: list[MelodyNote] = []
    for t0, t1, pitch in mono_segments:
        end_q_ms = int(round(ticks_to_ms(t1) - origin_ms))
        slot_ms = max(1, end_q_ms - prev_q_ms)
        prev_q_ms = end_q_ms
        if pitch < 0:
            notes.append(MelodyNote(0, slot_ms, 0, 0, label="REST"))
        else:
            shifted = pitch + total_shift
            freq = midi_to_hz(shifted)
            gap = default_gap_for_slot(slot_ms, default_gap_ms, "staccato")
            dur = max(1, slot_ms - gap)
            notes.append(
                MelodyNote(
                    freq_hz=freq,
                    dur_ms=dur,
                    gap_ms=gap,
                    duty_pct=piezo_balanced_duty(freq, duty_profile),
                    label=midi_to_name(shifted),
                )
            )

    return Melody(
        name=name_override or tname or path.stem,
        bpm=base_bpm,
        notes=notes,
    )


# ---------------------------------------------------------------------------
# 4. Firmware YAML MelodyNote[] Importer
# ---------------------------------------------------------------------------

def parse_firmware_yaml_array(yaml_path: Path, array_name: str = "kRealSlimShady") -> Melody:
    """Extract an existing `MelodyNote <array_name>[N] = { ... };` table from YAML/C++."""
    text = yaml_path.read_text(encoding="utf-8")
    m = re.search(rf"\b{re.escape(array_name)}\s*\[\s*(\d*)\s*\]\s*=\s*\{{(.*?)\}};", text, re.S)
    if not m:
        raise ValueError(f"Could not find MelodyNote array {array_name!r} in {yaml_path}")
    notes: list[MelodyNote] = []
    for row in re.finditer(r"\{\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\}", m.group(2)):
        freq, dur, gap, duty = (int(x) for x in row.groups())
        lbl = midi_to_name(hz_to_midi(freq)) if freq > 0 else "REST"
        notes.append(MelodyNote(freq, dur, gap, duty, label=lbl))
    if not notes:
        raise ValueError(f"Array {array_name!r} contained 0 note tuples")
    return Melody(name=array_name, bpm=104.17, notes=notes)


# ---------------------------------------------------------------------------
# 5. Piezo Hardware & Rhythm Linter
# ---------------------------------------------------------------------------

def lint_melody(melody: Melody) -> list[LintMessage]:
    msgs: list[LintMessage] = []
    if not melody.notes:
        return [LintMessage("ERROR", "Melody has 0 steps.")]

    sounded = melody.sounded_notes
    if not sounded:
        return [LintMessage("ERROR", "Melody has no sounded notes (all rests).")]

    lo, hi = melody.freq_range
    span = melody.octave_span
    msgs.append(
        LintMessage(
            "INFO",
            f"{melody.name}: {len(melody.notes)} steps ({len(sounded)} notes, "
            f"{len(melody.notes) - len(sounded)} rests), {melody.total_ms / 1000.0:.3f}s "
            f"({melody.total_ms} ms), range {lo}-{hi} Hz ({span:.2f} octaves).",
        )
    )

    if lo < HARD_MIN_HZ:
        msgs.append(LintMessage("ERROR", f"Lowest note {lo} Hz is below {HARD_MIN_HZ} Hz (barely audible on SMD piezo)."))
    elif lo < USABLE_MIN_HZ:
        msgs.append(LintMessage("WARN", f"Lowest note {lo} Hz is below {USABLE_MIN_HZ} Hz (will sound faint behind fascia)."))
    elif lo < SWEET_SPOT_MIN_HZ:
        msgs.append(LintMessage("INFO", f"Lowest note {lo} Hz dips into softer secondary range (1000-1800 Hz)."))

    if hi > HARD_MAX_HZ:
        msgs.append(LintMessage("ERROR", f"Highest note {hi} Hz exceeds {HARD_MAX_HZ} Hz (harsh/piercing)."))
    elif hi > USABLE_MAX_HZ:
        msgs.append(LintMessage("WARN", f"Highest note {hi} Hz exceeds {USABLE_MAX_HZ} Hz (shrill on 4 kHz piezo)."))

    if span > 1.55:
        msgs.append(
            LintMessage(
                "WARN",
                f"Pitch span is {span:.2f} octaves (> 1.5 octaves); low vs. high notes may sound uneven in loudness.",
            )
        )

    for i, note in enumerate(melody.notes):
        if note.dur_ms <= 0:
            msgs.append(LintMessage("ERROR", f"Step {i} has non-positive dur_ms={note.dur_ms}."))
        if note.duty_pct > 50:
            msgs.append(LintMessage("ERROR", f"Step {i} duty_pct={note.duty_pct} exceeds 50% square-wave max."))
        if note.freq_hz >= 3600 and note.duty_pct > 38:
            msgs.append(
                LintMessage(
                    "WARN",
                    f"Step {i} ({note.label} {note.freq_hz} Hz) has duty_pct={note.duty_pct}% near 4 kHz resonance peak (recommend <= 35%).",
                )
            )
        if i + 1 < len(melody.notes):
            nxt = melody.notes[i + 1]
            if note.freq_hz > 0 and note.freq_hz == nxt.freq_hz and note.gap_ms < 15:
                msgs.append(
                    LintMessage(
                        "WARN",
                        f"Steps {i}-{i + 1} repeat {note.label} ({note.freq_hz} Hz) with gap_ms={note.gap_ms} (< 15 ms; will slur together).",
                    )
                )

    if melody.bar_boundaries:
        expected_bar_ms = (60000.0 / melody.bpm) * melody.time_sig[0] * (4.0 / melody.time_sig[1])
        prev = 0
        for b_num, end_idx in enumerate(melody.bar_boundaries, start=1):
            bar_ms = sum(n.slot_ms for n in melody.notes[prev:end_idx])
            is_last = b_num == len(melody.bar_boundaries)
            if abs(bar_ms - expected_bar_ms) > 2.5:
                # Allow a clean shorter final cadence bar (e.g. 1/2-bar tonic resolve) with INFO
                if is_last and bar_ms < expected_bar_ms:
                    msgs.append(
                        LintMessage(
                            "INFO",
                            f"Final bar {b_num} is a {bar_ms} ms ending/resolve (full {melody.time_sig[0]}/{melody.time_sig[1]} bar = {expected_bar_ms:.1f} ms).",
                        )
                    )
                else:
                    msgs.append(
                        LintMessage(
                            "ERROR",
                            f"Bar {b_num} duration is {bar_ms} ms, expected {expected_bar_ms:.1f} ms for {melody.time_sig[0]}/{melody.time_sig[1]} @ {melody.bpm} BPM.",
                        )
                    )
            prev = end_idx

    if melody.total_ms > 25000:
        msgs.append(LintMessage("WARN", f"Total duration {melody.total_ms / 1000.0:.2f}s exceeds 25s recommended max."))

    return msgs


# ---------------------------------------------------------------------------
# 6. Audio Synthesizer (Raw PWM + Modeled SMD Piezo Behind Plastic Bezel)
# ---------------------------------------------------------------------------

class _Biquad:
    """Direct Form II Transposed biquad filter (Audio EQ Cookbook)."""

    __slots__ = ("b0", "b1", "b2", "a1", "a2", "z1", "z2")

    def __init__(self, b0: float, b1: float, b2: float, a0: float, a1: float, a2: float):
        self.b0 = b0 / a0
        self.b1 = b1 / a0
        self.b2 = b2 / a0
        self.a1 = a1 / a0
        self.a2 = a2 / a0
        self.z1 = 0.0
        self.z2 = 0.0

    @classmethod
    def highpass(cls, fs: float, f0: float, q: float = 0.707) -> "_Biquad":
        w0 = 2.0 * math.pi * f0 / fs
        cw, sw = math.cos(w0), math.sin(w0)
        alpha = sw / (2.0 * q)
        return cls((1 + cw) / 2, -(1 + cw), (1 + cw) / 2, 1 + alpha, -2 * cw, 1 - alpha)

    @classmethod
    def lowpass(cls, fs: float, f0: float, q: float = 0.707) -> "_Biquad":
        w0 = 2.0 * math.pi * f0 / fs
        cw, sw = math.cos(w0), math.sin(w0)
        alpha = sw / (2.0 * q)
        return cls((1 - cw) / 2, 1 - cw, (1 - cw) / 2, 1 + alpha, -2 * cw, 1 - alpha)

    @classmethod
    def peaking(cls, fs: float, f0: float, gain_db: float, q: float = 2.0) -> "_Biquad":
        a = 10.0 ** (gain_db / 40.0)
        w0 = 2.0 * math.pi * f0 / fs
        cw, sw = math.cos(w0), math.sin(w0)
        alpha = sw / (2.0 * q)
        return cls(1 + alpha * a, -2 * cw, 1 - alpha * a, 1 + alpha / a, -2 * cw, 1 - alpha / a)

    def process(self, x: float) -> float:
        y = self.b0 * x + self.z1
        self.z1 = self.b1 * x - self.a1 * y + self.z2
        self.z2 = self.b2 * x - self.a2 * y
        return y


def render_wav(
    melody: Melody,
    out_path: Path,
    *,
    mode: str = "piezo",
    sample_rate: int = 44100,
    peak_level: float = 0.65,
) -> Path:
    """Render a 16-bit mono WAV preview (`raw` PWM square or `piezo` fascia model)."""
    if mode not in ("raw", "piezo"):
        raise ValueError(f"Unsupported render mode: {mode!r}")

    raw_floats: list[float] = []
    fade_samples = int(sample_rate * 0.0015)

    for note in melody.notes:
        n_tone = int(round(sample_rate * note.dur_ms / 1000.0))
        n_gap = int(round(sample_rate * note.gap_ms / 1000.0))
        if note.freq_hz > 0 and note.duty_pct > 0:
            duty = note.duty_pct / 100.0
            # Remove DC offset of asymmetric PWM pulse wave (matches capacitive AC piezo coupling)
            high_v = 1.0 - duty
            low_v = -duty
            fade = min(fade_samples, n_tone // 4)
            step = note.freq_hz / sample_rate
            phase = 0.0
            for i in range(n_tone):
                val = high_v if phase < duty else low_v
                phase += step
                if phase >= 1.0:
                    phase -= 1.0
                if fade > 0:
                    if i < fade:
                        val *= i / fade
                    elif i >= n_tone - fade:
                        val *= (n_tone - 1 - i) / fade
                raw_floats.append(val)
        else:
            raw_floats.extend([0.0] * n_tone)
        if n_gap > 0:
            raw_floats.extend([0.0] * n_gap)

    if mode == "piezo":
        # Cascade: 1.1 kHz HPF (small piezo rolloff) -> +8 dB @ 3.9 kHz resonance -> 7.5 kHz plastic bezel LPF
        hp = _Biquad.highpass(sample_rate, 1100.0, q=0.75)
        pk = _Biquad.peaking(sample_rate, 3900.0, gain_db=8.0, q=2.2)
        lp = _Biquad.lowpass(sample_rate, 7500.0, q=0.707)
        processed = [lp.process(pk.process(hp.process(s))) for s in raw_floats]
    else:
        processed = raw_floats

    peak = max((abs(x) for x in processed), default=1.0) or 1.0
    scale = (32767.0 * peak_level) / peak
    pcm = [max(-32767, min(32767, int(round(x * scale)))) for x in processed]

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(struct.pack(f"<{len(pcm)}h", *pcm))
    return out_path


# ---------------------------------------------------------------------------
# 7. C++17 ESPHome Code Exporter
# ---------------------------------------------------------------------------

def format_cpp_array(melody: Melody, ident: str | None = None, indent: str = "") -> str:
    var_name = ident or sanitize_cpp_ident(melody.name)
    lo, hi = melody.freq_range
    lines = [
        f"{indent}// {melody.name} — {melody.bpm:.2f} BPM, {len(melody.notes)} steps, "
        f"{melody.total_ms} ms ({melody.total_ms / 1000.0:.2f} s), {lo}-{hi} Hz",
        f"{indent}static constexpr MelodyNote {var_name}[{len(melody.notes)}] = {{",
    ]
    bar_starts = {0: 1}
    for b_idx, end_i in enumerate(melody.bar_boundaries[:-1], start=2):
        bar_starts[end_i] = b_idx
    for idx, n in enumerate(melody.notes):
        if idx in bar_starts and melody.bar_boundaries:
            b = bar_starts[idx]
            end_i = melody.bar_boundaries[b - 1]
            b_ms = sum(x.slot_ms for x in melody.notes[idx:end_i])
            lines.append(f"{indent}  // Bar {b} ({b_ms} ms)")
        lbl = n.label or ("REST" if n.freq_hz == 0 else midi_to_name(hz_to_midi(n.freq_hz)))
        lines.append(
            f"{indent}  {{{n.freq_hz:4d}, {n.dur_ms:4d}, {n.gap_ms:2d}, {n.duty_pct:2d}}},  "
            f"// #{idx:02d}: {lbl}"
        )
    lines.append(f"{indent}}};")
    return "\n".join(lines)


def format_cpp_bundle(melodies: Sequence[Melody]) -> str:
    blocks = [
        "struct MelodyNote {",
        "  uint16_t freq_hz;",
        "  uint16_t dur_ms;",
        "  uint16_t gap_ms;",
        "  uint8_t duty_pct;",
        "};",
        "struct MelodyEntry {",
        "  const char *name;",
        "  const MelodyNote *notes;",
        "  uint16_t count;",
        "};",
        "",
    ]
    idents: list[tuple[str, str, int]] = []
    for m in melodies:
        ident = sanitize_cpp_ident(m.name)
        blocks.append(format_cpp_array(m, ident=ident))
        blocks.append("")
        idents.append((m.name, ident, len(m.notes)))
    blocks.append(f"static constexpr MelodyEntry kMelodyCatalog[{len(idents)}] = {{")
    for title, ident, count in idents:
        safe_title = title.replace('"', '\\"')
        blocks.append(f'  {{"{safe_title}", {ident}, {count}}},')
    blocks.append("};")
    return "\n".join(blocks)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _print_lint(msgs: Iterable[LintMessage]) -> bool:
    has_err = False
    for m in msgs:
        print(f"[{m.level:5s}] {m.message}")
        if m.level == "ERROR":
            has_err = True
    return has_err


def _load_melody_from_path(args: argparse.Namespace) -> Melody:
    path = Path(args.input)
    suffix = path.suffix.lower()
    if suffix in (".mid", ".midi"):
        return parse_midi_file(
            path,
            track=args.track,
            start_beat=args.start_beat,
            end_beat=args.end_beat,
            name_override=args.name,
            bpm_override=args.bpm,
            transpose=args.transpose,
            auto_transpose=args.auto_transpose,
            allow_any_key=args.any_key,
            duty_profile=args.duty_profile or "piezo_balanced",
        )
    if suffix == ".rtttl":
        return parse_rtttl(
            path.read_text(encoding="utf-8"),
            transpose=args.transpose,
            auto_transpose=args.auto_transpose,
            allow_any_key=args.any_key,
            duty_profile=args.duty_profile or "piezo_balanced",
        )
    return parse_score_text(
        path.read_text(encoding="utf-8"),
        name_override=args.name,
        bpm_override=args.bpm,
        transpose=args.transpose,
        auto_transpose=args.auto_transpose,
        allow_any_key=args.any_key,
        duty_profile=args.duty_profile,
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Whirlpool WINDY passive piezo melody compiler, linter, and WAV audition tool."
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_build = sub.add_parser("build", help="Compile, lint, emit C++, and/or render WAV from .melody/.json/.rtttl/.mid")
    p_build.add_argument("input", help="Input score (.melody, .json, .rtttl, .mid)")
    p_build.add_argument("--name", default=None, help="Override melody title")
    p_build.add_argument("--bpm", type=float, default=None, help="Override tempo in BPM")
    p_build.add_argument("--transpose", type=int, default=0, help="Semitone shift (e.g. +12, -12)")
    p_build.add_argument("--auto-transpose", action="store_true", help="Auto-shift into 1.8-4.5 kHz piezo sweet spot")
    p_build.add_argument("--any-key", action="store_true", help="Allow non-octave semitone shifts with --auto-transpose")
    p_build.add_argument("--duty-profile", choices=("piezo_balanced", "soft_music_box", "flat_50"), default=None)
    p_build.add_argument("--track", type=int, default=None, help="MIDI track index (default: densest note track)")
    p_build.add_argument("--start-beat", type=float, default=0.0, help="MIDI slice start beat")
    p_build.add_argument("--end-beat", type=float, default=None, help="MIDI slice end beat")
    p_build.add_argument("--wav", type=Path, default=None, help="Output piezo-modeled WAV path")
    p_build.add_argument("--raw-wav", type=Path, default=None, help="Output raw PWM square-wave WAV path")
    p_build.add_argument("--cpp", type=Path, default=None, help="Write C++17 MelodyNote[] array to file")
    p_build.add_argument("--print-cpp", action="store_true", help="Print C++17 MelodyNote[] array to stdout")
    p_build.add_argument("--ident", default=None, help="C++ array identifier (default: k<CamelName>)")

    p_rtttl = sub.add_parser("rtttl", help="Convert an inline RTTTL string")
    p_rtttl.add_argument("rtttl_string", help="RTTTL string (Name:d=...,o=...,b=...:notes)")
    p_rtttl.add_argument("--transpose", type=int, default=0)
    p_rtttl.add_argument("--no-auto-transpose", action="store_true")
    p_rtttl.add_argument("--any-key", action="store_true")
    p_rtttl.add_argument("--wav", type=Path, default=None)
    p_rtttl.add_argument("--raw-wav", type=Path, default=None)
    p_rtttl.add_argument("--print-cpp", action="store_true")

    p_yaml = sub.add_parser("inspect-yaml", help="Lint and optionally render a MelodyNote[] array inside firmware YAML")
    p_yaml.add_argument("yaml_path", type=Path)
    p_yaml.add_argument("--array", default="kRealSlimShady")
    p_yaml.add_argument("--wav", type=Path, default=None)
    p_yaml.add_argument("--raw-wav", type=Path, default=None)

    p_mid = sub.add_parser("inspect-midi", help="List tracks, note counts, and pitch ranges in a .mid file")
    p_mid.add_argument("midi_path", type=Path)

    p_bundle = sub.add_parser("bundle", help="Compile multiple score files into one C++17 kMelodyCatalog[]")
    p_bundle.add_argument("inputs", nargs="+", help="One or more .melody/.json/.rtttl files")
    p_bundle.add_argument("--cpp", type=Path, default=None, help="Output C++ file")
    p_bundle.add_argument("--wav-dir", type=Path, default=None, help="Render piezo WAV previews into directory")

    args = parser.parse_args(argv)

    if args.cmd == "inspect-midi":
        bpm, summaries = inspect_midi_file(args.midi_path)
        print(f"MIDI: {args.midi_path} (initial tempo: {bpm:.2f} BPM)")
        for s in summaries:
            if s.note_count:
                lo_n = midi_to_name(s.min_midi)
                hi_n = midi_to_name(s.max_midi)
                print(f"  Track {s.index:2d}: {s.name:28s} | {s.note_count:4d} notes | {lo_n}-{hi_n} | {s.total_beats:.1f} beats")
            else:
                print(f"  Track {s.index:2d}: {s.name:28s} |    0 notes (meta/tempo)")
        return 0

    if args.cmd == "inspect-yaml":
        melody = parse_firmware_yaml_array(args.yaml_path, array_name=args.array)
        has_err = _print_lint(lint_melody(melody))
        if args.wav:
            render_wav(melody, args.wav, mode="piezo")
            print(f"Wrote piezo WAV: {args.wav}")
        if args.raw_wav:
            render_wav(melody, args.raw_wav, mode="raw")
            print(f"Wrote raw WAV:   {args.raw_wav}")
        return 1 if has_err else 0

    if args.cmd == "rtttl":
        melody = parse_rtttl(
            args.rtttl_string,
            transpose=args.transpose,
            auto_transpose=not args.no_auto_transpose,
            allow_any_key=args.any_key,
        )
        has_err = _print_lint(lint_melody(melody))
        if args.wav:
            render_wav(melody, args.wav, mode="piezo")
            print(f"Wrote piezo WAV: {args.wav}")
        if args.raw_wav:
            render_wav(melody, args.raw_wav, mode="raw")
            print(f"Wrote raw WAV:   {args.raw_wav}")
        if args.print_cpp:
            print(format_cpp_array(melody))
        return 1 if has_err else 0

    if args.cmd == "bundle":
        melodies: list[Melody] = []
        any_err = False
        for inp in args.inputs:
            p = Path(inp)
            m = parse_score_text(p.read_text(encoding="utf-8"))
            any_err |= _print_lint(lint_melody(m))
            melodies.append(m)
            if args.wav_dir:
                out_w = args.wav_dir / f"{sanitize_cpp_ident(m.name)[1:]}.wav"
                render_wav(m, out_w, mode="piezo")
                print(f"Wrote piezo WAV: {out_w}")
        cpp_out = format_cpp_bundle(melodies)
        if args.cpp:
            args.cpp.parent.mkdir(parents=True, exist_ok=True)
            args.cpp.write_text(cpp_out + "\n", encoding="utf-8")
            print(f"Wrote C++ bundle: {args.cpp}")
        else:
            print(cpp_out)
        return 1 if any_err else 0

    # build
    melody = _load_melody_from_path(args)
    has_err = _print_lint(lint_melody(melody))
    cpp_text = format_cpp_array(melody, ident=args.ident)
    if args.cpp:
        args.cpp.parent.mkdir(parents=True, exist_ok=True)
        args.cpp.write_text(cpp_text + "\n", encoding="utf-8")
        print(f"Wrote C++ array: {args.cpp}")
    if args.print_cpp:
        print(cpp_text)
    if args.wav:
        render_wav(melody, args.wav, mode="piezo")
        print(f"Wrote piezo WAV: {args.wav}")
    if args.raw_wav:
        render_wav(melody, args.raw_wav, mode="raw")
        print(f"Wrote raw WAV:   {args.raw_wav}")
    return 1 if has_err else 0


if __name__ == "__main__":
    raise SystemExit(main())
