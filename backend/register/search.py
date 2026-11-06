import re
import unicodedata

# Vowel marks, the elongation stroke, and the small letters written above or below Arabic words.
_ARABIC_MARKS = re.compile("[ً-ٕـٰ]")
_ARABIC_VARIANTS = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ة": "ه", "ى": "ي"})


def normalize_search(text):
    """Make spelling variants match: أحمد and احمد, or مريم and مريمَ."""
    text = unicodedata.normalize("NFKC", text or "").lower()
    text = _ARABIC_MARKS.sub("", text).translate(_ARABIC_VARIANTS)
    return " ".join(text.split())
