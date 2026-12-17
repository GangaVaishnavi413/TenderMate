import unittest

from eligibility import check_eligibility


class EligibilityTests(unittest.TestCase):
    def setUp(self):
        self.pages = [
            {"page": 1, "text": "Average annual turnover must be INR 50 lakh."},
            {
                "page": 2,
                "text": (
                    "The bidder must have five years of experience. "
                    "MSME bidders are exempt from EMD."
                ),
            },
        ]
        self.company = {
            "turnover": 6_000_000,
            "experience_years": 6,
            "certificates": [],
            "msme": False,
            "startup": False,
        }

    def condition(self, **overrides):
        condition = {
            "type": "turnover",
            "requirement": "Average annual turnover must be INR 50 lakh.",
            "value": "INR 50 lakh",
            "mandatory": True,
            "page": 1,
            "quote": "Average annual turnover must be INR 50 lakh.",
            "relaxation": "Not found in this document",
        }
        condition.update(overrides)
        return condition

    def test_verified_met_condition_is_eligible(self):
        result = check_eligibility([self.condition()], self.company, self.pages)

        self.assertEqual(result["verdict"], "Eligible")
        self.assertEqual(result["conditions"][0]["status"], "Met")
        self.assertTrue(result["conditions"][0]["quote_verified"])

    def test_verified_mandatory_failure_is_not_eligible(self):
        company = {**self.company, "turnover": 1_000_000}

        result = check_eligibility([self.condition()], company, self.pages)

        self.assertEqual(result["verdict"], "Not eligible")
        self.assertEqual(result["conditions"][0]["status"], "Not met")

    def test_unverified_quote_requires_verification(self):
        result = check_eligibility(
            [self.condition(quote="The bidder must have ten years.")],
            self.company,
            self.pages,
        )

        self.assertEqual(result["verdict"], "Needs verification")
        self.assertEqual(result["conditions"][0]["status"], "Verify")

    def test_unverified_optional_quote_requires_verification(self):
        result = check_eligibility(
            [self.condition(mandatory=False, quote="Not found on this page.")],
            self.company,
            self.pages,
        )

        self.assertEqual(result["verdict"], "Needs verification")

    def test_verified_optional_unknown_condition_does_not_block_eligibility(self):
        condition = self.condition(type="other", mandatory=False)

        result = check_eligibility([condition], self.company, self.pages)

        self.assertEqual(result["conditions"][0]["status"], "Verify")
        self.assertEqual(result["verdict"], "Eligible")

    def test_no_conditions_requires_verification(self):
        result = check_eligibility([], self.company, self.pages)

        self.assertEqual(result["verdict"], "Needs verification")
        self.assertTrue(result["gaps"])

    def test_missing_mandatory_flag_requires_verification(self):
        result = check_eligibility(
            [self.condition(mandatory=None)], self.company, self.pages
        )

        self.assertEqual(result["verdict"], "Needs verification")

    def test_explicit_msme_relaxation_is_applied(self):
        condition = self.condition(
            type="EMD",
            requirement="Bid security must be paid.",
            value="INR 10,000",
            quote=self.pages[0]["text"],
            relaxation="MSME bidders are exempt from EMD.",
        )
        company = {**self.company, "msme": True}

        result = check_eligibility([condition], company, self.pages)

        self.assertEqual(result["verdict"], "Eligible")
        self.assertEqual(result["conditions"][0]["status"], "Met")

    def test_relaxation_not_stated_does_not_change_failure(self):
        condition = self.condition(
            relaxation="Not found in this document",
        )
        company = {**self.company, "turnover": 1_000_000, "msme": True}

        result = check_eligibility([condition], company, self.pages)

        self.assertEqual(result["verdict"], "Not eligible")

    def test_unverified_relaxation_is_not_applied(self):
        condition = self.condition(
            relaxation="MSME bidders are exempt from turnover.",
        )
        company = {**self.company, "turnover": 1_000_000, "msme": True}

        result = check_eligibility([condition], company, self.pages)

        self.assertEqual(result["verdict"], "Not eligible")
        self.assertFalse(result["conditions"][0]["relaxation_verified"])

    def test_verified_mandatory_failure_takes_precedence(self):
        failure = self.condition(value="INR 50 lakh")
        unverified = self.condition(
            page=2,
            quote="This quote is absent.",
            type="experience",
        )
        company = {**self.company, "turnover": 1_000_000}

        result = check_eligibility([failure, unverified], company, self.pages)

        self.assertEqual(result["verdict"], "Not eligible")


if __name__ == "__main__":
    unittest.main()
