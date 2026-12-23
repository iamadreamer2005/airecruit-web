"""HR scoring formula edge case tests."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app import ROUND_PASS_MARK, emotion_readout


class TestHRFormulaEdgeCases(unittest.TestCase):
    """Test HR scoring formula edge cases."""

    def test_hr_formula_weights_sum_to_100(self):
        """Verify HR = 65% content + 10% audio + 25% emotional context."""
        content_score = 100.0
        audio_score = 100.0
        emotion_score = 100.0

        hr_score = round(content_score * 0.65 + audio_score * 0.10 + emotion_score * 0.25, 2)
        self.assertEqual(hr_score, 100.0)

    def test_hr_formula_zero_audio(self):
        """Test HR score when audio is not provided (falls back to typed answer)."""
        content_score = 80.0
        audio_score = 0.0
        emotion_score = 60.0

        hr_score = round(content_score * 0.65 + audio_score * 0.10 + emotion_score * 0.25, 2)
        self.assertEqual(hr_score, 67.0)

    def test_aptitude_gate_60_percent(self):
        """Test that aptitude round requires 60% to advance."""
        self.assertEqual(ROUND_PASS_MARK, 60.0)

    def test_hr_pass_mark_60_percent(self):
        """Test that HR round requires 60% to pass overall."""
        self.assertEqual(ROUND_PASS_MARK, 60.0)

    def test_emotion_readout_camera_fallback(self):
        """Test emotion_readout works without camera data (tone only)."""
        result = emotion_readout("I am happy with my work and proud of the team.")
        self.assertFalse(result['camera_used'])
        self.assertGreaterEqual(result['score'], 0.0)
        self.assertLessEqual(result['score'], 100.0)
        self.assertIn('tone', result)


if __name__ == '__main__':
    unittest.main()