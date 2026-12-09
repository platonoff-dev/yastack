import unittest

from marks.letters import letter_for


class LetterTest(unittest.TestCase):
    def test_middle_of_bands(self):
        cases = {97: "A", 91.5: "A-", 88: "B+", 85: "B", 81: "B-", 78: "C+", 75: "C"}
        for pct, letter in cases.items():
            self.assertEqual(letter_for(pct), letter, pct)

    def test_low_grades(self):
        self.assertEqual(letter_for(71), "C-")
        self.assertEqual(letter_for(68), "D+")
        self.assertEqual(letter_for(62), "D")
        self.assertEqual(letter_for(40), "F")
        self.assertEqual(letter_for(0), "F")

    def test_extra_credit_above_100(self):
        self.assertEqual(letter_for(104), "A")


if __name__ == "__main__":
    unittest.main()
