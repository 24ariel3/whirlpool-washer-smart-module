"""Unit tests for tools/piezo_melody.py (DSL, RTTTL, SMF MIDI, linter, WAV, C++17)."""

from __future__ import annotations

from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
import wave

import piezo_melody as pm


REPO = Path(__file__).resolve().parents[1]
FIRMWARE_YAML = REPO / "firmware" / "washer-smart-module.yaml"


REAL_SLIM_SHADY_SCORE = """
name: The Real Slim Shady
bpm: 104.1666667
time_sig: 4/4
key: C minor
default_dur: 8
default_gap_ms: 35
articulation: staccato
duty_profile: piezo_balanced

(
  C7:8 Eb7:8 G7:8 Ab7:8 C8:8 R:4 Ab7:8 |
  G7:8 R:4 Ab7:8 G7:32 Ab7:32 G7:16 F7:8 G7:8 B6:8 |
)x2
C7:2 |
"""


def _build_test_midi(notes: list[tuple[int, int, int]], ppq: int = 480, bpm: float = 120.0) -> bytes:
    """Build a minimal valid Type 1 SMF binary with tempo track 0 and note track 1."""
    def vlq(v: int) -> bytes:
        out = [v & 0x7F]
        v >>= 7
        while v:
            out.append((v & 0x7F) | 0x80)
            v >>= 7
        return bytes(reversed(out))

    us_per_q = int(round(60_000_000 / bpm))
    trk0 = b"\x00\xff\x51\x03" + us_per_q.to_bytes(3, "big") + b"\x00\xff\x2f\x00"

    events: list[tuple[int, int, bytes]] = []
    for start_t, dur_t, pitch in notes:
        events.append((start_t, 1, bytes([0x90, pitch, 100])))
        events.append((start_t + dur_t, 0, bytes([0x80, pitch, 0])))
    events.sort(key=lambda e: (e[0], e[1]))

    trk1 = bytearray(b"\x00\xff\x03\x04Lead")
    last_t = 0
    for t, _prio, payload in events:
        trk1 += vlq(t - last_t) + payload
        last_t = t
    trk1 += b"\x00\xff\x2f\x00"

    hdr = b"MThd" + struct.pack(">IHHH", 6, 1, 2, ppq)
    c0 = b"MTrk" + struct.pack(">I", len(trk0)) + trk0
    c1 = b"MTrk" + struct.pack(">I", len(trk1)) + bytes(trk1)
    return hdr + c0 + c1


class PiezoMelodyTests(unittest.TestCase):
    def test_real_slim_shady_score_matches_firmware_yaml_verbatim(self):
        compiled = pm.parse_score_text(REAL_SLIM_SHADY_SCORE)
        fw_melody = pm.parse_firmware_yaml_array(FIRMWARE_YAML, array_name="kTheRealSlimShadyLongCMinor")

        self.assertEqual(len(compiled.notes), 33)
        self.assertEqual(compiled.total_ms, 10368)
        self.assertEqual(
            [(n.freq_hz, n.dur_ms, n.gap_ms, n.duty_pct) for n in compiled.notes],
            [(n.freq_hz, n.dur_ms, n.gap_ms, n.duty_pct) for n in fw_melody.notes],
        )

        lint = pm.lint_melody(compiled)
        self.assertFalse(any(m.level in ("ERROR", "WARN") for m in lint), f"Unexpected lint: {lint}")

    def test_all_six_firmware_melodies_match_score_files(self):
        mapping = [
            ("01a_real_slim_shady_short_c_minor.melody", "kTheRealSlimShadyShortCMinor"),
            ("01b_real_slim_shady_long_c_minor.melody", "kTheRealSlimShadyLongCMinor"),
            ("01c_real_slim_shady_long_a_minor.melody", "kTheRealSlimShadyLongAMinor"),
            ("04a_stan_short_g_minor.melody", "kStanShortGMinor"),
            ("04b_stan_long_g_minor.melody", "kStanLongGMinor"),
            ("04c_stan_long_e_minor.melody", "kStanLongEMinor"),
        ]
        for fname, arr_name in mapping:
            score_path = REPO / "melodies" / "scores" / fname
            compiled = pm.parse_score_text(score_path.read_text(encoding="utf-8"))
            fw = pm.parse_firmware_yaml_array(FIRMWARE_YAML, array_name=arr_name)
            self.assertEqual(
                [(n.freq_hz, n.dur_ms, n.gap_ms, n.duty_pct) for n in compiled.notes],
                [(n.freq_hz, n.dur_ms, n.gap_ms, n.duty_pct) for n in fw.notes],
                f"Firmware table {arr_name} drifted from {fname}",
            )

    def test_ties_dots_triplets_and_modifiers(self):
        score = """
        name: Rhythm Edge Cases
        bpm: 120
        time_sig: 4/4
        default_gap_ms: 30
        C7:4. D7:8 | E7:4~ E7:4 F7:8t,g=15,d=40 G7:8t A7:8t R@500ms |
        """
        m = pm.parse_score_text(score)
        # Bar 1: 750 + 250 = 1000 ms (2 beats), Bar 2: 1000 + 500 + 500 = 2000 ms
        self.assertEqual(m.notes[0].slot_ms, 750)
        self.assertEqual(m.notes[1].slot_ms, 250)
        # Tied E7:4~ E7:4 becomes one 1000 ms note
        self.assertEqual(m.notes[2].slot_ms, 1000)
        self.assertEqual(m.notes[2].freq_hz, pm.midi_to_hz(pm.parse_pitch_to_midi("E7")))
        # F7 triplet override g=15, d=40
        self.assertEqual(m.notes[3].gap_ms, 15)
        self.assertEqual(m.notes[3].duty_pct, 40)
        # Three 1/8 triplets sum to exactly 500 ms (1 quarter beat @ 120 BPM)
        self.assertEqual(sum(n.slot_ms for n in m.notes[3:6]), 500)
        # Explicit rest @500ms
        self.assertEqual(m.notes[6].freq_hz, 0)
        self.assertEqual(m.notes[6].dur_ms, 500)

    def test_sharp_accidentals_preserved_alongside_hash_comments(self):
        score = """
        # Full-line comment
        name: Sharp Comment Check
        bpm: 120
        time_sig: 4/4
        duty_profile: soft_music_box
        F#7:4 G#7:4 A7:2 | # Trailing comment after barline
        """
        m = pm.parse_score_text(score)
        self.assertEqual(len(m.notes), 3)
        self.assertEqual(m.notes[0].freq_hz, pm.midi_to_hz(pm.parse_pitch_to_midi("F#7")))
        self.assertEqual(m.notes[1].freq_hz, pm.midi_to_hz(pm.parse_pitch_to_midi("G#7")))
        self.assertLessEqual(max(n.duty_pct for n in m.notes), 25)

    def test_auto_transpose_lifts_octave4_into_piezo_sweet_spot(self):
        low_score = """
        name: Low Riff
        bpm: 120
        auto_transpose: true
        C4:8 E4:8 G4:8 C5:8
        """
        m = pm.parse_score_text(low_score)
        lo, hi = m.freq_range
        self.assertGreaterEqual(lo, 1800)
        self.assertLessEqual(hi, 4500)
        # Octave-preserving shift: C4 -> C7 (2093 Hz), C5 -> C8 (4186 Hz)
        self.assertEqual(lo, 2093)
        self.assertEqual(hi, 4186)

    def test_rtttl_parser_and_auto_transpose(self):
        rtttl = "Nokia:d=4,o=5,b=180:8e6,8d6,f#,g#,8c#6,8b,d,e,8b,8a,c#,e,2a"
        m = pm.parse_rtttl(rtttl, auto_transpose=True)
        self.assertEqual(m.name, "Nokia")
        self.assertEqual(len(m.notes), 13)
        lo, hi = m.freq_range
        self.assertGreaterEqual(lo, 1100)
        self.assertLessEqual(hi, 4500)

    def test_midi_inspect_and_monophonic_convert(self):
        # Chord on beat 0 (C4 + G4 -> top note G4), rest on beat 1, repeated G4 on beats 2 & 3
        midi_bytes = _build_test_midi(
            [
                (0, 480, 60),
                (0, 480, 67),
                (960, 480, 67),
                (1440, 480, 67),
            ],
            ppq=480,
            bpm=120.0,
        )
        with tempfile.TemporaryDirectory(prefix="piezo-midi-") as td:
            mp = Path(td) / "demo.mid"
            mp.write_bytes(midi_bytes)
            bpm, tracks = pm.inspect_midi_file(mp)
            self.assertAlmostEqual(bpm, 120.0, places=2)
            self.assertEqual(len(tracks), 2)
            self.assertEqual(tracks[1].note_count, 4)

            m = pm.parse_midi_file(mp, track=1, auto_transpose=True)
            # Segments: G -> REST -> G -> G (4 steps, 2000 ms total)
            self.assertEqual(len(m.notes), 4)
            self.assertEqual(m.total_ms, 2000)
            self.assertEqual(m.notes[1].freq_hz, 0)
            self.assertEqual(m.notes[0].freq_hz, m.notes[2].freq_hz)
            self.assertEqual(m.notes[2].freq_hz, m.notes[3].freq_hz)
            self.assertGreaterEqual(m.notes[0].freq_hz, 1800)

    def test_linter_catches_piezo_and_bar_errors(self):
        bad_score = """
        name: Bad Piezo Test
        bpm: 120
        time_sig: 4/4
        duty_profile: flat_50
        C4:4 C8:4,g=5 C8:4 |
        """
        m = pm.parse_score_text(bad_score)
        msgs = pm.lint_melody(m)
        levels_and_text = [(x.level, x.message) for x in msgs]
        self.assertTrue(any(l == "ERROR" and "below 500 Hz" in t for l, t in levels_and_text))
        self.assertTrue(any(l == "WARN" and "resonance peak" in t for l, t in levels_and_text))
        self.assertTrue(any(l == "WARN" and "slur together" in t for l, t in levels_and_text))
        self.assertTrue(any(l == "WARN" and "octaves" in t for l, t in levels_and_text))

        bar_err = pm.parse_score_text(
            "name: Bar Drift\nbpm: 120\ntime_sig: 4/4\nC7:4 D7:4 E7:4 | F7:4 G7:4 A7:4 B7:4 |"
        )
        bar_msgs = pm.lint_melody(bar_err)
        self.assertTrue(any(x.level == "ERROR" and "Bar 1 duration" in x.message for x in bar_msgs))

    def test_wav_renderer_raw_and_piezo_bezel_response(self):
        # 200 ms low 400 Hz vs 200 ms resonant 3900 Hz; piezo filter must boost 3900 Hz vs 400 Hz
        m = pm.Melody(
            name="FilterCheck",
            bpm=120.0,
            notes=[
                pm.MelodyNote(400, 200, 0, 50, "G4"),
                pm.MelodyNote(3900, 200, 0, 50, "B7"),
            ],
        )
        with tempfile.TemporaryDirectory(prefix="piezo-wav-") as td:
            raw_p = pm.render_wav(m, Path(td) / "raw.wav", mode="raw")
            piezo_p = pm.render_wav(m, Path(td) / "piezo.wav", mode="piezo")

            for p in (raw_p, piezo_p):
                with wave.open(str(p), "rb") as wf:
                    self.assertEqual(wf.getnchannels(), 1)
                    self.assertEqual(wf.getsampwidth(), 2)
                    self.assertEqual(wf.getframerate(), 44100)
                    frames = wf.readframes(wf.getnframes())
                    samples = struct.unpack(f"<{wf.getnframes()}h", frames)
                    self.assertAlmostEqual(wf.getnframes() / 44100.0, 0.400, places=3)
                    if p == piezo_p:
                        mid = len(samples) // 2
                        rms_lo = (sum(s * s for s in samples[1000 : mid - 1000]) / (mid - 2000)) ** 0.5
                        rms_hi = (sum(s * s for s in samples[mid + 1000 : -1000]) / (mid - 2000)) ** 0.5
                        # Piezo model must strongly attenuate 400 Hz relative to 3900 Hz
                        self.assertGreater(rms_hi / max(rms_lo, 1.0), 2.5)

    def test_cpp_bundle_compiles_cleanly_with_gpp(self):
        m1 = pm.parse_score_text(REAL_SLIM_SHADY_SCORE)
        m2 = pm.parse_rtttl("Chime:d=8,o=7,b=160:c,e,g,4c8", auto_transpose=False)
        cpp = pm.format_cpp_bundle([m1, m2])
        harness = f"""
#include <cassert>
#include <cstdint>
{cpp}
int main() {{
  assert(kMelodyCatalog[0].count == 33);
  assert(kMelodyCatalog[1].count == 4);
  assert(kTheRealSlimShady[4].freq_hz == 4186);
  assert(kTheRealSlimShady[4].duty_pct == 25);
  return 0;
}}
"""
        with tempfile.TemporaryDirectory(prefix="piezo-cpp-") as td:
            src = Path(td) / "bundle_test.cpp"
            exe = Path(td) / "bundle_test.exe"
            src.write_text(harness, encoding="utf-8")
            comp = subprocess.run(
                ["g++", "-std=c++17", "-Wall", "-Wextra", "-Werror", str(src), "-o", str(exe)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(comp.returncode, 0, f"g++ failed:\n{comp.stderr}")
            run = subprocess.run([str(exe)], capture_output=True, text=True, check=False)
            self.assertEqual(run.returncode, 0)


if __name__ == "__main__":
    unittest.main()
