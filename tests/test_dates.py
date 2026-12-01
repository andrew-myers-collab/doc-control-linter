import unittest
from datetime import date

import helpers  # noqa: F401
from dclint.dates import add_months, days_left, review_due, review_state


class DateTests(unittest.TestCase):
    def test_clamp_to_month_end(self):
        self.assertEqual(add_months(date(2024, 1, 31), 1), date(2024, 2, 29))
        self.assertEqual(add_months(date(2025, 1, 31), 1), date(2025, 2, 28))

    def test_year_rollover_and_long_cycle(self):
        self.assertEqual(add_months(date(2025, 11, 15), 3), date(2026, 2, 15))
        self.assertEqual(review_due(date(2023, 1, 15), 24), date(2025, 1, 15))

    def test_leap_day(self):
        self.assertEqual(add_months(date(2024, 2, 29), 12), date(2025, 2, 28))
        self.assertEqual(add_months(date(2024, 2, 29), 48), date(2028, 2, 29))

    def test_days_left_sign(self):
        self.assertEqual(days_left(date(2026, 3, 20), date(2026, 3, 1)), 19)
        self.assertEqual(days_left(date(2025, 1, 15), date(2026, 3, 1)), -410)

    def test_window_edges(self):
        self.assertEqual(review_state(-1, 30), "overdue")
        self.assertEqual(review_state(0, 30), "soon")
        self.assertEqual(review_state(30, 30), "soon")
        self.assertIsNone(review_state(31, 30))


if __name__ == "__main__":
    unittest.main()
