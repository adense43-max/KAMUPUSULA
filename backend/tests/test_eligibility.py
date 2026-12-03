from app.eligibility import evaluate_eligibility


def test_age_is_calculated_on_listing_reference_date():
    profile = {"birth_date": "1998-12-04"}
    rules = {"age_max": 28, "age_as_of": "2026-12-03"}
    assert evaluate_eligibility(profile, rules)["status"] == "eligible"


def test_age_boundary_includes_birthday():
    profile = {"birth_date": "1998-12-03"}
    rules = {"age_max": 28, "age_as_of": "2026-12-03"}
    assert evaluate_eligibility(profile, rules)["status"] == "eligible"


def test_missing_age_reference_date_is_not_guessed():
    result = evaluate_eligibility({"birth_date": "1998-01-01"}, {"age_max": 30})
    assert result["status"] == "insufficient_data"
    assert "ilanın yaş hesaplama tarihi" in result["missing_data"]


def test_education_and_department_are_checked():
    profile = {"education_level": "Lisans", "department": "Bilgisayar Mühendisliği"}
    rules = {"education_levels": ["Lisans"], "departments": ["Bilgisayar Mühendisliği"]}
    assert evaluate_eligibility(profile, rules)["status"] == "eligible"


def test_kpss_requires_matching_type_year_and_minimum_score():
    profile = {"kpss_scores": [{"score_type": "P3", "exam_year": 2024, "score": 82.5}]}
    rules = {"kpss_score_types": ["P3"], "kpss_exam_years": [2024], "kpss_min_score": 80}
    assert evaluate_eligibility(profile, rules)["status"] == "eligible"
    rules["kpss_min_score"] = 85
    assert evaluate_eligibility(profile, rules)["status"] == "ineligible"


def test_no_rules_never_claims_eligibility():
    assert evaluate_eligibility({}, {})["status"] == "insufficient_data"
