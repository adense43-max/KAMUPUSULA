import html
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build


class WebBuildTests(unittest.TestCase):
    def test_publication_sort_uses_source_date_newest_first_and_unknown_last(self):
        jobs = [
            {"id": 99, "announcement_start_date": None},
            {"id": 1, "announcement_start_date": "2026-11-20"},
            {"id": 2, "announcement_start_date": "2026-12-05"},
            {"id": 3, "announcement_start_date": "2026-12-05"},
            {"id": 100, "created_at": "2026-12-06T10:00:00Z"},
        ]
        ordered = sorted(jobs, key=build.job_publication_sort_key)
        self.assertEqual([x["id"] for x in ordered], [3, 2, 1, 100, 99])

    def test_publication_date_label_is_an_absolute_calendar_date(self):
        self.assertEqual(build.relative_date_label("2025-12-02"), "02.12.2025")
        self.assertEqual(build.relative_date_label(None), "Yayın tarihi belirtilmemiş")

    def test_publication_sort_does_not_treat_crawl_time_as_publication_date(self):
        self.assertIsNone(build.job_publication_date({
            "last_checked_at": "2026-12-06T12:00:00Z",
            "created_at": "2026-12-06T12:00:00Z",
        }))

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



    def test_job_card_shows_all_decision_facts_even_when_unknown(self):
        card = build.job_card({
            "id": 27, "title": "Beden İşçisi Alımı", "institution": "Örnek Belediye A.Ş.",
            "source_url": "https://example.gov.tr/ilan"
        })
        for label in ("KPSS", "Eğitim", "İkamet", "Yaş"):
            with self.subTest(label=label):
                self.assertIn(f"<b>{label}</b>", card)
        self.assertIn("Kontenjan: Belirtilmemiş", card)
        self.assertIn("KPSS</b> Belirtilmemiş", card)
        self.assertIn("Eğitim</b> Belirtilmemiş", card)
        self.assertIn("İkamet</b> Belirtilmemiş", card)
        self.assertIn("Yaş</b> Belirtilmemiş", card)

    def test_explicit_kpss_free_announcement_is_not_marked_unknown(self):
        job = {"id": 28, "title": "KPSS'siz Personel Alımı", "institution": "Örnek Kurum",
               "description": "Başvuruda KPSS puanı aranmaz."}
        self.assertEqual(build.job_kpss_label(job), "KPSS'siz")
        card = build.job_card(job)
        self.assertIn('data-kpss="kpss siz"', card)
        source = Path(build.__file__).read_text(encoding="utf-8")
        self.assertIn("const noKpss=score.includes('siz')", source)

    def test_age_and_residency_requirements_are_extracted(self):
        job = {"eligibility_rules": {"age_limit": "35 yaşını doldurmamış olmak", "residency_requirement": "Ankara'da ikamet etmek"}}
        self.assertEqual(build.job_age_limit(job), "35 yaşını doldurmamış olmak")
        self.assertEqual(build.job_residency(job), "Ankara'da ikamet etmek")

    def test_navigation_icons_are_inline_accessible_svg(self):
        icon = build.icon_svg("search")
        self.assertIn("<svg", icon)
        self.assertIn('aria-hidden="true"', icon)
        self.assertIn('focusable="false"', icon)
        self.assertIn("<svg", build.mobile_quick_nav())
        self.assertIn('aria-hidden="true"', build.mobile_quick_nav())

    def test_ad_slots_have_a_clear_label_and_reserved_placement(self):
        slot = build.ad_slot("home-top", "leaderboard")
        self.assertIn('class="ad-slot ad-slot-leaderboard"', slot)
        self.assertIn(">Reklam</span>", slot)



    def test_mobile_filter_sheet_and_fit_mode_are_present(self):
        markup = build.icon_svg("search") + build.nav()
        css = (Path(__file__).resolve().parent / "design.css").read_text(encoding="utf-8")
        self.assertIn("min-height:44px", css)
        self.assertIn(".filter-sheet.is-open", css)
        self.assertIn("summary_large_image", build.shell("Başlık", "Açıklama", "/", ""))

    def test_preference_robot_marks_missing_eligibility_rules_as_uncertain(self):
        original_out = build.OUT
        with tempfile.TemporaryDirectory() as tmp:
            build.OUT = Path(tmp)
            try:
                build.publish_preference_robot([{
                    "id": 1,
                    "title": "Örnek Personel Alımı",
                    "institution": "Örnek Kurum",
                    "city": "Ankara",
                    "eligibility_rules": {},
                }])
                page = (Path(tmp) / "tercih-robotu" / "index.html").read_text(encoding="utf-8")
            finally:
                build.OUT = original_out
        self.assertIn("İlanın öğrenim şartı yapılandırılmamış", page)
        self.assertIn("İlanın KPSS şartı yapılandırılmamış", page)
        self.assertIn("Şartı belirsiz", page)
        self.assertIn("Uygun değil", page)
        self.assertIn("Uygun", page)


    def test_responsive_layout_prevents_mobile_map_and_content_overflow(self):
        css = (Path(__file__).resolve().parent / "design.css").read_text(encoding="utf-8")
        self.assertIn("@media(max-width:900px)", css)
        self.assertIn(".discovery-grid{grid-template-columns:minmax(0,1fr)", css)
        self.assertIn(".map-canvas-scroll{display:block;width:100%;max-width:100%;min-width:0;overflow:hidden", css)
        self.assertIn(".turkey-map{display:block;width:100%;min-width:0;max-width:100%", css)
        self.assertIn(".compass-panel{display:flex;flex-direction:column", css)
        self.assertIn("input,select,textarea{max-width:100%;box-sizing:border-box}", css)
        self.assertIn("@media(max-width:360px)", css)


    def test_job_card_shows_all_sources_when_duplicate_is_merged(self):
        card = build.job_card({
            "id": 41, "title": "Uzman Yardımcısı Alımı", "institution": "Örnek Bakanlık",
            "source_url": "https://example.gov.tr/ilan",
            "source_name": "Resmî kurum",
            "source_links": [
                {"source_url": "https://example.gov.tr/ilan", "source_name": "Resmî kurum"},
                {"source_url": "https://memurobotu.com/ilan/123", "source_name": "MemuRobotu"},
            ],
        })
        self.assertIn("2 kaynakta bulundu", card)
        self.assertIn("Resmî kurum", card)
        self.assertIn("MemuRobotu", card)



    def test_deadline_ribbon_renders_clock_icon_and_accurate_seven_day_label(self):
        from datetime import date
        markup = build.deadline_ribbon_markup([
            {"id": 1, "title": "Yakın tarihli ilan", "institution": "Örnek Kurum", "deadline": "2026-12-13"},
            {"id": 2, "title": "Sekiz gün sonraki ilan", "institution": "Diğer Kurum", "deadline": "2026-12-14"},
        ], today=date(2026, 12, 6))
        self.assertIn(build.icon_svg("clock"), markup)
        self.assertIn("Son 7 günde başvurusu bitiyor", markup)
        self.assertIn("Yakın tarihli ilan", markup)
        self.assertNotIn("Sekiz gün sonraki ilan", markup)
        self.assertNotIn("{icon_svg", markup)

    def test_detail_share_actions_are_compact_and_single_row_on_mobile(self):
        source = Path(build.__file__).read_text(encoding="utf-8")
        css = (Path(__file__).resolve().parent / "design.css").read_text(encoding="utf-8")
        self.assertIn('class="detail-share-actions"', source)
        self.assertIn('>WhatsApp</span>', source)
        self.assertIn(".detail-share-actions{", css)
        self.assertIn("grid-template-columns:repeat(4,minmax(0,1fr))", css)


    def test_job_card_displays_extracted_kpss_type_and_minimum_score_separately(self):
        job = {
            "id": 41, "title": "Bilişim Personeli", "institution": "Örnek Üniversite",
            "source_url": "https://example.edu.tr/ilan",
            "eligibility_rules": {"kpss_score_types": ["P3"], "kpss_min_score": 60},
        }
        self.assertEqual(build.job_kpss_label(job), "P3")
        self.assertEqual(build.job_kpss_min_score(job), "En az 60")
        card = build.job_card(job)
        self.assertIn("<b>KPSS</b> P3", card)
        self.assertIn("<b>Asgari KPSS</b> En az 60", card)

    def test_missing_kpss_minimum_is_not_guessed_from_weighted_score(self):
        job = {"eligibility_rules": {"kpss_score_types": ["P3"]}}
        self.assertEqual(build.job_kpss_min_score(job), "Belirtilmemiş")


    def test_source_trust_requires_https_institutional_domain(self):
        self.assertTrue(build.job_source_is_official("https://selcuk.edu.tr/duyuru"))
        self.assertTrue(build.job_source_is_official("https://personel.gov.tr/ilan"))
        self.assertFalse(build.job_source_is_official("https://memurobotu.com/ilan/1"))
        self.assertFalse(build.job_source_is_official("http://example.gov.tr/ilan"))
        self.assertFalse(build.job_source_is_official("https://example.com/ilan"))

    def test_zero_vacancy_is_not_mislabeled_as_missing(self):
        self.assertEqual(build.job_vacancy_label({"vacancy_count": 0}), "0")
        self.assertEqual(build.job_vacancy_label({"vacancy_count": None}), "Belirtilmemiş")

    def test_card_search_includes_ai_summary_and_card_has_application_period(self):
        card = build.job_card({
            "id": 81, "title": "Bilişim Personeli", "institution": "Örnek Üniversite",
            "description": "Orijinal açıklama", "ai_readable_content": "Siber güvenlik uzmanı",
            "application_start_date": "2026-12-01", "application_end_date": "2026-12-15",
            "source_url": "https://example.edu.tr/ilan",
        })
        match = re.search(r'data-search="([^"]*)"', card)
        self.assertIn("siber guvenlik uzmani", html.unescape(match.group(1)))
        self.assertIn("01.12.2026 – 15.12.2026", card)

    def test_detail_summary_does_not_replace_original_announcement(self):
        source = Path(build.__file__).read_text(encoding="utf-8")
        self.assertIn("original_markup", source)
        self.assertIn('Orijinal ilan açıklamasını göster', source)
        self.assertIn('KAMUPUSULA AKILLI ÖZET', source)

    def test_kpss_and_department_facts_can_be_extracted_from_source_text(self):
        job = {"description": "Adayların KPSS P3 puanından en az 70 almış olması gerekir. Bilgisayar Mühendisliği bölümünden mezun olmak şarttır."}
        self.assertEqual(build.job_kpss_label(job), "P3")
        self.assertEqual(build.job_kpss_min_score(job), "En az 70")
        self.assertIn("Bilgisayar Mühendisliği", build.job_department_label(job))


    def test_education_and_age_are_extracted_from_original_announcement(self):
        job = {"description": "Lisans mezunu olmak gerekir. Adayların 35 yaşını doldurmamış olması şarttır."}
        self.assertEqual(build.job_education(job), "Lisans")
        self.assertIn("35 yaş", build.job_age_limit(job))

    def test_kpss_default_score_for_candidates_without_document_is_extracted(self):
        job = {
            "ai_readable_content": "KPSS puanı olmayan veya belge ibraz etmeyen adayın KPSS puanı 70 olarak dikkate alınır."
        }
        self.assertEqual(build.job_kpss_min_score(job), "Belirtilmemiş")

    def test_kpss_success_average_is_not_misread_as_application_minimum(self):
        job = {
            "ai_readable_content": (
                "2026 KPSS P3 puan türünde asgari 80 puan almış olmak gerekir. "
                "Başarı için KPSS puanı ile sözlü sınav puanının aritmetik ortalaması en az 70 olmalıdır."
            ),
            "eligibility_rules": {"kpss_score_types": ["P3"], "kpss_min_score": 70},
        }
        self.assertEqual(build.job_kpss_min_score(job), "En az 80")

    def test_source_text_helper_includes_full_pdf_notice_content(self):
        job = {
            "description": "Kısa ilan özeti",
            "ai_readable_content": "KPSS P3 puanının en az 70 olması gerekir.",
            "requirements": "Lisans mezunu olmak",
            "application_method": "Online başvuru",
        }
        text_value = build.job_source_text(job)
        self.assertIn("Kısa ilan özeti", text_value)
        self.assertIn("KPSS P3 puanının en az 70 olması gerekir.", text_value)
        self.assertIn("Lisans mezunu olmak", text_value)
        self.assertIn("Online başvuru", text_value)
        self.assertEqual(build.job_kpss_min_score(job), "En az 70")





    def test_ai_summary_html_renders_sections_and_escapes_markup(self):
        markup = build.ai_summary_html("## Başvuru takvimi\n- Başlangıç: 10.12.2026\n- Bitiş: 20.12.2026\n<script>alert(1)</script>")
        self.assertIn("<h3>Başvuru takvimi</h3>", markup)
        self.assertIn("<ul><li>Başlangıç: 10.12.2026</li><li>Bitiş: 20.12.2026</li></ul>", markup)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", markup)
        self.assertNotIn("<script>", markup)

    def test_listing_card_prefers_verified_official_source_and_adds_new_facts(self):
        job = {
            "id": 12,
            "title": "Büro Personeli Alımı",
            "institution": "Örnek Belediye",
            "source_url": "https://memurobotu.com/ilan/12",
            "source_links": [{"source_url": "https://ornek.bel.tr/duyuru/12", "source_name": "Resmî kurum kaynağı"}],
            "eligibility_rules": {"kpss_year": "2024", "driving_license": ["B"], "gender": "Kadın"},
        }
        card = build.job_card(job)
        self.assertIn("https://ornek.bel.tr/duyuru/12", card)
        self.assertIn("KPSS yılı", card)
        self.assertIn("Ehliyet", card)
        self.assertIn("Cinsiyet", card)
        self.assertIn("Resmî kurum sayfası doğrulandı", card)

    def test_career_distributions_show_actual_percentages_and_checklist_meter(self):
        markup = build.homepage_experience_panel([
            {"title": "Lisans ilanı", "institution": "Kurum A", "city": "Ankara",
             "recruitment_type": "Sözleşmeli Personel", "eligibility_rules": {"education_levels": ["Lisans"]}},
            {"title": "Lise ilanı", "institution": "Kurum B", "city": "İzmir",
             "recruitment_type": "İşçi", "eligibility_rules": {"education_levels": ["Lise"]}},
        ])
        self.assertIn('class="career-bar-percent">50%</small>', markup)
        self.assertIn('class="candidate-progress-meter"', markup)
        self.assertIn('data-check-percent>0%</strong>', markup)
        checklist = build.application_checklist_markup()
        self.assertIn('role="progressbar"', checklist)
        self.assertIn('data-check-progress-bar', checklist)

    def test_dynamic_listing_detail_uses_accessible_accordions_and_deadline_pairs(self):
        source = (Path(__file__).resolve().parent / "dynamic-detail.js").read_text(encoding="utf-8")
        self.assertIn("detail-accordion-summary", source)
        self.assertIn("inlineDeadline", source)
        self.assertIn("source-detail-pair", source)
        self.assertIn("displayValue", source)
        legacy = (Path(__file__).resolve().parent / "live-detail.js").read_text(encoding="utf-8")
        self.assertIn("function makeDisclosure", legacy)
        self.assertIn("detail-accordion-body", legacy)
        css = (Path(__file__).resolve().parent / "design.css").read_text(encoding="utf-8")
        self.assertIn("#live-source-cards details.source-detail-card", css)
        self.assertIn(".career-bar-percent", css)


if __name__ == "__main__":
    unittest.main()
