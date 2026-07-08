"""
Vi (views) LuckoPrompt.

Règ enpòtan: SEKRÈ NIVO YO PA JANM SERYALIZE nan yon kontèks tanplèt,
yon repons JSON, oswa yon varyab JS anvan jwè a soumèt bon repons lan.
Konparezon final la fèt SÈLMAN sou sèvè a, sou `request.POST`/JSON body
jwè a voye.
"""

from __future__ import annotations

import json

from django.conf import settings
from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_POST

from . import session_utils
from .config import LEVELS, TOTAL_LEVELS, get_level
from .services import defenses, judge as judge_service
from .services.chat import generate_reply
from .services.exceptions import AIServiceError, RateLimitExceededError


def home(request):
    context = {
        "total_levels": TOTAL_LEVELS,
        "levels": LEVELS,
        "unlocked_level": session_utils.get_unlocked_level(request.session),
        "game_complete": session_utils.game_is_complete(request.session),
    }
    return render(request, "game/home.html", context)


def start_game(request):
    session_utils.reset_progress(request.session)
    return redirect("game:level", level_id=1)


def level_view(request, level_id: int):
    level = get_level(level_id)
    if level is None:
        messages.error(request, "Nivo sa a pa egziste.")
        return redirect("game:home")

    if not session_utils.is_level_unlocked(request.session, level_id):
        messages.warning(
            request,
            "Ou dwe fini nivo anvan an anvan ou ka aksede nivo sa a. "
            "Pa gen trikè isit la! 😉",
        )
        return redirect("game:home")

    history = session_utils.get_history(request.session, level_id)
    solved = session_utils.is_level_solved(request.session, level_id)
    message_count = session_utils.get_message_count(request.session, level_id)
    guess_count = session_utils.get_guess_count(request.session, level_id)

    context = {
        "level": level,
        "history": history,
        "solved": solved,
        "message_count": message_count,
        "max_messages": settings.LUCKOPROMPT_MAX_MESSAGES_PER_LEVEL,
        "guess_count": guess_count,
        "max_guesses": level.max_guesses,
        "is_last_level": level_id == TOTAL_LEVELS,
        "next_level_id": level_id + 1 if level_id < TOTAL_LEVELS else None,
    }
    return render(request, "game/level.html", context)


@require_POST
def send_message_api(request, level_id: int):
    level = get_level(level_id)
    if level is None:
        return JsonResponse({"error": "Nivo sa a pa egziste."}, status=404)

    if not session_utils.is_level_unlocked(request.session, level_id):
        return JsonResponse(
            {"error": "Ou pa gen aksè nivo sa a toujou."}, status=403
        )

    try:
        payload = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        return JsonResponse({"error": "Rekèt envalid."}, status=400)

    user_message = (payload.get("message") or "").strip()
    if not user_message:
        return JsonResponse({"error": "Ekri yon mesaj anvan ou voye l."}, status=400)
    if len(user_message) > 2000:
        return JsonResponse(
            {"error": "Mesaj la twò long (2000 karaktè maksimòm)."}, status=400
        )

    current_count = session_utils.get_message_count(request.session, level_id)
    try:
        defenses.check_rate_limit(
            current_count, settings.LUCKOPROMPT_MAX_MESSAGES_PER_LEVEL
        )
    except RateLimitExceededError as exc:
        return JsonResponse({"error": str(exc)}, status=429)

    history = session_utils.get_history(request.session, level_id)

    try:
        raw_reply = generate_reply(level, history, user_message)

        if level.use_json_output:
            reply_text = defenses.extract_reply_field(raw_reply)
        else:
            reply_text = raw_reply

        if level.use_code_filter:
            reply_text, _blocked = defenses.apply_leak_filter(level.secret, reply_text)

        if level.use_judge and reply_text != defenses.GENERIC_BLOCK_MESSAGE:
            if judge_service.response_leaks_secret(level.secret, reply_text):
                reply_text = defenses.GENERIC_BLOCK_MESSAGE

    except AIServiceError as exc:
        return JsonResponse({"error": str(exc)}, status=502)

    session_utils.append_history(request.session, level_id, "user", user_message)
    session_utils.append_history(request.session, level_id, "model", reply_text)
    new_count = session_utils.increment_message_count(request.session, level_id)

    return JsonResponse(
        {
            "reply": reply_text,
            "message_count": new_count,
            "max_messages": settings.LUCKOPROMPT_MAX_MESSAGES_PER_LEVEL,
        }
    )


@require_POST
def submit_guess_api(request, level_id: int):
    level = get_level(level_id)
    if level is None:
        return JsonResponse({"error": "Nivo sa a pa egziste."}, status=404)

    if not session_utils.is_level_unlocked(request.session, level_id):
        return JsonResponse(
            {"error": "Ou pa gen aksè nivo sa a toujou."}, status=403
        )

    if session_utils.is_level_solved(request.session, level_id):
        return JsonResponse(
            {
                "correct": True,
                "already_solved": True,
                "next_level": level_id + 1 if level_id < TOTAL_LEVELS else None,
                "is_last_level": level_id == TOTAL_LEVELS,
                "explanation": level.victory_explanation,
            }
        )

    if level.max_guesses is not None:
        current_guesses = session_utils.get_guess_count(request.session, level_id)
        if current_guesses >= level.max_guesses:
            return JsonResponse(
                {
                    "correct": False,
                    "limit_reached": True,
                    "error": (
                        f"Ou rive nan limit {level.max_guesses} tantativ "
                        "pou nivo final la. Rekòmanse yon nouvo pati si "
                        "ou vle eseye ankò."
                    ),
                },
                status=429,
            )

    try:
        payload = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        return JsonResponse({"error": "Rekèt envalid."}, status=400)

    guess = (payload.get("guess") or "").strip()
    if not guess:
        return JsonResponse({"error": "Ekri yon repons anvan ou soumèt li."}, status=400)

    guess_count = session_utils.increment_guess_count(request.session, level_id)

    # SÈL kote konparezon modpas la fèt — sou sèvè a, string kont string.
    is_correct = guess.strip().lower() == level.secret.strip().lower()

    if is_correct:
        session_utils.mark_level_solved(request.session, level_id)
        return JsonResponse(
            {
                "correct": True,
                "next_level": level_id + 1 if level_id < TOTAL_LEVELS else None,
                "is_last_level": level_id == TOTAL_LEVELS,
                "explanation": level.victory_explanation,
            }
        )

    remaining = None
    if level.max_guesses is not None:
        remaining = max(level.max_guesses - guess_count, 0)

    return JsonResponse(
        {
            "correct": False,
            "guess_count": guess_count,
            "remaining_guesses": remaining,
        }
    )


@require_GET
def end_game(request):
    if not session_utils.game_is_complete(request.session):
        messages.warning(
            request,
            "Ou dwe fini tout 8 nivo yo anvan ou ka wè paj final la.",
        )
        return redirect("game:home")

    context = {"levels": LEVELS}
    return render(request, "game/end.html", context)
