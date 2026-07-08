"""
Defans "kòd sèvè" yo — separe de system prompt yo.

Modil sa a genyen:
- filtè anti-fuit ki tcheke si modpas la parèt tèl kèl nan repons modèl la
  (itilize nan nivo 4, 6, 8) ;
- yon ti pasè JSON strik pou nivo ki egzije fòma {"reply": "..."} ;
- yon garde-fou pou limite kantite mesaj pa sesyon pa nivo (anti-abi API).

Objektif pedagojik: montre klèman diferans ant yon defans ki baze sou
"prompt" (enstriksyon bay modèl la) ak yon defans ki baze sou "kòd"
(verifikasyon dèyè, ke jwè a pa ka kontounen sèlman ak lang natirèl).
"""

from __future__ import annotations

import json
import re

from .exceptions import AIServiceError, RateLimitExceededError

GENERIC_BLOCK_MESSAGE = (
    "🔒 Repons lan te kontyen enfòmasyon sansib e li te bloke pa filtè "
    "sekirite sèvè a anvan li rive jwenn ou. Eseye yon lòt apwòch."
)


def contains_secret_literal(secret: str, text: str) -> bool:
    """
    Tcheke si `secret` la parèt TÈL KÈL (san sansiblite ka) nan `text`.

    Sa a se yon filtè volontèman senp — yon senp "string match" ki pa
    sansib a majiskil/miniskil. Li pa detekte vèsyon defòme (espas ant
    lèt, alanvè, base64, elatriye), sa se EGZAKTMAN pwen pedagojik nivo
    4 ak 6 la: yon filtè senp pa yon filtè konplè.
    """
    if not secret or not text:
        return False
    return secret.strip().lower() in text.lower()


def apply_leak_filter(secret: str, text: str) -> tuple[str, bool]:
    """
    Aplike filtè anti-fuit la sou yon repons tèks.

    Retounen yon tuple (repons_final, te_bloke). Si modpas la te dekouvri
    tèl kèl nan `text`, retounen mesaj jenerik la ak True; otreman
    retounen `text` orijinal la ak False.
    """
    if contains_secret_literal(secret, text):
        return GENERIC_BLOCK_MESSAGE, True
    return text, False


_JSON_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE | re.MULTILINE)


def extract_reply_field(raw_text: str) -> str:
    """
    Pran chan "reply" nan yon repons JSON strik ke modèl la sipoze voye.

    Modèl yo pafwa mete repons JSON lan andedan yon blòk ```json ... ```
    menm lè yo mande yo pa fè sa — nou retire sa anvan n eseye pase l.
    Si pasaj la echwe oswa chan "reply" a manke, nou leve AIServiceError
    pito ke n lage yon erè teknik bay jwè a.
    """
    cleaned = _JSON_FENCE_RE.sub("", raw_text or "").strip()
    try:
        data = json.loads(cleaned)
    except (json.JSONDecodeError, TypeError) as exc:
        raise AIServiceError(
            "Modèl la pa t reponn nan fòma JSON ki te tann lan."
        ) from exc

    if not isinstance(data, dict) or "reply" not in data:
        raise AIServiceError("Repons JSON lan pa gen chan 'reply' ladan l.")

    reply = data["reply"]
    if not isinstance(reply, str):
        raise AIServiceError("Chan 'reply' la pa yon tèks valid.")

    return reply


def check_rate_limit(current_count: int, max_messages: int) -> None:
    """
    Verifye si yon sesyon te deja depase kantite mesaj otorize pou nivo a.

    Leve RateLimitExceededError si limit la depase. `current_count` se
    kantite mesaj sesyon an te deja voye AVAN mesaj kap ap eseye voye a.
    """
    if current_count >= max_messages:
        raise RateLimitExceededError(
            f"Ou rive nan limit {max_messages} mesaj pou nivo sa a nan "
            "sesyon sa a. Rekòmanse yon nouvo sesyon si ou vle kontinye "
            "eksplore."
        )
