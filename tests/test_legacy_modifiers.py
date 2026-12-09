import unittest
from itertools import permutations

from legacy_modifiers import parse


class PromptOperatorTests(unittest.TestCase):
    def test_all_six_axes(self):
        intent = parse("Review the proposal ??!![.]~~>>^^")
        self.assertEqual(intent.body, "Review the proposal")
        self.assertEqual((intent.depth, intent.care, intent.brevity,
                          intent.exploration, intent.action, intent.evidence),
                         (1, 1, 1, 1, 1, 1))

    def test_strengths_and_saturation(self):
        for glyph, axis in (("?", "depth"), ("!", "care"),
                            ("~", "exploration"), (">", "action"),
                            ("^", "evidence")):
            for count, expected in ((2, 1), (3, 2), (4, 3), (8, 3)):
                with self.subTest(glyph=glyph, count=count):
                    self.assertEqual(getattr(parse("Task " + glyph * count), axis),
                                     expected)
        for token, expected in (("[.]", 1), ("[..]", 2), ("[...]", 3)):
            self.assertEqual(parse("Task " + token).brevity, expected)

    def test_order_and_spacing_do_not_matter(self):
        expected = parse("Task ?? !! [..] ~~ >> ^^")
        tokens = ("??", "!!", "[..]", "~~", ">>", "^^")
        for order in permutations(tokens):
            self.assertEqual(parse("Task " + "".join(order)), expected)

    def test_strongest_repeated_family_wins(self):
        self.assertEqual(parse("Task ?? ???? !! !!! [.] [..]"),
                         parse("Task ???? !!! [..]"))

    def test_brevity_does_not_reduce_other_axes(self):
        plain = parse("Task ???? !!!! ~~~~ >>>> ^^^^")
        brief = parse("Task ???? !!!! ~~~~ >>>> ^^^^ [...]")
        self.assertEqual((plain.depth, plain.care, plain.exploration,
                          plain.action, plain.evidence),
                         (brief.depth, brief.care, brief.exploration,
                          brief.action, brief.evidence))
        self.assertEqual(brief.brevity, 3)

    def test_single_punctuation_and_middle_marks_are_text(self):
        self.assertEqual(parse("Really?").body, "Really?")
        self.assertEqual(parse("Warning!").care, 0)
        self.assertEqual(parse("The text contains ?? and !! today.").body,
                         "The text contains ?? and !! today.")

    def test_invalid_trailing_mark_is_not_partially_interpreted(self):
        source = "Task ??[....]"
        self.assertEqual(parse(source).body, source)
        self.assertEqual(parse(source).depth, 0)

    def test_guidance_mentions_each_active_axis(self):
        guidance = parse("Task ??!![.]~~>>^^").guidance()
        for phrase in ("depth", "care", "brevity", "exploration",
                       "action", "evidence"):
            self.assertIn(phrase, guidance)


if __name__ == "__main__":
    unittest.main()
