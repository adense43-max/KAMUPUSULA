LISTING_EXTRACTION_SCHEMA = {
    "type": "object",
    "properties": {
        "summary": {"type": "string"},
        "seo_title": {"type": "string"},
        "seo_description": {"type": "string"},
        "seo_keywords": {"type": "array", "items": {"type": "string"}},
        "institution": {"type": "string"},
        "institution_type": {"type": "string"},
        "city": {"type": "string"},
        "recruitment_type": {"type": "string"},
        "announcement_start_date": {"type": "string"},
        "application_start_date": {"type": "string"},
        "application_end_date": {"type": "string"},
        "deadline": {"type": "string"},
        "vacancy_count": {"type": "string"},
        "positions": {"type": "array", "items": {"type": "string"}},
        "application_method": {"type": "string"},
        "eligibility_rules": {
            "type": "object",
            "properties": {
                "kpss_required": {"type": "string", "enum": ["Evet", "Hayır", "Belirtilmemiş"]},
                "kpss_score_types": {"type": "array", "items": {"type": "string"}},
                "kpss_min_score": {"type": "string"},
                "kpss_year": {"type": "string"},
                "education_levels": {"type": "array", "items": {"type": "string"}},
                "departments": {"type": "array", "items": {"type": "string"}},
                "age_min": {"type": "string"},
                "age_max": {"type": "string"},
                "age_as_of": {"type": "string"},
                "gender": {"type": "string"},
                "driving_license": {"type": "array", "items": {"type": "string"}},
                "residency_requirement": {"type": "string"},
                "special_conditions": {"type": "array", "items": {"type": "string"}},
                "required_documents": {"type": "array", "items": {"type": "string"}},
                "position_details": {"type": "array", "items": {
                    "type": "object",
                    "properties": {
                        "position": {"type": "string"},
                        "vacancy_count": {"type": "string"},
                        "education_levels": {"type": "array", "items": {"type": "string"}},
                        "departments": {"type": "array", "items": {"type": "string"}},
                        "kpss_score_types": {"type": "array", "items": {"type": "string"}},
                        "kpss_min_score": {"type": "string"},
                        "special_conditions": {"type": "array", "items": {"type": "string"}}
                    },
                    "required": ["position", "vacancy_count", "education_levels", "departments", "kpss_score_types", "kpss_min_score", "special_conditions"],
                    "additionalProperties": false
                }},
                "exam_type": {"type": "string"},
                "application_place": {"type": "string"},
                "application_method_detail": {"type": "string"},
                "application_steps": {"type": "array", "items": {"type": "string"}},
                "experience": {"type": "string"},
                "military_status": {"type": "string"},
                "language_requirements": {"type": "array", "items": {"type": "string"}},
                "other_conditions": {"type": "array", "items": {"type": "string"}},
                "contact_info": {"type": "string"}
            },
            "required": ["kpss_required", "kpss_score_types", "kpss_min_score", "kpss_year", "education_levels", "departments", "age_min", "age_max", "age_as_of", "gender", "driving_license", "residency_requirement", "special_conditions", "required_documents", "position_details", "exam_type", "application_place", "application_method_detail", "application_steps", "experience", "military_status", "language_requirements", "other_conditions", "contact_info"],
            "additionalProperties": false
        },
        "evidence": {"type": "array", "items": {
            "type": "object",
            "properties": {
                "field": {"type": "string"},
                "quote": {"type": "string"},
                "source_url": {"type": "string"}
            },
            "required": ["field", "quote", "source_url"],
            "additionalProperties": false
        }}
    },
    "required": ["summary", "seo_title", "seo_description", "seo_keywords", "institution", "institution_type", "city", "recruitment_type", "announcement_start_date", "application_start_date", "application_end_date", "deadline", "vacancy_count", "positions", "application_method", "eligibility_rules", "evidence"],
    "additionalProperties": false
}
