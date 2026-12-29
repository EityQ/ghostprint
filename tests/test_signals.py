import copy
import json
import os
import unittest

from ghostprint.signals import (
    CORRELATION_DISCOUNT, SIGNALS, analyze, format_one_in_n,
    render_text)

EXAMPLE = os.path.join(os.path.dirname(__file__), "..", "examples",
                       "synthetic-payload.json")


def synthetic():
    with open(EXAMPLE, encoding="utf-8") as handle:
        return json.load(handle)


def by_key(report):
    return dict((e["key"], e) for e in report["signals"])


class TestAnalyzeSynthetic(unittest.TestCase):
    def setUp(self):
        self.report = analyze(synthetic())

    def test_all_signals_observed(self):
        self.assertEqual(self.report["signal_count"], len(SIGNALS))
        self.assertEqual(self.report["missing_signals"], [])

    def test_entries_sorted_by_entropy_descending(self):
        bits = [e["entropy_bits"] for e in self.report["signals"]]
        self.assertEqual(bits, sorted(bits, reverse=True))

    def test_naive_sum_matches_entries(self):
        total = sum(e["entropy_bits"] for e in self.report["signals"])
        self.assertAlmostEqual(self.report["naive_entropy_bits"],
                               total, places=2)

    def test_adjusted_is_discounted_naive(self):
        self.assertAlmostEqual(
            self.report["adjusted_entropy_bits"],
            self.report["naive_entropy_bits"] * CORRELATION_DISCOUNT,
            places=2)
        self.assertLess(self.report["adjusted_entropy_bits"],
                        self.report["naive_entropy_bits"])

    def test_one_in_n_matches_adjusted_bits(self):
        expected = int(round(2 ** self.report["adjusted_entropy_bits"]))
        # rounding of bits to 2dp can shift N slightly; allow 1%
        self.assertAlmostEqual(self.report["one_in_n_estimate"],
                               expected, delta=expected * 0.01)

    def test_caveats_present_and_honest(self):
        text = " ".join(self.report["caveats"]).lower()
        self.assertIn("correlat", text)
        self.assertIn("not", text)

    def test_every_entry_has_advice_and_rationale(self):
        for entry in self.report["signals"]:
            self.assertTrue(entry["advice"])
            self.assertTrue(entry["rationale"])
            self.assertTrue(entry["value"])

    def test_standard_plugin_list_is_low_entropy(self):
        self.assertEqual(by_key(self.report)["plugins"]
                         ["entropy_bits"], 0.2)

    def test_screen_display_includes_colour_and_available(self):
        value = by_key(self.report)["screen"]["value"]
        self.assertIn("1920x1080", value)
        self.assertIn("24-bit", value)
        self.assertIn("available", value)


class TestAnalyzeEdgeCases(unittest.TestCase):
    def test_non_dict_payload_raises(self):
        with self.assertRaises(ValueError):
            analyze(["not", "a", "dict"])

    def test_empty_payload_raises(self):
        with self.assertRaises(ValueError):
            analyze({})

    def test_unknown_keys_only_raises(self):
        with self.assertRaises(ValueError):
            analyze({"something_else": 123})

    def test_partial_payload_reports_missing(self):
        report = analyze({"timezone": "Europe/Bucharest"})
        self.assertEqual(report["signal_count"], 1)
        self.assertIn("canvas_hash", report["missing_signals"])

    def test_null_and_empty_values_are_missing_not_zero(self):
        report = analyze({"timezone": "UTC", "canvas_hash": None,
                          "languages": [], "platform": ""})
        keys = by_key(report)
        self.assertIn("timezone", keys)
        self.assertNotIn("canvas_hash", keys)
        self.assertNotIn("languages", keys)
        self.assertNotIn("platform", keys)

    def test_malformed_values_are_skipped(self):
        report = analyze({"timezone": "UTC",
                          "screen_width": "wide",
                          "hardware_concurrency": "many",
                          "fonts_detected": "Arial"})
        self.assertEqual(report["signal_count"], 1)

    def test_more_languages_more_entropy_capped(self):
        one = analyze({"languages": ["en"]})
        many = analyze({"languages": ["en", "ro", "de", "fr", "es",
                                      "it", "nl", "pl"]})
        self.assertGreater(by_key(many)["languages"]["entropy_bits"],
                           by_key(one)["languages"]["entropy_bits"])
        self.assertLessEqual(by_key(many)["languages"]
                             ["entropy_bits"], 4.0)

    def test_unusual_plugin_count_identifies_more(self):
        standard = analyze({"plugin_count": 5, "mime_type_count": 2})
        legacy = analyze({"plugin_count": 14, "mime_type_count": 30})
        self.assertGreater(by_key(legacy)["plugins"]["entropy_bits"],
                           by_key(standard)["plugins"]
                           ["entropy_bits"])

    def test_short_user_agent_less_entropy(self):
        short = analyze({"user_agent": "Mozilla/5.0"})
        long = analyze(synthetic())
        self.assertLess(by_key(short)["user_agent"]["entropy_bits"],
                        by_key(long)["user_agent"]["entropy_bits"])

    def test_unusual_core_count_identifies_more(self):
        common = analyze({"hardware_concurrency": 8})
        odd = analyze({"hardware_concurrency": 28})
        self.assertGreater(
            by_key(odd)["hardware_concurrency"]["entropy_bits"],
            by_key(common)["hardware_concurrency"]["entropy_bits"])

    def test_font_entropy_scales_and_caps(self):
        few = analyze({"fonts_detected": ["Arial"]})
        many = analyze({"fonts_detected": ["F%d" % i
                                           for i in range(30)]})
        self.assertGreater(by_key(many)["fonts"]["entropy_bits"],
                           by_key(few)["fonts"]["entropy_bits"])
        self.assertLessEqual(by_key(many)["fonts"]["entropy_bits"],
                             4.5)

    def test_long_values_truncated_in_display(self):
        report = analyze({"user_agent": "X" * 500})
        self.assertLessEqual(
            len(by_key(report)["user_agent"]["value"]), 90)


class TestRenderText(unittest.TestCase):
    def test_render_contains_key_sections(self):
        text = render_text(analyze(synthetic()))
        for needle in ("fingerprint exposure report", "naive entropy",
                       "adjusted estimate", "combined uniqueness",
                       "how to read this", "reduction advice",
                       "User agent", "Canvas"):
            self.assertIn(needle, text)

    def test_render_no_color_or_emoji(self):
        text = render_text(analyze(synthetic()))
        self.assertNotIn("\x1b", text)
        self.assertTrue(all(ord(c) < 0x2500 for c in text))

    def test_format_one_in_n_small(self):
        self.assertEqual(format_one_in_n(42), "1 in 42")

    def test_format_one_in_n_rounds_to_two_sig_figs(self):
        self.assertEqual(format_one_in_n(1234567),
                         "roughly 1 in 1,200,000")


if __name__ == "__main__":
    unittest.main()
