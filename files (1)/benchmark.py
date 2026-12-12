"""Benchmark for Case Study 06.  Run: python benchmark.py   (writes results.json, chart PNGs)
Dictionary is SYNTHETIC (no word list is available offline): pronounceable words built from
syllables, with Zipf-distributed usage counts (score ~ 1/rank), seed fixed for reproducibility."""
import sys, json, random, statistics, time, tracemalloc, gc
from autocomplete import LinearScan, SortedBisect, TrieRank, TrieTopK, ALL_IMPLEMENTATIONS

SEED, K = 2026, 5
SIZES = [1_000, 5_000, 20_000, 50_000, 100_000]
REPEATS = 5
N_QUERIES, N_UPDATES = 500, 1_000
ONSETS = ["b","c","d","f","g","h","j","k","l","m","n","p","r","s","t","v","w","z","st","tr","pr","ch","sh","bl","gr"]
VOWELS = ["a","e","i","o","u","ai","ou","ea"]
CODAS  = ["","n","r","s","t","l","m","nd","st","ng"]

def make_dictionary(n, rng):
    words = set()
    while len(words) < n:
        syl = rng.randint(2, 4)
        words.add("".join(rng.choice(ONSETS)+rng.choice(VOWELS)+rng.choice(CODAS) for _ in range(syl)))
    words = sorted(words)
    rng.shuffle(words)                       # rank order independent of spelling
    return [(w, max(1, int(1_000_000/(i+1)))) for i, w in enumerate(words)]   # Zipf

def make_queries(items, rng, n):
    """Realistic typing: pick a word (weighted by usage), type 1..len chars of it."""
    words = [w for w, _ in items]; weights = [s for _, s in items]
    out = []
    for w in rng.choices(words, weights=weights, k=n):
        out.append(w[:rng.randint(1, len(w))])
    return out

def timed(fn, repeats):
    ts = []
    for _ in range(repeats):
        gc.collect(); t0 = time.perf_counter(); fn(); ts.append(time.perf_counter()-t0)
    return ts

def run(sizes):
    rows = []
    for n in sizes:
        rng = random.Random(SEED)
        items = make_dictionary(n, rng)
        queries = make_queries(items, rng, N_QUERIES)
        short_q = [q[:2] for q in queries]                       # worst-ish case: 2-char prefixes
        upd_words = [w for w, _ in rng.choices(items, weights=[s for _, s in items], k=N_UPDATES)]
        known = {w for w, _ in items}
        new_pool = [w for w, _ in make_dictionary(n + 200, random.Random(SEED + 1)) if w not in known][:100]
        for i, w in enumerate(new_pool):                 # 10% of updates introduce an unseen word
            upd_words[i * 10] = w
        truth = None
        for cls in ALL_IMPLEMENTATIONS:
            # ---- build time (repeated) and memory (tracemalloc, one run)
            def build():
                a = cls(k=K); a.build(items); return a
            bt = timed(build, 3 if n <= 50_000 else 2)
            tracemalloc.start(); a = build(); mem = tracemalloc.get_traced_memory()[1]; tracemalloc.stop()
            a = build()
            # ---- correctness vs LinearScan on all queries
            res = [a.suggest(q) for q in queries]
            if cls is LinearScan: truth = res
            ok = (res == truth)
            # ---- query timing & op counts
            def run_q(qs=queries): [a.suggest(q) for q in qs]
            def run_s(qs=short_q): [a.suggest(q) for q in qs]
            qt = [t/len(queries)*1e6 for t in timed(run_q, REPEATS)]
            st = [t/len(short_q)*1e6 for t in timed(run_s, REPEATS)]
            a.ops = 0; run_q(); q_ops = a.ops/len(queries)
            a.ops = 0; run_s(); s_ops = a.ops/len(short_q)
            # ---- update timing & op counts (fresh structure each repeat; same update stream)
            def fresh_updates():
                b = cls(k=K); b.build(items); b.ops = 0
                t0 = time.perf_counter()
                for w in upd_words: b.bump(w)
                return time.perf_counter()-t0, b.ops
            ups = [fresh_updates() for _ in range(3)]
            ut = [t/len(upd_words)*1e6 for t, _ in ups]; u_ops = ups[0][1]/len(upd_words)
            extra = {}
            if hasattr(a, "node_count"): extra["nodes"] = a.node_count
            if hasattr(a, "entry_count"): extra["cached_entries"] = a.entry_count
            row = dict(n=n, impl=cls.name, correct=ok,
                       build_s=statistics.median(bt), mem_mb=mem/1e6,
                       q_us=statistics.median(qt), q_us_min=min(qt), q_us_max=max(qt),
                       q2_us=statistics.median(st), q_ops=q_ops, q2_ops=s_ops,
                       upd_us=statistics.median(ut), upd_ops=u_ops, **extra)
            rows.append(row)
            print(f"n={n:>7} {cls.name:<13} ok={ok} build={row['build_s']:.2f}s mem={row['mem_mb']:.1f}MB "
                  f"query={row['q_us']:.1f}us q2={row['q2_us']:.1f}us upd={row['upd_us']:.1f}us", flush=True)
        json.dump(rows, open(f"results_{n}.json", "w"), indent=1); rows = []

if __name__ == "__main__":
    run([int(x) for x in sys.argv[1:]] or SIZES)
