import unittest
from pathlib import Path

from checker import ClaimResult, check


EXAMPLES = Path(__file__).resolve().parent / "examples"
REFERENCE = (EXAMPLES / "reference.txt").read_text(encoding="utf-8")
RETURN_RULE, PAYMENT_RULE, SHIPPING_RULE = REFERENCE.splitlines()


def read_example(name):
    return (EXAMPLES / name).read_text(encoding="utf-8").strip()


class CheckerTests(unittest.TestCase):
    def test_example_verdicts_and_evidence(self):
        cases = (
            ("01-supported.txt", "supported", RETURN_RULE),
            ("02-not-supported.txt", "not_supported", None),
            ("03-partial.txt", "partial", PAYMENT_RULE),
            ("04-contradicts.txt", "contradicted", RETURN_RULE),
            ("05-off-topic.txt", "not_supported", None),
            ("06-negation.txt", "contradicted", SHIPPING_RULE),
        )
        for name, verdict, evidence in cases:
            with self.subTest(example=name):
                answer = read_example(name)
                self.assertEqual(
                    check(REFERENCE, answer).claims, (ClaimResult(answer, verdict, evidence),)
                )

    def test_known_limitation_synonym_paraphrase_is_missed(self):
        # Same meaning as PAYMENT_RULE, but too few shared words for this checker.
        answer = read_example("07-known-limitation.txt")
        self.assertEqual(check(REFERENCE, answer).claims, (ClaimResult(answer, "not_supported", None),))

    def test_splits_claims_and_lists_omitted_facts(self):
        answer = f"{read_example('01-supported.txt')} {read_example('04-contradicts.txt')}"
        result = check(REFERENCE, answer)
        self.assertEqual([claim.verdict for claim in result.claims], ["supported", "contradicted"])
        self.assertEqual(result.omitted_facts, (PAYMENT_RULE, SHIPPING_RULE))
        contradicted_answer = read_example("04-contradicts.txt")
        self.assertEqual(
            check(REFERENCE, contradicted_answer).omitted_facts, tuple(REFERENCE.splitlines())
        )

    def test_amount_conflicts_require_the_same_unit(self):
        same_unit = check("30 days.", "14 days.")
        different_unit = check(REFERENCE, "Unopened items can be returned within 30 weeks.")
        self.assertEqual(same_unit.claims[0].verdict, "contradicted")
        self.assertEqual(different_unit.claims[0].verdict, "partial")

    def test_matching_amount_breaks_a_word_overlap_tie(self):
        holiday_rule = "Unopened items can be returned within 60 days."
        result = check(f"{RETURN_RULE} {holiday_rule}", holiday_rule)
        self.assertEqual(result.claims, (ClaimResult(holiday_rule, "supported", holiday_rule),))

    def test_equivalent_amount_formats(self):
        rate = check("The fee is 2.5%.", "The fee is 2.50 percent.")
        duration = check("Orders are stored for 1,000 hours.", "Orders are stored for 1000 hours.")
        self.assertEqual(rate.claims[0].verdict, "supported")
        self.assertEqual(duration.claims[0].verdict, "supported")

    def test_negation_with_contraction(self):
        answer = "We don’t refund shipping fees."
        self.assertEqual(check(REFERENCE, answer).claims, (ClaimResult(answer, "supported", SHIPPING_RULE),))

    def test_empty_input(self):
        answer = read_example("01-supported.txt")
        self.assertEqual(check("", answer).claims, (ClaimResult(answer, "not_supported", None),))
        self.assertEqual(check(REFERENCE, "").omitted_facts, tuple(REFERENCE.splitlines()))
