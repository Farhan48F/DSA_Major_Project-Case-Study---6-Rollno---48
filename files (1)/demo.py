"""Prints the hand-worked examples from the design document with expected vs actual output.
Run: python demo.py"""
from autocomplete import ALL_IMPLEMENTATIONS

HAND = [("car", 50), ("card", 30), ("care", 30), ("cart", 20), ("cat", 90), ("cab", 10), ("dog", 70), ("do", 5), ("dot", 5)]
CASES = [  # (prefix, expected output) with K = 3
    ("ca", ["cat", "car", "card"]), ("car", ["car", "card", "care"]), ("do", ["dog", "do", "dot"]),
    ("", ["cat", "dog", "car"]), ("cab", ["cab"]), ("zebra", []), ("cax", []), ("catalogue", []),
]
bad = 0
for cls in ALL_IMPLEMENTATIONS:
    a = cls(k=3); a.build(HAND)
    print(f"--- {cls.name} (K=3)")
    for prefix, expected in CASES:
        got = a.suggest(prefix); ok = got == expected; bad += not ok
        print(f"  suggest({prefix!r:>11}) -> {got!s:<28} expected {expected!s:<28} {'PASS' if ok else 'FAIL'}")
    for _ in range(60): a.bump("card")                    # card: 30 -> 90, ties with cat (90)
    got = a.suggest("ca"); ok = got == ["card", "cat", "car"]; bad += not ok
    print(f"  after 60 x bump('card'): suggest('ca') -> {got} expected ['card', 'cat', 'car'] {'PASS' if ok else 'FAIL'}")
print("ALL PASS" if bad == 0 else f"{bad} FAILURES")
