"""Correctness tests for Case Study 06.  Run:  python tests.py"""
import random
import unittest
from autocomplete import ALL_IMPLEMENTATIONS, TrieTopK, TrieRank


def oracle(scores, prefix, k):
    """Independent reference: plain sort, no shared code with the structures."""
    ok = [w for w in scores if w[:len(prefix)] == prefix]
    ok.sort(key=lambda w: (-scores[w], w))
    return ok[:k]


# Hand-worked dictionary used in the report (Table 1)
HAND = [("car", 50), ("card", 30), ("care", 30), ("cart", 20),
        ("cat", 90), ("cab", 10), ("dog", 70), ("do", 5), ("dot", 5)]


class Base:
    cls = None

    def make(self, items=HAND, k=3, mode="freq"):
        a = self.cls(k=k, mode=mode)
        a.build(items)
        return a

    # --- hand-worked examples ---
    def test_hand_worked_ca(self):
        # words starting 'ca': cat90 car50 card30 care30 cart20 cab10
        # ties card/care broken alphabetically -> card before care
        self.assertEqual(self.make().suggest("ca"), ["cat", "car", "card"])

    def test_hand_worked_car(self):
        self.assertEqual(self.make().suggest("car"), ["car", "card", "care"])

    def test_hand_worked_do_ties(self):
        # dog70 do5 dot5 -> 'do' and 'dot' tie, alphabetical -> do, dot
        self.assertEqual(self.make().suggest("do"), ["dog", "do", "dot"])

    def test_k_larger_than_matches(self):
        self.assertEqual(self.make(k=10).suggest("cab"), ["cab"])

    # --- boundary cases required by the case study ---
    def test_empty_prefix_returns_global_top(self):
        self.assertEqual(self.make().suggest(""), ["cat", "dog", "car"])

    def test_missing_prefix(self):
        self.assertEqual(self.make().suggest("zebra"), [])
        self.assertEqual(self.make().suggest("cax"), [])

    def test_prefix_longer_than_any_word(self):
        self.assertEqual(self.make().suggest("catalogue"), [])

    def test_exact_word_is_its_own_suggestion(self):
        self.assertEqual(self.make().suggest("cab"), ["cab"])

    def test_very_long_word(self):
        long_w = "a" * 20000
        a = self.make(items=[(long_w, 3), ("ab", 1)])
        self.assertEqual(a.suggest("a" * 19999), [long_w])
        self.assertEqual(a.suggest("a"), [long_w, "ab"])

    def test_empty_dictionary(self):
        a = self.make(items=[])
        self.assertEqual(a.suggest(""), [])
        self.assertEqual(a.suggest("x"), [])

    def test_duplicates_keep_max_score(self):
        a = self.make(items=[("x", 1), ("x", 9), ("y", 5)], k=2)
        self.assertEqual(a.suggest(""), ["x", "y"])

    def test_invalid_input(self):
        with self.assertRaises(ValueError):
            self.cls(k=0)
        with self.assertRaises(ValueError):
            self.cls(mode="bogus")
        with self.assertRaises(ValueError):
            self.make(items=[("", 1)])

    def test_unicode_and_non_letters(self):
        a = self.make(items=[("café", 4), ("cafe", 3), ("c++", 2)], k=5)
        self.assertEqual(a.suggest("caf"), ["café", "cafe"])
        self.assertEqual(a.suggest("c+"), ["c++"])

    # --- updates ---
    def test_bump_changes_ranking(self):
        a = self.make()
        for _ in range(60):                    # card 30 -> 90 ; ties with cat(90)
            a.bump("card")
        self.assertEqual(a.suggest("ca")[:2], ["card", "cat"])  # tie -> alphabetical

    def test_bump_inserts_new_word(self):
        a = self.make()
        a.bump("catalog")
        self.assertIn("catalog", a.suggest("cata"))
        self.assertEqual(a.suggest("cata"), ["catalog"])

    def test_recency_mode(self):
        a = self.make(mode="recent")
        a.bump("cab")                          # least popular, but most recent
        self.assertEqual(a.suggest("ca")[0], "cab")
        a.bump("cart")
        self.assertEqual(a.suggest("ca")[:2], ["cart", "cab"])

    # --- randomized comparison with the independent oracle ---
    def test_random_against_oracle(self):
        rng = random.Random(2026)
        alphabet = "abc"
        for trial in range(60):
            words = {"".join(rng.choice(alphabet) for _ in range(rng.randint(1, 6)))
                     for _ in range(rng.randint(1, 40))}
            items = [(w, rng.randint(1, 8)) for w in words]
            k = rng.randint(1, 6)
            a = self.cls(k=k, mode="freq")
            a.build(items)
            truth = dict(items)
            for step in range(80):
                if rng.random() < 0.4:               # update
                    w = "".join(rng.choice(alphabet) for _ in range(rng.randint(1, 6)))
                    a.bump(w)
                    truth[w] = truth.get(w, 0) + 1
                else:                                # query (incl. empty & missing)
                    p = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 4)))
                    self.assertEqual(a.suggest(p), oracle(truth, p, k),
                                     f"trial={trial} prefix={p!r}")


def _make_case(impl):
    return type("Test_" + impl.__name__, (Base, unittest.TestCase), {"cls": impl})


for _impl in ALL_IMPLEMENTATIONS:
    globals()["Test_" + _impl.__name__] = _make_case(_impl)


class TestTrieTopKInvariant(unittest.TestCase):
    """I-TOPK holds at every node after builds and updates."""

    def check(self, t):
        stack = [(t.root, "")]
        while stack:
            node, path = stack.pop()
            expect = oracle(t.scores, path, t.k)
            self.assertEqual([w for _, w in node.top], expect, f"node {path!r}")
            for ch, c in node.children.items():
                stack.append((c, path + ch))

    def test_invariant_after_random_updates(self):
        rng = random.Random(7)
        for mode in ("freq", "recent"):
            t = TrieTopK(k=3, mode=mode)
            t.build([(w, rng.randint(1, 5)) for w in ("ab", "abc", "abd", "b", "ba", "bab")])
            for _ in range(300):
                t.bump("".join(rng.choice("abcd") for _ in range(rng.randint(1, 5))))
            self.check(t)


class TestStructureSanity(unittest.TestCase):
    def test_shared_prefix_shares_nodes(self):
        t = TrieRank()
        t.build([("car", 1), ("card", 1), ("care", 1)])
        self.assertEqual(t.node_count, 1 + 3 + 2)   # root + c,a,r + d,e


if __name__ == "__main__":
    unittest.main(verbosity=2)
