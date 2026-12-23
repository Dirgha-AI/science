import json
import unittest

from dirgha_science.metering import (
    MeterReading,
    ProviderUsage,
    cross_check_budget,
    estimated_reading,
    parse_provider_response,
    parse_provider_usage,
    unmetered_budget,
)


class ParseProviderUsageTests(unittest.TestCase):
    def test_parse_valid_log_line(self):
        text = 'starting\n{"tokens": 1234, "usd": 0.56}\ndone\n'
        reading = parse_provider_usage(text)
        self.assertEqual(reading, MeterReading(tokens=1234, usd=0.56, source="provider-log"))

    def test_parse_takes_last_matching_line(self):
        text = '{"tokens": 1, "usd": 0.1}\n{"tokens": 2}\nnot json\n'
        reading = parse_provider_usage(text)
        self.assertEqual(reading.tokens, 2)
        self.assertEqual(reading.usd, 0.0)
        self.assertEqual(reading.usd_source, "not-reported")

    def test_parse_absent_or_garbage_returns_none(self):
        self.assertIsNone(parse_provider_usage(""))
        self.assertIsNone(parse_provider_usage("no json here\n{\"other\": 1}\n"))
        self.assertIsNone(parse_provider_usage('{"tokens": "lots", "usd": "free"}'))


class ParseProviderResponseTests(unittest.TestCase):
    def test_openai_usage_block_is_verified_with_exact_counts(self):
        body = json.dumps({
            "id": "chatcmpl-1",
            "model": "gpt-4o-mini-2024-07-18",
            "choices": [{"index": 0, "message": {"role": "assistant", "content": "hi"}}],
            "usage": {
                "prompt_tokens": 1000,
                "completion_tokens": 200,
                "total_tokens": 1200,
                "prompt_tokens_details": {"cached_tokens": 256},
                "completion_tokens_details": {"reasoning_tokens": 0},
            },
        })
        report = parse_provider_response(body)
        self.assertTrue(report.verified)
        self.assertIsNone(report.reason)
        reading = report.reading
        self.assertEqual(reading.tokens, 1200)
        self.assertEqual(reading.prompt_tokens, 1000)
        self.assertEqual(reading.completion_tokens, 200)
        self.assertEqual(reading.reasoning_tokens, 0)
        self.assertEqual(reading.cached_tokens, 256)
        self.assertEqual(reading.total_tokens, 1200)
        self.assertEqual(reading.model, "gpt-4o-mini-2024-07-18")
        self.assertEqual(reading.source, "provider-usage")
        self.assertEqual(reading.usd, 0.0)
        self.assertEqual(reading.usd_source, "not-reported")

        metered = cross_check_budget(1000, 0.0, report)
        self.assertTrue(metered["meter_verified"])
        self.assertIsNone(metered["meter_reason"])
        self.assertEqual(metered["tokens"], 1200)
        self.assertEqual(metered["prompt_tokens"], 1000)
        self.assertEqual(metered["completion_tokens"], 200)
        self.assertEqual(metered["cached_tokens"], 256)
        self.assertEqual(metered["model"], "gpt-4o-mini-2024-07-18")
        self.assertFalse(metered["claim_match"])
        self.assertAlmostEqual(metered["discrepancy_pct"], 20.0)

    def test_response_without_usage_block_is_unverified_with_reason(self):
        body = json.dumps({"model": "gpt-4o-mini", "choices": [{"index": 0}]})
        report = parse_provider_response(body)
        self.assertFalse(report.verified)
        self.assertIsNone(report.reading)
        self.assertEqual(report.reason, "provider returned no usage block")

        claimed = cross_check_budget(1750, 0.42, report)
        self.assertFalse(claimed["meter_verified"])
        self.assertEqual(claimed["meter_reason"], "provider returned no usage block")
        self.assertEqual(claimed["tokens"], 1750)
        self.assertEqual(claimed["usd"], 0.42)
        self.assertEqual(claimed["token_source"], "worker-self-reported")
        self.assertEqual(claimed["usd_source"], "worker-self-reported")
        self.assertIsNone(claimed["claim_match"])
        self.assertIsNone(claimed["discrepancy_pct"])

    def test_malformed_usage_block_is_not_silently_zero(self):
        body = json.dumps({
            "model": "gpt-4o-mini",
            "usage": {"prompt_tokens": "lots", "completion_tokens": "many"},
        })
        report = parse_provider_response(body)
        self.assertFalse(report.verified)
        self.assertIsNone(report.reading)
        self.assertTrue(report.reason.startswith("provider usage block malformed:"))
        self.assertIn("prompt_tokens", report.reason)

        claimed = cross_check_budget(1750, 0.42, report)
        self.assertFalse(claimed["meter_verified"])
        self.assertEqual(claimed["meter_reason"], report.reason)
        self.assertEqual(claimed["tokens"], 1750)
        self.assertEqual(claimed["usd"], 0.42)

    def test_empty_usage_block_reports_no_token_counts(self):
        report = parse_provider_response({"id": "x", "usage": {}})
        self.assertFalse(report.verified)
        self.assertIsNone(report.reading)
        self.assertEqual(report.reason, "provider usage block carried no token counts")

    def test_anthropic_shape_derives_total(self):
        report = parse_provider_response({
            "model": "claude-3-5-sonnet-20241022",
            "usage": {
                "input_tokens": 12,
                "output_tokens": 34,
                "cache_read_input_tokens": 5,
            },
        })
        reading = report.reading
        self.assertTrue(report.verified)
        self.assertEqual(reading.prompt_tokens, 12)
        self.assertEqual(reading.completion_tokens, 34)
        self.assertEqual(reading.cached_tokens, 5)
        self.assertEqual(reading.total_tokens, 46)
        self.assertEqual(reading.tokens, 46)

    def test_opencode_session_shape(self):
        report = parse_provider_response({
            "model": "opencode/subq-savant-1.4-free",
            "sessionID": "ses_1",
            "tokens": {
                "input": 1521736,
                "output": 8437,
                "reasoning": 29922,
                "cache": {"read": 768, "write": 0},
            },
            "estimated_tokens": 1708995,
        })
        reading = report.reading
        self.assertTrue(report.verified)
        self.assertEqual(reading.prompt_tokens, 1521736)
        self.assertEqual(reading.completion_tokens, 8437)
        self.assertEqual(reading.reasoning_tokens, 29922)
        self.assertEqual(reading.cached_tokens, 768)
        self.assertEqual(reading.total_tokens, 1530173)
        self.assertEqual(reading.tokens, 1530173)
        self.assertEqual(reading.model, "opencode/subq-savant-1.4-free")

    def test_provider_cost_field_is_used_verbatim(self):
        report = parse_provider_response({
            "model": "openrouter/anthropic/claude-3.5-sonnet",
            "usage": {
                "prompt_tokens": 900,
                "completion_tokens": 100,
                "total_tokens": 1000,
                "cost": 0.0123,
            },
        })
        reading = report.reading
        self.assertTrue(report.verified)
        self.assertAlmostEqual(reading.usd, 0.0123)
        self.assertEqual(reading.usd_source, "provider-reported")
        metered = cross_check_budget(1000, 0.02, report)
        self.assertTrue(metered["meter_verified"])
        self.assertAlmostEqual(metered["usd"], 0.0123)
        self.assertEqual(metered["usd_source"], "provider-reported")
        self.assertTrue(metered["claim_match"])

    def test_sse_stream_uses_final_usage_chunk(self):
        stream = "\n".join([
            'data: {"id": "chatcmpl-2", "model": "gpt-4o-mini", "choices": [{"delta": {"content": "hi"}}], "usage": null}',
            'data: {"id": "chatcmpl-2", "model": "gpt-4o-mini", "choices": [{"delta": {}}]}',
            'data: {"id": "chatcmpl-2", "model": "gpt-4o-mini", "choices": [], "usage": {"prompt_tokens": 7, "completion_tokens": 3, "total_tokens": 10}}',
            "data: [DONE]",
            "",
        ])
        report = parse_provider_response(stream)
        self.assertTrue(report.verified)
        self.assertEqual(report.reading.tokens, 10)
        self.assertEqual(report.reading.prompt_tokens, 7)
        self.assertEqual(report.reading.completion_tokens, 3)
        self.assertEqual(report.reading.model, "gpt-4o-mini")

    def test_flat_top_level_counts_are_read(self):
        report = parse_provider_response({"model": "m", "prompt_tokens": 4, "completion_tokens": 6})
        self.assertTrue(report.verified)
        self.assertEqual(report.reading.total_tokens, 10)

    def test_unusable_payloads_report_a_reason(self):
        self.assertEqual(
            parse_provider_response("").reason, "no JSON in provider response"
        )
        self.assertEqual(
            parse_provider_response("not json at all\n").reason,
            "no JSON in provider response",
        )
        self.assertEqual(
            parse_provider_response({"usage": "lots"}).reason,
            "provider usage block is not an object",
        )

    def test_response_body_accepts_bytes(self):
        body = json.dumps({"usage": {"prompt_tokens": 1, "completion_tokens": 1}}).encode()
        report = parse_provider_response(body)
        self.assertTrue(report.verified)
        self.assertEqual(report.reading.tokens, 2)


class CrossCheckBudgetTests(unittest.TestCase):
    def test_match_is_verified(self):
        provider = MeterReading(tokens=1005, usd=0.50, source="provider-log")
        result = cross_check_budget(1000, 0.50, provider)
        self.assertEqual(result["tokens"], 1005)
        self.assertEqual(result["usd"], 0.50)
        self.assertEqual(result["token_source"], "provider-metered")
        self.assertTrue(result["meter_verified"])
        self.assertTrue(result["claim_match"])
        self.assertAlmostEqual(result["discrepancy_pct"], 0.5)

    def test_mismatch_is_still_metered_but_claim_does_not_match(self):
        provider = MeterReading(tokens=1500, usd=0.75, source="provider-log")
        result = cross_check_budget(1000, 0.50, provider)
        self.assertEqual(result["tokens"], 1500)
        self.assertEqual(result["usd"], 0.75)
        self.assertEqual(result["token_source"], "provider-metered")
        self.assertTrue(result["meter_verified"])
        self.assertFalse(result["claim_match"])
        self.assertAlmostEqual(result["discrepancy_pct"], 50.0)

    def test_absent_provider_is_self_reported_unverified(self):
        result = cross_check_budget(1000, 0.50, None)
        self.assertEqual(result["tokens"], 1000)
        self.assertEqual(result["usd"], 0.50)
        self.assertEqual(result["token_source"], "worker-self-reported")
        self.assertFalse(result["meter_verified"])
        self.assertEqual(result["meter_reason"], "provider returned no usage block")
        self.assertIsNone(result["discrepancy_pct"])
        self.assertIsNone(result["claim_match"])

    def test_estimate_is_never_verified(self):
        estimate = estimated_reading(1200, 0.02, model="gpt-4o-mini")
        result = cross_check_budget(1200, 0.02, estimate)
        self.assertFalse(result["meter_verified"])
        self.assertEqual(result["token_source"], "estimated")
        self.assertEqual(result["tokens"], 1200)
        self.assertEqual(result["usd_source"], "estimated")
        self.assertIn("estimated from price table", result["meter_reason"])
        self.assertIsNone(result["claim_match"])

    def test_unmetered_budget_names_the_reason(self):
        result = unmetered_budget("no provider call: deterministic CPU worker")
        self.assertEqual(result["tokens"], 0)
        self.assertEqual(result["usd"], 0.0)
        self.assertFalse(result["meter_verified"])
        self.assertEqual(result["meter_reason"], "no provider call: deterministic CPU worker")
        self.assertEqual(result["token_source"], "worker-self-reported")
        self.assertIsNone(result["claim_match"])

    def test_unverified_reading_object_keeps_its_reason(self):
        led = MeterReading(tokens=10, usd=0.0, source="provider-log", reason="log line predates metering")
        result = cross_check_budget(10, 0.0, led)
        self.assertFalse(result["meter_verified"])
        self.assertEqual(result["meter_reason"], "log line predates metering")
        self.assertEqual(result["token_source"], "unverified-provider-log")

    def test_provider_usage_object_is_accepted(self):
        report = ProviderUsage(MeterReading(tokens=1000, usd=0.0, source="provider-usage"))
        result = cross_check_budget(1000, 0.0, report)
        self.assertTrue(result["meter_verified"])
        self.assertTrue(result["claim_match"])

    def test_wrong_provider_type_raises(self):
        with self.assertRaises(TypeError):
            cross_check_budget(1, 0.0, {"tokens": 1})  # type: ignore[arg-type]


if __name__ == "__main__":
    unittest.main()
