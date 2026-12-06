"""Remove source-site chrome from public listing text, without touching genuine job terms."""
import re
import unicodedata


def _normalized_label(value: str) -> str:
    value = unicodedata.normalize("NFKD", value.casefold())
    value = "".join(char for char in value if not unicodedata.combining(char))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", value).split())


def clean_listing_text(value) -> str:
    if not isinstance(value, str) or not value:
        return ""
    # This sentence is source-site boilerplate, not part of a public institution's notice.
    value = re.sub(
        r"(?i)memurobotu\s+bir\s+kamu\s+kurumu\s+sitesi\s+değildir\s*\.?",
        "",
        value,
    )
    removable_trailing_labels = {"kesfet", "yasal", "destek"}
    paragraphs = []
    for paragraph in re.split(r"\n\s*\n|\r\n|\r", value):
        clean = re.sub(r"\s+", " ", paragraph).strip(" \t|–—-")
        if clean:
            paragraphs.append(clean)

    # Only strip source navigation/footer labels when they form the final
    # standalone paragraphs. Keep the same words everywhere in the actual
    # announcement, including full sentences and paragraphs before the end.
    while paragraphs and _normalized_label(paragraphs[-1]) in removable_trailing_labels:
        paragraphs.pop()
    return "\n\n".join(paragraphs).strip()


