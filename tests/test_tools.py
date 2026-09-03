import unittest

from agent.tools import lookup_drug_interactions


class LookupDrugInteractionsTests(unittest.TestCase):
    def test_cdk_class_expands_to_curated_member_records(self):
        result = lookup_drug_interactions.invoke(
            {"drug_a": "CDK4/6 inhibitors", "drug_b": "CYP3A4 inhibitor"}
        )

        self.assertIn("Ribociclib", result)
        self.assertIn("Palbociclib", result)
        self.assertNotIn("LOOKUP_FAILED", result)

    def test_missing_lookup_is_explicit_failure(self):
        result = lookup_drug_interactions.invoke(
            {"drug_a": "aspirin", "drug_b": "vitamin c"}
        )

        self.assertTrue(result.startswith("LOOKUP_FAILED: "))
        self.assertIn("No curated DDI record was found", result)
        self.assertIn("must not be presented as curated data", result)


if __name__ == "__main__":
    unittest.main()
