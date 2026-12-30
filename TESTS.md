# Tests — ghostprint

Every test case in this repository, listed so anyone can see exactly what is verified. No test uses personal data: fixtures are synthetic or generated locally.

Run them yourself:

```bash
python3 -m unittest discover -s tests -t .
```

**56 tests total.**

## tests.test_cli.TestAnalyzeCommand

- `test_analyze_invalid_json_exit_1`
- `test_analyze_json_output`
- `test_analyze_missing_file_exit_1_no_traceback`
- `test_analyze_no_signals_exit_1`
- `test_analyze_synthetic_example`

## tests.test_cli.TestCliBasics

- `test_bad_port_is_usage_error`
- `test_bad_timeout_is_usage_error`
- `test_help_has_examples`
- `test_no_command_is_usage_error`
- `test_version`

## tests.test_cli.TestServeCommand

- `test_serve_bind_failure_exit_1`
- `test_serve_json`
- `test_serve_reports_and_does_not_save_by_default`
- `test_serve_save_writes_payload`
- `test_serve_timeout_exit_1`

## tests.test_server.TestCollect

- `test_invalid_json_400`
- `test_non_object_payload_400`
- `test_oversized_payload_413`
- `test_payload_without_signals_400`
- `test_post_unknown_path_404`
- `test_valid_payload_accepted_and_stored`

## tests.test_server.TestPage

- `test_binds_loopback_only`
- `test_get_root_serves_probe_page`
- `test_health_endpoint`
- `test_put_405`
- `test_security_headers_present`
- `test_unknown_path_404`

## tests.test_server.TestPageMarkup

- `test_no_external_resources`
- `test_page_collects_expected_signals`

## tests.test_server.TestWaitForPayload

- `test_returns_payload_once_posted`
- `test_timeout_returns_none`

## tests.test_signals.TestAnalyzeEdgeCases

- `test_empty_payload_raises`
- `test_font_entropy_scales_and_caps`
- `test_long_values_truncated_in_display`
- `test_malformed_values_are_skipped`
- `test_more_languages_more_entropy_capped`
- `test_non_dict_payload_raises`
- `test_null_and_empty_values_are_missing_not_zero`
- `test_partial_payload_reports_missing`
- `test_short_user_agent_less_entropy`
- `test_unknown_keys_only_raises`
- `test_unusual_core_count_identifies_more`
- `test_unusual_plugin_count_identifies_more`

## tests.test_signals.TestAnalyzeSynthetic

- `test_adjusted_is_discounted_naive`
- `test_all_signals_observed`
- `test_caveats_present_and_honest`
- `test_entries_sorted_by_entropy_descending`
- `test_every_entry_has_advice_and_rationale`
- `test_naive_sum_matches_entries`
- `test_one_in_n_matches_adjusted_bits`
- `test_screen_display_includes_colour_and_available`
- `test_standard_plugin_list_is_low_entropy`

## tests.test_signals.TestRenderText

- `test_format_one_in_n_rounds_to_two_sig_figs`
- `test_format_one_in_n_small`
- `test_render_contains_key_sections`
- `test_render_no_color_or_emoji`
