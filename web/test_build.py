import html
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build


class WebBuildTests(unittest.TestCase):
    def test_safe_http_url_accepts_http_and_https(self):
        self.assertEqual(build.safe_http_url("https://example.gov.tr/duyuru"), "https://example.gov.tr/duyuru")
        self.assertEqual(build.safe_http_url("http://example.gov.tr/duyuru"), "http://example.gov.tr/duyuru")

    def test_safe_http_url_rejects_unsafe_or_relative_urls(self):
        for value in ("javascript:alert(1)", "data:text/html,hi", "/relative/path", "https://user:pass@example.gov.tr"):
            with self.subTest(value=value):
                self.assertEqual(build.safe_http_url(value), "")

    def test_job_card_search_includes_positions_and_announcement_text(self):
        job = {
            "id": 7,
            "title": "Personel Alımı",
            "institution": "Örnek Üniversite",
            "city": "Ankara",
            "recruitment_type": "Sözleşmeli Personel",
            "institution_type": "Üniversite",
            "positions": ["Büro Yönetimi"],
            "description": "Kısa açıklama",
            "ai_readable_content": "Nitelikli destek personeli için uzun ilan metni.",
            "eligibility_rules": {"education_levels": ["Lisans"], "kpss_score_types": ["KPSS P3"]},
            "source_url": "https://example.gov.tr/duyuru",
        }
        card = build.job_card(job)
        match = re.search(r'data-search="([^"]*)"', card)
        self.assertIsNotNone(match)
        searchable = html.unescape(match.group(1))
        for term in ("buro yonetimi", "nitelikli destek personeli", "sozlesmeli personel", "ornek universite"):
            with self.subTest(term=term):
                self.assertIn(term, searchable)

    def test_mobile_quick_nav_has_four_routes_and_active_state(self):
        markup = build.mobile_quick_nav("ilanlar")
        self.assertEqual(markup.count('class="mobile-quick-link'), 4)
        self.assertIn('href="/tercih-robotu/"', markup)
        self.assertIn('href="/ilanlar/?favorites=1"', markup)
        self.assertIn('aria-current="page"', markup)
        self.assertIn('class="mobile-quick-link active"', markup)

    def test_unsafe_source_url_is_not_indexable(self):
        job = {
            "title": "Personel Alımı",
            "institution": "Örnek Kurum",
            "source_url": "javascript:alert(1)",
            "description": "x" * 400,
        }
        self.assertFalse(build.job_indexable(job))


    def test_job_card_has_compare_control(self):
        card = build.job_card({
            "id": 19, "title": "Örnek İlan", "institution": "Örnek Kurum",
            "source_url": "https://example.gov.tr/ilan"
        })
        self.assertIn('data-compare="19"', card)
        self.assertIn('class="compare-action"', card)

    def test_homepage_experience_panel_is_data_driven_and_interactive(self):
        panel = build.homepage_experience_panel([
            {"title": "Büro Personeli", "institution": "Örnek Kurum", "city": "Ankara",
             "recruitment_type": "Sözleşmeli Personel", "eligibility_rules": {"education_levels": ["Lisans"]}},
            {"title": "Destek Personeli", "institution": "Diğer Kurum", "city": "İzmir",
             "recruitment_type": "İşçi", "eligibility_rules": {"education_levels": ["Lise"]}},
        ])
        self.assertIn("Kariyer yolunu keşfet", panel)
        self.assertIn("Öğrenim düzeyine göre fırsatlar", panel)
        self.assertIn('data-candidate-check="1"', panel)
        self.assertIn("Sözleşmeli Personel", panel)


    def test_application_checklist_and_accessibility_controls_are_rendered(self):
        self.assertIn('data-candidate-checklist', build.application_checklist_markup())
        self.assertIn('data-check-reset', build.application_checklist_markup())
        self.assertIn('data-theme-toggle', build.nav())
        self.assertIn('data-font="larger"', build.nav())


    def test_mobile_home_map_and_compass_are_constrained_to_viewport(self):
        css = (Path(__file__).resolve().parent / "design.css").read_text(encoding="utf-8")
        mobile_rules = css[css.rfind("/* Fix homepage map and city compass overflow"):]
        self.assertIn(".map-canvas-scroll{display:block;width:100%;max-width:100%;min-width:0;overflow:hidden", mobile_rules)
        self.assertIn(".turkey-map{display:block;width:100%;min-width:0;max-width:100%", mobile_rules)
        self.assertIn(".compass-panel{display:flex;flex-direction:column", mobile_rules)


if __name__ == "__main__":
    unittest.main()
