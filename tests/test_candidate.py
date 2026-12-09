import unittest

from prompt_operators import parse


class CandidateTests(unittest.TestCase):
    def test_scope_and_composition(self):
        first, second = parse("Keep the API!!!\nWhy??[..][verify]")
        self.assertEqual((first.importance, first.depth), (3, 0))
        self.assertEqual(second, parse("Why[verify][..]??")[0])
        self.assertEqual((second.depth, second.brevity, second.importance), (1, 2, 0))
        self.assertEqual(second.names, {"verify"})

    def test_plain_text_and_invalid_suffix(self):
        self.assertEqual(parse("Why?  ")[0].body, "Why?  ")
        for text in ("Inspect [typo]!!", "??"):
            with self.assertRaises(ValueError):
                parse(text)
