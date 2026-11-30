import unittest

from input_validation import safe_web_url, validate_feedback_form, validate_program_form


class InputValidationTests(unittest.TestCase):
    def valid_program(self):
        return {
            "pm_name": "Scholarship program",
            "pm_description": "A useful opportunity.",
            "level": "bachelor's degree",
            "pm_type": "university degree",
            "app_end_date": "2030-05-01T23:59:00Z",
            "pr_name": "Example University",
            "pr_type": "University",
            "pm_url": "https://example.org/program",
            "pr_url": "https://example.org",
        }

    def test_accepts_valid_program(self):
        fields, error = validate_program_form(self.valid_program())
        self.assertIsNone(error)
        self.assertIsNone(fields["duration"])
        self.assertEqual(fields["pm_url"], "https://example.org/program")

    def test_rejects_javascript_url(self):
        data = self.valid_program()
        data["pm_url"] = "javascript:alert(1)"
        fields, error = validate_program_form(data)
        self.assertIsNone(fields)
        self.assertIn("http:// or https://", error)

    def test_rejects_reversed_dates(self):
        data = self.valid_program()
        data["app_start_date"] = "2030-05-02"
        fields, error = validate_program_form(data)
        self.assertIsNone(fields)
        self.assertIn("start date", error)

    def test_rejects_invalid_email(self):
        fields, error = validate_feedback_form({"fb_email": "bad-address", "fb_message": "Hello"})
        self.assertIsNone(fields)
        self.assertIn("valid email", error)

    def test_accepts_feedback_without_email(self):
        fields, error = validate_feedback_form({"fb_email": "", "fb_message": "Hello"})
        self.assertIsNone(error)
        self.assertEqual(fields["fb_message"], "Hello")

    def test_safe_web_url_requires_web_scheme(self):
        self.assertIsNone(safe_web_url("data:text/html,hi"))
        self.assertEqual(safe_web_url("https://example.org"), "https://example.org")


if __name__ == "__main__":
    unittest.main()
