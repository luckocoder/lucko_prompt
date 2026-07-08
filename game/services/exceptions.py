"""Eksepsyon pèsonalize pou koòch sèvis yo (chat, jij, defans)."""


class AIServiceError(Exception):
    """Leve lè apèl bay Gemini API echwe oswa reponn nan yon fòma envalid."""


class RateLimitExceededError(Exception):
    """Leve lè yon sesyon depase kantite mesaj otorize pou yon nivo."""
