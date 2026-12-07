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
    # Strip embedded social widgets, share controls and copied script fragments
    # that some source pages inject into the visible announcement text.
    value = re.sub(r"(?is)!function\s*\(d,s,id\)\s*\{.*?\}\s*\}\s*\(document,\s*['\"]script['\"],\s*['\"]twitter-wjs['\"]\s*\)\s*;?", "", value)
    value = re.sub(r"(?is)<script\b[^>]*>.*?</script\s*>", "", value)
    value = re.sub(r"(?is)\bDiğer\s+Duyurular\b.*$", "", value)
    value = re.sub(r"(?is)\b(?:Tweet|Whatsapp\s+ile\s+paylaş|WhatsApp\s+ile\s+paylaş)\b", "", value)
    value = re.sub(r"(?i)memurobotu\s+bir\s+kamu\s+kurumu\s+sitesi\s+değildir\s*\.?", "", value)
    # Remove aggregator-only metadata that was copied into older notice summaries.
    value = re.sub(r"(?is)\b(?:resmî|resmi)\s+ilan\s+sayfası\s*\(\s*pdf\s+kaydı\s*\)\s*pdf\s*[·•|—-]*\s*kaynak\s*:\s*[^\n.]{0,180}", "", value)
    value = re.sub(r"(?is)\bkaynak\s*:\s*(?:kariyer\s+kapısı|memurobotu|sbb\s+kamu\s+ilan)[^\n]{0,240}", "", value)
    value = re.sub(r"(?i)\b(?:açık\s+kadrolar|ilan\s+geneli|kadro\s+ayrıntıları|ilan\s+başlığı)\b\s*[:：-]?", "", value)
    value = re.sub(r"(?i)\b(?:resmî|resmi)\s+ilan\s+metni\s+esastır\s*\.?\s*", "", value)
    removable_trailing_labels = {"kesfet", "yasal", "destek"}
    paragraphs = []
    ignored_source_blocks = {
        "puan şartı", "puan şartı yok", "ilan belgeleri", "resmî ilan sayfası",
        "resmi ilan sayfasi", "pdf", "açık kadrolar", "acik kadrolar",
        "ilan geneli", "kadro ayrıntıları", "kadro ayrintilari",
    }
    for paragraph in re.split(r"\n\s*\n|\r\n|\r", value):
        clean = re.sub(r"\s+", " ", paragraph).strip(" \t|–—-")
        key = _normalized_label(clean)
        if not clean or key in ignored_source_blocks:
            continue
        if re.match(r"^Kaynak\s*:", clean, re.I):
            continue
        if _normalized_label(clean) in {"resmi ilan sayfasi pdf kaydi pdf", "ilan metninden alintidir"}:
            continue
        if re.search(r"\b\d+\s*gün\s+kaldı\b", clean, re.I) and len(clean) < 120:
            continue
        paragraphs.append(clean)

    # Only strip source navigation/footer labels when they form the final
    # standalone paragraphs. Keep the same words everywhere in the actual
    # announcement, including full sentences and paragraphs before the end.
    while paragraphs and _normalized_label(paragraphs[-1]) in removable_trailing_labels:
        paragraphs.pop()
    return "\n\n".join(paragraphs).strip()


