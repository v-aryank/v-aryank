import datetime as dt
import unittest
import xml.etree.ElementTree as ET
from scripts.generate_streak import calculate, render, range_label


def day(value):
    return dt.date.fromisoformat(value)


class StreakTests(unittest.TestCase):
    def test_current_grace_and_longest(self):
        days = {day(k): v for k, v in {
            "2026-03-16": 2, "2026-03-17": 1, "2026-03-18": 1,
            "2026-03-19": 1, "2026-03-20": 1,
            "2026-09-26": 1, "2026-09-27": 3, "2026-09-29": 9,
        }.items()}
        total, current, longest, first = calculate(days, day("2026-09-28"))
        self.assertEqual(total, 10)
        self.assertEqual(current, (2, day("2026-09-26"), day("2026-09-27")))
        self.assertEqual(longest, (5, day("2026-03-16"), day("2026-03-20")))
        self.assertEqual(first, day("2026-03-16"))

    def test_gap_and_year_boundary(self):
        days = {day("2025-12-31"): 1, day("2026-01-01"): 1}
        _, current, longest, _ = calculate(days, day("2026-01-03"))
        self.assertEqual(current[0], 0)
        self.assertEqual(longest[0], 2)
        self.assertEqual(range_label(*longest[1:]), "Dec 31, 2025 - Jan 1, 2026")

    def test_empty_and_svg(self):
        today = day("2026-01-01")
        self.assertEqual(calculate({}, today)[0], 0)
        svg = ET.fromstring(render("example", {}, today))
        self.assertEqual(svg.attrib["viewBox"], "0 0 495 195")
        self.assertIn("No contributions", "".join(svg.itertext()))

    def test_active_today(self):
        days = {day("2026-01-01"): 1, day("2026-01-02"): 1}
        self.assertEqual(calculate(days, day("2026-01-02"))[1][0], 2)


if __name__ == "__main__":
    unittest.main()
