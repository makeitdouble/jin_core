import unittest
from types import SimpleNamespace

from runtime.LT_context_budget import (
    calculate_lt_context_fact_limit,
    limit_long_term_memory_context,
)


class LTContextBudgetTests(unittest.TestCase):
    def test_fact_limit_is_full_below_half_and_one_at_ninety_percent(self):
        self.assertEqual(
            calculate_lt_context_fact_limit(
                total_facts=10,
                used_tokens_without_lt=4999,
                context_window=10000,
            ),
            10,
        )
        self.assertEqual(
            calculate_lt_context_fact_limit(
                total_facts=10,
                used_tokens_without_lt=5000,
                context_window=10000,
            ),
            10,
        )
        self.assertEqual(
            calculate_lt_context_fact_limit(
                total_facts=10,
                used_tokens_without_lt=7000,
                context_window=10000,
            ),
            6,
        )
        self.assertEqual(
            calculate_lt_context_fact_limit(
                total_facts=10,
                used_tokens_without_lt=9000,
                context_window=10000,
            ),
            1,
        )

    def test_unknown_window_keeps_historical_all_facts_behavior(self):
        self.assertEqual(
            calculate_lt_context_fact_limit(
                total_facts=17,
                used_tokens_without_lt=999999,
                context_window=0,
            ),
            17,
        )

    def test_selection_uses_last_mention_but_preserves_existing_prompt_order(self):
        context = SimpleNamespace(
            runtime_long_term_memory_store={
                "facts": [
                    {
                        "id": "F1",
                        "last_mentioned_at": "2026-09-13T12:00:00Z",
                    },
                    {
                        "id": "F2",
                        "last_mentioned_at": "2026-09-11T12:00:00Z",
                    },
                    {
                        "id": "F3",
                        "last_mentioned_at": "2026-09-12T12:00:00Z",
                    },
                ],
            },
        )
        prompt = "\n".join([
            "before",
            "<LONG_TERM_MEMORY>",
            "three: value [ id: F3 ]",
            "two: value [ id: F2 ]",
            "one: value [ id: F1 ]",
            "</LONG_TERM_MEMORY>",
            "after",
        ])

        limited = limit_long_term_memory_context(
            context=context,
            system_prompt=prompt,
            fact_limit=2,
        )

        self.assertIn("[ id: F3 ]", limited)
        self.assertNotIn("[ id: F2 ]", limited)
        self.assertIn("[ id: F1 ]", limited)
        self.assertLess(
            limited.index("[ id: F3 ]"),
            limited.index("[ id: F1 ]"),
        )


    def test_focus_survives_budget_and_strongest_wins_when_only_one_fits(self):
        context = SimpleNamespace(
            runtime_memory_attention_lt_focus_ids=["F2", "F3"],
            runtime_long_term_memory_store={"facts": [
                {"id": "F1", "last_mentioned_at": "2026-11-30T12:00:00Z"},
                {"id": "F2", "last_mentioned_at": "2026-09-01T12:00:00Z"},
                {"id": "F3", "last_mentioned_at": "2026-10-01T12:00:00Z"},
            ]},
        )
        prompt = "<LONG_TERM_MEMORY>\nsecond [ id: F2 ]\nthird [ id: F3 ]\nfirst [ id: F1 ]\n</LONG_TERM_MEMORY>"
        for limit, expected in [(1, ["F2"]), (2, ["F2", "F3"]), (3, ["F2", "F3", "F1"])]:
            with self.subTest(limit=limit):
                result = limit_long_term_memory_context(context=context, system_prompt=prompt, fact_limit=limit)
                from runtime.LT_context_budget import get_lt_context_fact_ids
                self.assertEqual(get_lt_context_fact_ids(result), expected)

    def test_missing_focus_falls_back_to_recency(self):
        context = SimpleNamespace(
            runtime_memory_attention_lt_focus_ids=["F99"],
            runtime_long_term_memory_store={"facts": [
                {"id": "F1", "last_mentioned_at": "2026-11-30T12:00:00Z"},
                {"id": "F2", "last_mentioned_at": "2026-09-01T12:00:00Z"},
            ]},
        )
        prompt = "<LONG_TERM_MEMORY>\nold [ id: F2 ]\nnew [ id: F1 ]\n</LONG_TERM_MEMORY>"
        result = limit_long_term_memory_context(context=context, system_prompt=prompt, fact_limit=1)
        self.assertIn("[ id: F1 ]", result)
        self.assertNotIn("[ id: F2 ]", result)


if __name__ == "__main__":
    unittest.main()
