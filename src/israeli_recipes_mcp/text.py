"""Hebrew text normalization for indexing and search."""

import re
import unicodedata

_NIQQUD = re.compile(r"[֑-ׇ]")  # cantillation + vowel points
_FINALS = str.maketrans("ךםןףץ", "כמנפצ")
# Common one-letter prefixes glued to Hebrew words: ו ה ב ל מ ש כ
_PREFIXES = "והבלמשכ"


def normalize(text: str) -> str:
    """Strip niqqud, unify final letters & quotes, lowercase Latin."""
    text = unicodedata.normalize("NFKC", text or "")
    text = _NIQQUD.sub("", text)
    text = text.replace("״", '"').replace("׳", "'")
    return text.translate(_FINALS).lower()


def query_terms(query: str) -> list[str]:
    """Split a query into search terms, also yielding prefix-stripped variants."""
    terms: list[str] = []
    for word in re.findall(r"[\w\"']+", normalize(query)):
        word = word.strip("\"'")
        if not word:
            continue
        terms.append(word)
        for _ in range(2):  # up to two stacked prefixes, e.g. ו+ה in "והשום"
            if len(word) > 3 and word[0] in _PREFIXES:
                word = word[1:]
                terms.append(word)
    return list(dict.fromkeys(terms))
