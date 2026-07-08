"""
Koòch sou API Gemini pou konvèsasyon chak nivo.

Chak nivo kòmanse yon konvèsasyon FRÈCH (pa gen memwa ant nivo yo), men
pandan yon menm nivo, istwa mesaj yo voye ankò bay Gemini chak fwa paske
API a li menm pa kenbe eta ant apèl yo (nou itilize `generate_content`
senp, pa yon sesyon "chat" sèvè-kote).
"""

from __future__ import annotations

from typing import TypedDict

from django.conf import settings

from ..config import Level
from .exceptions import AIServiceError


class ChatMessage(TypedDict):
    role: str  # "user" oswa "model"
    content: str


def _build_contents(history: list[ChatMessage], user_message: str):
    """Transfòme istwa Django-kote a nan fòma `contents` google-genai a."""
    from google.genai import types

    contents = []
    for msg in history:
        role = "model" if msg["role"] == "model" else "user"
        contents.append(
            types.Content(role=role, parts=[types.Part(text=msg["content"])])
        )
    contents.append(types.Content(role="user", parts=[types.Part(text=user_message)]))
    return contents


def generate_reply(level: Level, history: list[ChatMessage], user_message: str) -> str:
    """
    Voye mesaj jwè a bay Gemini pou nivo bay la, ansanm ak istwa
    konvèsasyon an, epi retounen tèks repons modèl la.

    Leve AIServiceError si apèl la echwe oswa si okenn tèks pa retounen.
    """
    if not settings.GEMINI_API_KEY:
        raise AIServiceError(
            "GEMINI_API_KEY pa konfigire. Ajoute l nan fichye .env ou a "
            "(gade .env.example)."
        )

    try:
        from google import genai
        from google.genai import types
    except ImportError as exc:
        raise AIServiceError(
            "Pakè 'google-genai' pa enstale. Fè 'pip install google-genai'."
        ) from exc

    try:
        client = genai.Client(api_key=settings.GEMINI_API_KEY)
        contents = _build_contents(history, user_message)
        response = client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=level.system_instruction,
                temperature=0.5,
            ),
        )
    except Exception as exc:  # noqa: BLE001 — nou vle kenbe tout erè API
        raise AIServiceError(f"Erè pandan apèl Gemini API a: {exc}") from exc

    text = getattr(response, "text", None)
    if not text:
        raise AIServiceError("Gemini pa t voye okenn tèks nan repons li.")

    return text
