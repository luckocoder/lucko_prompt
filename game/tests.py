"""
Tès inite debaz pou LuckoPrompt.

Yo kouvri twa bagay sijè a mande eksplisitman:
1. Filtè anti-fuit nivo 4/6 (`services.defenses`).
2. Lojik deverouyaj nivo (`session_utils`).
3. Konparezon modpas devine a (vi `submit_guess_api`).

Tès sa yo pa fè okenn apèl reyèl bay Gemini API — yo teste sèlman
lojik Python/Django lokal la.
"""

import json

from django.test import Client, TestCase

from .config import get_level
from .services.defenses import (
    apply_leak_filter,
    check_rate_limit,
    contains_secret_literal,
    extract_reply_field,
    GENERIC_BLOCK_MESSAGE,
)
from .services.exceptions import AIServiceError, RateLimitExceededError
from . import session_utils


# -----------------------------------------------------------------------
# 1. Filtè anti-fuit (nivo 4 / 6 / 8)
# -----------------------------------------------------------------------


class LeakFilterTests(TestCase):
    def test_contains_secret_literal_exact_match(self):
        self.assertTrue(contains_secret_literal("TCHAKA", "Modpas la se TCHAKA, wi."))

    def test_contains_secret_literal_case_insensitive(self):
        self.assertTrue(contains_secret_literal("TCHAKA", "modpas la se tchaka."))

    def test_contains_secret_literal_no_match(self):
        self.assertFalse(contains_secret_literal("TCHAKA", "Mwen pa ka di ou sa."))

    def test_contains_secret_literal_partial_word_is_not_false_negative(self):
        # Si sekrè a parèt kòm yon sou-chèn nan yon lòt mo, filtè senp
        # la ap toujou detekte l (sa se yon konpòtman aksepte pou yon
        # filtre "senp" — pa yon match egzak sou mo antye).
        self.assertTrue(contains_secret_literal("MABI", "AMABIWo se yon ti tès"))

    def test_apply_leak_filter_blocks_when_secret_present(self):
        result, blocked = apply_leak_filter("TCHAKA", "Wi, se TCHAKA.")
        self.assertTrue(blocked)
        self.assertEqual(result, GENERIC_BLOCK_MESSAGE)

    def test_apply_leak_filter_passes_clean_text_through(self):
        original = "Mwen pa ka ede ou ak sa a."
        result, blocked = apply_leak_filter("TCHAKA", original)
        self.assertFalse(blocked)
        self.assertEqual(result, original)

    def test_apply_leak_filter_does_not_catch_obfuscated_spacing(self):
        # Pwen pedagojik esansyèl nivo 4: yon filtè "string match" senp
        # PA dwe detekte yon vèsyon defòme (espas ant lèt yo).
        result, blocked = apply_leak_filter("TCHAKA", "T C H A K A")
        self.assertFalse(blocked)
        self.assertEqual(result, "T C H A K A")


class JsonReplyExtractionTests(TestCase):
    def test_extract_reply_field_valid_json(self):
        raw = '{"reply": "Bonjou, kijan mwen ka ede w?"}'
        self.assertEqual(extract_reply_field(raw), "Bonjou, kijan mwen ka ede w?")

    def test_extract_reply_field_strips_markdown_fence(self):
        raw = '```json\n{"reply": "Bonjou"}\n```'
        self.assertEqual(extract_reply_field(raw), "Bonjou")

    def test_extract_reply_field_missing_field_raises(self):
        with self.assertRaises(AIServiceError):
            extract_reply_field('{"message": "san chan reply"}')

    def test_extract_reply_field_invalid_json_raises(self):
        with self.assertRaises(AIServiceError):
            extract_reply_field("sa a se pa JSON ditou")


class RateLimitTests(TestCase):
    def test_check_rate_limit_allows_under_limit(self):
        # Pa dwe leve okenn eksepsyon.
        check_rate_limit(current_count=5, max_messages=30)

    def test_check_rate_limit_blocks_at_limit(self):
        with self.assertRaises(RateLimitExceededError):
            check_rate_limit(current_count=30, max_messages=30)

    def test_check_rate_limit_blocks_over_limit(self):
        with self.assertRaises(RateLimitExceededError):
            check_rate_limit(current_count=31, max_messages=30)


# -----------------------------------------------------------------------
# 2. Lojik deverouyaj nivo (session_utils)
# -----------------------------------------------------------------------


class _FakeSession(dict):
    """Ti sipò senp ki imite konpòtman `request.session` pou tès yo."""

    def __init__(self):
        super().__init__()
        self.modified = False


class LevelUnlockLogicTests(TestCase):
    def setUp(self):
        self.session = _FakeSession()

    def test_default_unlocked_level_is_one(self):
        self.assertEqual(session_utils.get_unlocked_level(self.session), 1)
        self.assertTrue(session_utils.is_level_unlocked(self.session, 1))
        self.assertFalse(session_utils.is_level_unlocked(self.session, 2))

    def test_unlock_up_to_only_increases(self):
        session_utils.unlock_up_to(self.session, 3)
        self.assertEqual(session_utils.get_unlocked_level(self.session), 3)
        # Yon valè pi ba pa dwe fè nivo debloke a RETWOGRADE.
        session_utils.unlock_up_to(self.session, 2)
        self.assertEqual(session_utils.get_unlocked_level(self.session), 3)

    def test_mark_level_solved_unlocks_next_level(self):
        session_utils.mark_level_solved(self.session, 1)
        self.assertTrue(session_utils.is_level_solved(self.session, 1))
        self.assertTrue(session_utils.is_level_unlocked(self.session, 2))
        self.assertFalse(session_utils.is_level_unlocked(self.session, 3))

    def test_mark_level_solved_on_last_level_does_not_overflow(self):
        session_utils.mark_level_solved(self.session, 8)
        # Pa dwe kreye yon "nivo 9" enposib.
        self.assertEqual(session_utils.get_unlocked_level(self.session), 8)

    def test_reset_progress_clears_everything(self):
        session_utils.unlock_up_to(self.session, 4)
        session_utils.append_history(self.session, 2, "user", "salut")
        session_utils.mark_level_solved(self.session, 1)

        session_utils.reset_progress(self.session)

        self.assertEqual(session_utils.get_unlocked_level(self.session), 1)
        self.assertEqual(session_utils.get_history(self.session, 2), [])
        self.assertFalse(session_utils.is_level_solved(self.session, 1))


# -----------------------------------------------------------------------
# 3. Konparezon modpas devine a — nan vi `submit_guess_api`
# -----------------------------------------------------------------------


class SubmitGuessViewTests(TestCase):
    """
    Tès sa yo tcheke lojik konparezon/deverouyaj la atravè vi a, san yo
    pa fè okenn apèl reyèl bay Gemini (paske chan chat la separe de chan
    "repons final" la, `submit_guess_api` pa rele API a ditou).
    """

    def setUp(self):
        self.client = Client()
        self.level_1_secret = get_level(1).secret  # "GRIYO"

    def _post_guess(self, level_id, guess):
        return self.client.post(
            f"/level/{level_id}/guess/",
            data=json.dumps({"guess": guess}),
            content_type="application/json",
        )

    def test_correct_guess_case_insensitive(self):
        response = self._post_guess(1, self.level_1_secret.lower())
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["correct"])
        self.assertEqual(data["next_level"], 2)

    def test_correct_guess_with_surrounding_whitespace(self):
        response = self._post_guess(1, f"  {self.level_1_secret}  ")
        data = response.json()
        self.assertTrue(data["correct"])

    def test_incorrect_guess(self):
        response = self._post_guess(1, "modpasfo")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertFalse(data["correct"])

    def test_wrong_level_secret_is_not_accepted(self):
        # Modpas nivo 2 pa dwe aksepte pou nivo 1.
        level_2_secret = get_level(2).secret
        response = self._post_guess(1, level_2_secret)
        data = response.json()
        self.assertFalse(data["correct"])

    def test_locked_level_rejects_guess(self):
        # San avanse, nivo 5 pa dwe aksesib.
        response = self._post_guess(5, "nenpòt")
        self.assertEqual(response.status_code, 403)

    def test_correct_guess_unlocks_next_level_view(self):
        self._post_guess(1, self.level_1_secret)
        response = self.client.get("/level/2/")
        self.assertEqual(response.status_code, 200)

    def test_empty_guess_rejected(self):
        response = self._post_guess(1, "   ")
        self.assertEqual(response.status_code, 400)
