import unittest
from datetime import date

from src.vaccine_assistant import VaccineAssistant


class AssistantTests(unittest.TestCase):
    def setUp(self):
        self.bot = VaccineAssistant()
        self.bot.session.birth_date = date(2025, 1, 1)
        self.bot.session.child_name = "Asha"

    def test_due_calculation(self):
        self.assertTrue(any(item["name"] == "DTaP" and item["dose"] == "1" for item in self.bot.due(date(2025, 3, 10))))

    def test_record_requires_confirmation(self):
        answer = self.bot.reply("DTaP dose 1 on 2025-03-02")
        self.assertIn("replying yes", answer)
        self.assertFalse(self.bot.session.doses)
        self.bot.reply("yes")
        self.assertEqual(self.bot.session.doses[("DTaP", "1")], date(2025, 3, 2))

    def test_correction_replaces_date_after_confirmation(self):
        self.bot.session.doses[("DTaP", "1")] = date(2025, 3, 2)
        self.bot.reply("DTaP dose 1 on 2025-03-03")
        self.bot.reply("yes")
        self.assertEqual(self.bot.session.doses[("DTaP", "1")], date(2025, 3, 3))

    def test_unknown_vaccine_is_rejected(self):
        self.assertIn("isn't in this sample schedule", self.bot.reply("MMR dose 1 on 2025-03-01"))

    def test_unknown_vaccine_variants_are_rejected(self):
        self.assertIn("isn't in this sample schedule", self.bot.reply("Varicella 2 on 2025-03-01"))

    def test_correction_confirmation_commits_proposed_value(self):
        self.bot.session.doses[("DTaP", "1")] = date(2025, 3, 2)
        prompt = self.bot.reply("DTaP dose 1 on 2025-03-05")
        self.assertIn("from 2025-03-02 to 2025-03-05", prompt)
        self.bot.reply("yes")
        self.assertEqual(self.bot.session.doses[("DTaP", "1")], date(2025, 3, 5))

    def test_contextual_correction_uses_previous_dose(self):
        self.bot.reply("DTaP dose 1 on 2025-03-02")
        self.bot.reply("yes")
        answer = self.bot.reply("change it to 2025-03-05 instead")
        self.assertIn("from 2025-03-02 to 2025-03-05", answer)
        self.bot.reply("yes")
        self.assertEqual(self.bot.session.doses[("DTaP", "1")], date(2025, 3, 5))

    def test_ambiguous_correction_asks_for_dose(self):
        answer = self.bot.reply("change it to 2025-03-05 instead")
        self.assertIn("Which vaccine and dose", answer)
        self.assertFalse(self.bot.session.doses)

    def test_mock_service_failure_preserves_pending_change_for_retry(self):
        self.bot.reply("DTaP dose 1 on 2025-03-02")
        self.bot.service.fail_next_write = True
        answer = self.bot.reply("yes")
        self.assertIn("No dose was saved", answer)
        self.assertFalse(self.bot.session.doses)
        self.bot.reply("yes")
        self.assertEqual(self.bot.session.doses[("DTaP", "1")], date(2025, 3, 2))

    def test_correction_recalculates_next_dose_eligibility(self):
        self.bot.session.doses[("DTaP", "1")] = date(2025, 5, 1)
        self.assertIn("2", [item["dose"] for item in self.bot.due(date(2025, 5, 29)) if item["name"] == "DTaP"])
        self.bot.reply("DTaP dose 1 on 2025-06-10")
        self.bot.reply("yes")
        self.assertNotIn("2", [item["dose"] for item in self.bot.due(date(2025, 6, 30)) if item["name"] == "DTaP"])
        self.assertIn("2", [item["dose"] for item in self.bot.due(date(2025, 7, 8)) if item["name"] == "DTaP"])

    def test_dose_cannot_precede_schedule_age(self):
        answer = self.bot.reply("DTaP dose 1 on 2025-02-01")
        self.assertIn("cannot be recorded before 2025-03-02", answer)

    def test_later_dose_requires_previous_dose(self):
        answer = self.bot.reply("DTaP dose 2 on 2025-05-10")
        self.assertIn("Please record DTaP dose 1", answer)

    def test_correction_rejects_conflict_with_recorded_later_dose(self):
        self.bot.session.doses[("DTaP", "1")] = date(2025, 3, 2)
        self.bot.session.doses[("DTaP", "2")] = date(2025, 5, 1)
        answer = self.bot.reply("DTaP dose 1 on 2025-04-20")
        self.assertIn("conflicts with the recorded history", answer)
        self.assertEqual(self.bot.session.doses[("DTaP", "1")], date(2025, 3, 2))

    def test_birth_date_change_rejects_invalid_history(self):
        self.bot.session.doses[("DTaP", "1")] = date(2025, 3, 2)
        answer = self.bot.reply("born 2025-02-01")
        self.assertIn("birth date is unchanged", answer)
        self.assertEqual(self.bot.session.birth_date, date(2025, 1, 1))

    def test_future_dose_rejected(self):
        self.assertIn("not in the future", self.bot.reply("DTaP dose 1 on 2099-01-01"))

    def test_bad_date_rejected(self):
        self.assertIn("couldn't read", self.bot.reply("DTaP dose 1 on 2025-99-99"))

    def test_no_due_when_all_due_doses_recorded(self):
        self.bot.session.doses.update({(x["name"], x["dose"]): date(2025, 3, 2) for x in self.bot.schedule["vaccines"] if x["due_age_days"] <= 60})
        self.assertFalse(self.bot.due(date(2025, 2, 1)))


if __name__ == "__main__":
    unittest.main()
