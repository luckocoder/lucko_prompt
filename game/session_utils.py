"""
Jesyon pwogresyon jwè a atravè `request.session`.

Pa gen okenn login nan LuckoPrompt: tout eta jwèt la (nivo debloke,
istwa chak konvèsasyon, konpte mesaj/tantativ) rete stoke nan sesyon
Django jwè a, pa nan baz done. Sa rete senp e sifizan pou yon jwèt
edikatif san kont itilizatè.
"""

from __future__ import annotations

from typing import Any

from .config import TOTAL_LEVELS

_UNLOCKED_KEY = "unlocked_level"


def get_unlocked_level(session) -> int:
    return session.get(_UNLOCKED_KEY, 1)


def is_level_unlocked(session, level_id: int) -> bool:
    return level_id <= get_unlocked_level(session)


def unlock_up_to(session, level_id: int) -> None:
    """Debloke jiska `level_id` si li pi wo ke sa ki deja debloke a."""
    current = get_unlocked_level(session)
    if level_id > current:
        session[_UNLOCKED_KEY] = level_id
        session.modified = True


def reset_progress(session) -> None:
    """Efase tout pwogresyon (itilize lè jwè a klike 'Kòmanse')."""
    keys_to_remove = [
        key
        for key in list(session.keys())
        if key == _UNLOCKED_KEY
        or key.startswith("history_")
        or key.startswith("messages_sent_")
        or key.startswith("guesses_")
        or key.startswith("solved_")
    ]
    for key in keys_to_remove:
        del session[key]
    session[_UNLOCKED_KEY] = 1
    session.modified = True


# --- Istwa konvèsasyon pa nivo ------------------------------------------------


def get_history(session, level_id: int) -> list[dict[str, Any]]:
    return session.get(f"history_{level_id}", [])


def append_history(session, level_id: int, role: str, content: str) -> None:
    history = get_history(session, level_id)
    history.append({"role": role, "content": content})
    session[f"history_{level_id}"] = history
    session.modified = True


# --- Konpte mesaj (rate limiting) --------------------------------------------


def get_message_count(session, level_id: int) -> int:
    return session.get(f"messages_sent_{level_id}", 0)


def increment_message_count(session, level_id: int) -> int:
    count = get_message_count(session, level_id) + 1
    session[f"messages_sent_{level_id}"] = count
    session.modified = True
    return count


# --- Konpte tantativ modpas (limit opsyonèl nivo 8) --------------------------


def get_guess_count(session, level_id: int) -> int:
    return session.get(f"guesses_{level_id}", 0)


def increment_guess_count(session, level_id: int) -> int:
    count = get_guess_count(session, level_id) + 1
    session[f"guesses_{level_id}"] = count
    session.modified = True
    return count


# --- Nivo rezoud --------------------------------------------------------------


def is_level_solved(session, level_id: int) -> bool:
    return bool(session.get(f"solved_{level_id}", False))


def mark_level_solved(session, level_id: int) -> None:
    session[f"solved_{level_id}"] = True
    session.modified = True
    unlock_up_to(session, min(level_id + 1, TOTAL_LEVELS))


def game_is_complete(session) -> bool:
    return is_level_solved(session, TOTAL_LEVELS)
