import unittest

from agent.tools import search_clinical_trials


class SearchClinicalTrialsTests(unittest.TestCase):
    def test_kras_class_does_not_include_checkpoint_trials(self):
        result = search_clinical_trials.invoke({"indication": "kras g12c nsclc"})

        self.assertIn("NCT03785249", result)
        self.assertIn("NCT03600883", result)
        self.assertNotIn("Pembrolizumab", result)
        self.assertNotIn("NCT02142738", result)

    def test_cdk_class_does_not_include_parp_trials(self):
        result = search_clinical_trials.invoke(
            {"indication": "cdk4/6 breast cancer", "phase": "Phase III"}
        )

        self.assertNotIn("Olaparib", result)
        self.assertNotIn("NCT02000622", result)


if __name__ == "__main__":
    unittest.main()
