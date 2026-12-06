from app.listing_ai_schema import LISTING_EXTRACTION_SCHEMA


def test_listing_extraction_schema_requires_all_top_level_fields():
    required = set(LISTING_EXTRACTION_SCHEMA["required"])
    assert required == set(LISTING_EXTRACTION_SCHEMA["properties"])
    assert LISTING_EXTRACTION_SCHEMA["additionalProperties"] is False


def test_position_details_schema_keeps_each_position_separate():
    rules = LISTING_EXTRACTION_SCHEMA["properties"]["eligibility_rules"]
    details = rules["properties"]["position_details"]
    assert details["type"] == "array"
    assert details["items"]["additionalProperties"] is False
    assert set(details["items"]["required"]) == set(details["items"]["properties"])


def test_evidence_schema_requires_exact_source_quote():
    evidence = LISTING_EXTRACTION_SCHEMA["properties"]["evidence"]
    assert set(evidence["items"]["required"]) == {"field", "quote", "source_url"}
