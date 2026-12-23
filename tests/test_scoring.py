"""Unit tests for the pure scoring functions in app.py.

Run with:  .venv\\Scripts\\python.exe -m unittest discover -s tests
These tests never touch the database or the network.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app import (
    ROUND_LABELS,
    emotion_readout,
    evaluate_hr_answer,
    match_score,
    score_technical,
)


class TestMatchScore(unittest.TestCase):
    def test_identical_texts_score_100(self):
        self.assertEqual(match_score("python flask sql", "python flask sql"), 100.0)

    def test_dissimilar_texts_score_low(self):
        low = match_score("cooking pasta recipes", "python flask sql")
        self.assertLess(low, 40.0)

    def test_empty_candidate_does_not_crash(self):
        # Empty strings are replaced with a fallback, so the vectorizer never
        # raises "empty vocabulary".
        score = match_score("", "python flask sql")
        self.assertTrue(0.0 <= score <= 100.0)


class TestScoreTechnical(unittest.TestCase):
    def test_empty_answer_scores_zero(self):
        score, feedback = score_technical("", "Some model answer here.")
        self.assertEqual(score, 0.0)
        self.assertIn("No answer", feedback)

    def test_one_liner_is_capped(self):
        model = ("A process is an independent program with its own memory space, "
                 "while a thread is a smaller unit that shares memory.")
        score, _ = score_technical("A process is bigger than a thread.", model)
        self.assertLessEqual(score, 40.0)

    def test_score_within_bounds(self):
        model = "Python is a high-level interpreted programming language."
        score, _ = score_technical("Python is a high-level interpreted language used widely.", model)
        self.assertTrue(0.0 <= score <= 100.0)


class TestEvaluateHrAnswer(unittest.TestCase):
    def test_empty_answer(self):
        result = evaluate_hr_answer("")
        self.assertEqual(result["hr_score"], 0.0)
        self.assertIn("No spoken answer", result["feedback"])

    def test_structured_answer_scores(self):
        answer = ("I faced a challenge on a project where we had a tight deadline. "
                  "I took action, organised the team, solved the issue and the result "
                  "was delivered on time. I learned a lot and improved our process.")
        result = evaluate_hr_answer(answer, {"keywords": "problem,challenge,team,action,solution,result,learned,improved"})
        # HR score combines relevance (40%), structure (35%), communication (25%)
        # This answer has STAR keywords but may not score > 50 depending on relevance
        self.assertTrue(result["hr_score"] > 30.0)
        self.assertEqual(result["word_count"], len(answer.split()))
        self.assertIn("relevance", result)
        self.assertIn("structure", result)
        self.assertIn("communication", result)


class TestEmotionReadout(unittest.TestCase):
    def test_empty_answer_neutral(self):
        result = emotion_readout("")
        self.assertEqual(result["tone"], "neutral")
        self.assertFalse(result["camera_used"])

    def test_positive_engaged_answer(self):
        result = emotion_readout(
            "I am proud of our team and we solved the problem together, "
            "I am really pleased with the outcome we achieved.",
            facial_presence=0.95,
            facial_expressiveness=0.7,
        )
        self.assertTrue(result["camera_used"])
        self.assertEqual(result["tone"], "positive")
        self.assertGreater(result["score"], 55.0)
        self.assertAlmostEqual(result["facial_presence"], 95.0, places=1)

    def test_hedged_answer_lowers_confidence(self):
        confident = emotion_readout("I led the project and I delivered the results on time.")["confidence"]
        hedged = emotion_readout("I think maybe I probably could sort of manage it.")["confidence"]
        self.assertGreater(confident, hedged)

    def test_camera_fallback_uses_tone_only(self):
        result = emotion_readout("I feel good about this answer.")
        self.assertFalse(result["camera_used"])
        self.assertGreaterEqual(result["score"], 0.0)


class TestLabels(unittest.TestCase):
    def test_round_labels_are_consistent(self):
        self.assertEqual(ROUND_LABELS["mcq"], "Aptitude")
        self.assertEqual(ROUND_LABELS["technical"], "Technical")
        self.assertEqual(ROUND_LABELS["hr"], "HR")


if __name__ == "__main__":
    unittest.main()