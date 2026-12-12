"""
Case Study 06 - Autocomplete for a Large Dictionary
Topic: Tries, prefix search

Four interchangeable implementations of the same interface:

  LinearScan      baseline      scan every word, filter by prefix, rank
  SortedBisect    alternative   binary-search the sorted dictionary for the
                                prefix range, then rank only that range
  TrieRank        primary (A)   trie prefix lookup, then DFS + rank the subtree
  TrieTopK        primary (B)   trie whose every node caches its own top-K list

Ranking rule (identical everywhere, so outputs can be compared exactly):
  higher score first; ties broken by alphabetical order of the word.
Score = usage count      (mode="freq")    or
        last-used tick   (mode="recent")  -> most recently used word first.

Every structure keeps an `ops` counter (basic steps: character comparisons,
node visits, list-entry touches) so that measured time can be compared with
operation counts independent of the Python interpreter.
"""
from bisect import bisect_left, insort
import heapq


def rank_key(score, word):
    """Sort key: best suggestion has the smallest key."""
    return (-score, word)


class Autocomplete:
    """Common interface + score book-keeping shared by all implementations."""

    name = "base"

    def __init__(self, k=5, mode="freq"):
        if k < 1:
            raise ValueError("k must be >= 1")
        if mode not in ("freq", "recent"):
            raise ValueError("mode must be 'freq' or 'recent'")
        self.k = k
        self.mode = mode
        self.scores = {}      # word -> current score
        self.clock = 0        # logical time, used by mode="recent"
        self.ops = 0          # operation counter (reset by caller)

    # -- public API -----------------------------------------------------
    def build(self, items):
        """items: iterable of (word, initial_score). Duplicates keep the max."""
        raise NotImplementedError

    def suggest(self, prefix):
        """Return up to k words starting with prefix, best first."""
        raise NotImplementedError

    def bump(self, word):
        """Record one use of `word` (inserting it if unseen). Returns new score."""
        raise NotImplementedError

    def __len__(self):
        return len(self.scores)

    # -- helpers --------------------------------------------------------
    def _new_score(self, word):
        if self.mode == "freq":
            return self.scores.get(word, 0) + 1
        self.clock += 1
        return self.clock

    def _prepare(self, items):
        merged = {}
        for w, s in items:
            if not isinstance(w, str) or w == "":
                raise ValueError("words must be non-empty strings")
            merged[w] = max(s, merged.get(w, s))
        self.scores = merged
        if self.mode == "recent":
            self.clock = max(merged.values(), default=0)
        return merged


# ----------------------------------------------------------------------
# Baseline 1: scan the whole dictionary for every keystroke
# ----------------------------------------------------------------------
class LinearScan(Autocomplete):
    name = "LinearScan"

    def build(self, items):
        self._prepare(items)

    def suggest(self, prefix):
        hits = []
        for w, s in self.scores.items():
            self.ops += 1                       # one word tested
            if w.startswith(prefix):
                hits.append((rank_key(s, w), w))
        self.ops += len(hits)                   # cost of ranking input
        return [w for _, w in heapq.nsmallest(self.k, hits)]

    def bump(self, word):
        new = self._new_score(word)
        self.scores[word] = new
        self.ops += 1
        return new


# ----------------------------------------------------------------------
# Alternative: sorted array + binary search for the prefix range
# ----------------------------------------------------------------------
class SortedBisect(Autocomplete):
    name = "SortedBisect"

    def build(self, items):
        self._prepare(items)
        self.words = sorted(self.scores)

    def _range(self, prefix):
        lo = bisect_left(self.words, prefix)
        # first string that is NOT prefixed by `prefix`: bump last char
        # (done by scanning forward only through matches, which we need to
        #  rank anyway, so no sentinel string is required)
        self.ops += max(1, len(self.words).bit_length()) * max(1, len(prefix))
        hi = lo
        n = len(self.words)
        while hi < n and self.words[hi].startswith(prefix):
            hi += 1
        self.ops += hi - lo
        return lo, hi

    def suggest(self, prefix):
        lo, hi = self._range(prefix)
        hits = [(rank_key(self.scores[w], w), w) for w in self.words[lo:hi]]
        return [w for _, w in heapq.nsmallest(self.k, hits)]

    def bump(self, word):
        new = self._new_score(word)
        if word not in self.scores:
            insort(self.words, word)            # O(N) list shift
            self.ops += len(self.words)
        self.scores[word] = new
        self.ops += 1
        return new


# ----------------------------------------------------------------------
# Primary (A): trie, rank only after the prefix lookup
# ----------------------------------------------------------------------
class _NodeA:
    __slots__ = ("children", "score")

    def __init__(self):
        self.children = {}
        self.score = 0        # > 0 only if a word ends here


class TrieRank(Autocomplete):
    name = "TrieRank"

    def __init__(self, k=5, mode="freq"):
        super().__init__(k, mode)
        self.root = _NodeA()
        self.node_count = 1

    def _insert(self, word, score):
        node = self.root
        for ch in word:
            self.ops += 1
            nxt = node.children.get(ch)
            if nxt is None:
                nxt = node.children[ch] = _NodeA()
                self.node_count += 1
            node = nxt
        node.score = score

    def build(self, items):
        merged = self._prepare(items)
        self.root, self.node_count = _NodeA(), 1
        for w, s in merged.items():
            self._insert(w, s)

    def _find(self, prefix):
        node = self.root
        for ch in prefix:
            self.ops += 1
            node = node.children.get(ch)
            if node is None:
                return None
        return node

    def suggest(self, prefix):
        start = self._find(prefix)
        if start is None:
            return []
        hits, stack = [], [(start, prefix)]     # iterative DFS: safe for very long words
        while stack:
            node, path = stack.pop()
            self.ops += 1
            if node.score:
                hits.append((rank_key(node.score, path), path))
            for ch, child in node.children.items():
                stack.append((child, path + ch))
        return [w for _, w in heapq.nsmallest(self.k, hits)]

    def bump(self, word):
        new = self._new_score(word)
        self.scores[word] = new
        self._insert(word, new)
        return new


# ----------------------------------------------------------------------
# Primary (B): trie with a cached top-K list at every node
# ----------------------------------------------------------------------
class _NodeB:
    __slots__ = ("children", "top")

    def __init__(self):
        self.children = {}
        self.top = []         # sorted list of (rank_key, word), length <= k


class TrieTopK(Autocomplete):
    """
    Invariant (I-TOPK): for every node v with path string p,
        v.top == the k best words (by rank_key) among all dictionary words
                 that start with p, sorted best-first.
    Scores only ever increase (freq: +1 ; recent: new tick is the maximum),
    so a word can only move *up*; it either is already in the list, or it may
    enter it by beating the current k-th entry.  Decreases/deletions would
    break this and need a subtree rebuild (see report, section 7).
    """
    name = "TrieTopK"

    def __init__(self, k=5, mode="freq"):
        super().__init__(k, mode)
        self.root = _NodeB()
        self.node_count = 1
        self.entry_count = 0        # total cached (word) entries, for memory analysis

    def _touch(self, node, word, score):
        key = rank_key(score, word)
        top = node.top
        # remove old entry for this word if cached here
        for i, (_, w) in enumerate(top):
            self.ops += 1
            if w == word:
                del top[i]
                self.entry_count -= 1
                break
        if len(top) < self.k or key < top[-1][0]:
            insort(top, (key, word))
            self.entry_count += 1
            self.ops += 1
            if len(top) > self.k:
                top.pop()
                self.entry_count -= 1

    def _insert(self, word, score):
        node = self.root
        self._touch(node, word, score)
        for ch in word:
            nxt = node.children.get(ch)
            if nxt is None:
                nxt = node.children[ch] = _NodeB()
                self.node_count += 1
            node = nxt
            self._touch(node, word, score)

    def build(self, items):
        merged = self._prepare(items)
        self.root, self.node_count, self.entry_count = _NodeB(), 1, 0
        for w, s in merged.items():
            self._insert(w, s)

    def suggest(self, prefix):
        node = self.root
        for ch in prefix:
            self.ops += 1
            node = node.children.get(ch)
            if node is None:
                return []
        self.ops += len(node.top)
        return [w for _, w in node.top]

    def bump(self, word):
        new = self._new_score(word)
        self.scores[word] = new
        self._insert(word, new)
        return new


ALL_IMPLEMENTATIONS = (LinearScan, SortedBisect, TrieRank, TrieTopK)
