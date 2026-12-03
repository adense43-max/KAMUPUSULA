from __future__ import annotations

from datetime import date
from typing import Any


def _parse_date(value: Any) -> date | None:
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def _normalise(value: str) -> str:
    return " ".join(value.casefold().split())


def _age_on(birth_date: date, reference_date: date) -> int:
    had_birthday = (reference_date.month, reference_date.day) >= (birth_date.month, birth_date.day)
    return reference_date.year - birth_date.year - (0 if had_birthday else 1)


def evaluate_eligibility(profile: dict[str, Any], rules: dict[str, Any]) -> dict[str, Any]:
    """Evaluate only explicitly supplied listing rules; never infer missing requirements."""
    reasons: list[str] = []
    missing: list[str] = []
    checks = 0
    failures = 0

    age_min = rules.get("age_min")
    age_max = rules.get("age_max")
    if age_min is not None or age_max is not None:
        reference = _parse_date(rules.get("age_as_of"))
        birth = _parse_date(profile.get("birth_date"))
        if reference is None:
            missing.append("ilanın yaş hesaplama tarihi")
        elif birth is None:
            missing.append("doğum tarihi")
        else:
            checks += 1
            age = _age_on(birth, reference)
            if age_min is not None and age < int(age_min):
                failures += 1
                reasons.append(f"Yaş şartı: {age_min} yaşından küçük olmama koşulu sağlanmıyor.")
            if age_max is not None and age > int(age_max):
                failures += 1
                reasons.append(f"Yaş şartı: {age_max} yaşını doldurmamış olma koşulu sağlanmıyor.")

    education_levels = rules.get("education_levels") or []
    if education_levels:
        education = profile.get("education_level")
        if not education:
            missing.append("öğrenim düzeyi")
        else:
            checks += 1
            allowed = {_normalise(str(item)) for item in education_levels}
            if _normalise(str(education)) not in allowed:
                failures += 1
                reasons.append("Öğrenim düzeyi ilan şartıyla uyuşmuyor.")

    departments = rules.get("departments") or []
    if departments:
        department = profile.get("department")
        if not department:
            missing.append("bölüm")
        else:
            checks += 1
            allowed = {_normalise(str(item)) for item in departments}
            if _normalise(str(department)) not in allowed:
                failures += 1
                reasons.append("Bölüm ilan şartıyla uyuşmuyor.")

    kpss_types = rules.get("kpss_score_types") or []
    kpss_years = rules.get("kpss_exam_years") or []
    min_score = rules.get("kpss_min_score")
    if kpss_types or kpss_years or min_score is not None:
        scores = profile.get("kpss_scores") or []
        if not scores:
            missing.append("KPSS puanı")
        else:
            accepted_types = {_normalise(str(item)) for item in kpss_types}
            accepted_years = {int(item) for item in kpss_years}
            matching = []
            for item in scores:
                if not isinstance(item, dict):
                    continue
                score_type = _normalise(str(item.get("score_type", "")))
                try:
                    score_value = float(item.get("score"))
                    exam_year = int(item.get("exam_year"))
                except (TypeError, ValueError):
                    continue
                if accepted_types and score_type not in accepted_types:
                    continue
                if accepted_years and exam_year not in accepted_years:
                    continue
                if min_score is not None and score_value < float(min_score):
                    continue
                matching.append(item)
            checks += 1
            if not matching:
                failures += 1
                reasons.append("KPSS puanı, puan türü veya sınav yılı ilan şartını karşılamıyor.")

    if failures:
        status = "ineligible"
    elif missing:
        status = "insufficient_data"
    elif checks:
        status = "eligible"
    else:
        status = "insufficient_data"
        missing.append("ilan için yapılandırılmış uygunluk şartı")

    return {
        "status": status,
        "reasons": reasons,
        "missing_data": missing,
        "evaluated_criteria": checks,
        "disclaimer": "Bu sonuç ön değerlendirmedir. İlanın resmî metni ve kurumun değerlendirmesi esastır.",
    }
