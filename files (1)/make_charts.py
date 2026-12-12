import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

rows = json.load(open("results.json"))
impls = ["LinearScan", "SortedBisect", "TrieRank", "TrieTopK"]
col = {"LinearScan": "#8a8a8a", "SortedBisect": "#d98c1f", "TrieRank": "#2a7fb8", "TrieTopK": "#c0392b"}
mk = {"LinearScan": "s", "SortedBisect": "^", "TrieRank": "o", "TrieTopK": "D"}
def series(impl, key): return [r["n"] for r in rows if r["impl"] == impl], [r[key] for r in rows if r["impl"] == impl]
plt.rcParams.update({"font.size": 9, "axes.grid": True, "grid.alpha": .3})

# Figure 1: query latency
fig, ax = plt.subplots(1, 2, figsize=(7.2, 3.1), sharey=True)
for a, key, title in ((ax[0], "q_us", "(a) Typed prefixes (length 1 to word length)"), (ax[1], "q2_us", "(b) Short 2-character prefixes")):
    for i in impls:
        x, y = series(i, key); a.plot(x, y, marker=mk[i], color=col[i], label=i, lw=1.6, ms=4.5)
    a.set_xscale("log"); a.set_yscale("log"); a.set_title(title, fontsize=9); a.set_xlabel("Dictionary size N (words)")
ax[0].set_ylabel("Time per suggest() call (µs)"); ax[0].legend(fontsize=8, loc="upper left")
fig.tight_layout(); fig.savefig("fig1_query_latency.png", dpi=200); plt.close(fig)

# Figure 2: memory + update cost
fig, ax = plt.subplots(1, 2, figsize=(7.2, 3.0))
for i in impls:
    x, y = series(i, "mem_mb"); ax[0].plot(x, y, marker=mk[i], color=col[i], label=i, lw=1.6, ms=4.5)
    x, y = series(i, "upd_us"); ax[1].plot(x, y, marker=mk[i], color=col[i], label=i, lw=1.6, ms=4.5)
ax[0].set_xscale("log"); ax[0].set_yscale("log"); ax[0].set_title("(a) Peak structure memory", fontsize=9)
ax[0].set_ylabel("MB (tracemalloc peak)"); ax[0].set_xlabel("Dictionary size N (words)")
ax[1].set_xscale("log"); ax[1].set_yscale("log"); ax[1].set_title("(b) Cost of one usage update (bump)", fontsize=9)
ax[1].set_ylabel("µs per update"); ax[1].set_xlabel("Dictionary size N (words)"); ax[1].legend(fontsize=8, loc="center right")
fig.tight_layout(); fig.savefig("fig2_memory_update.png", dpi=200); plt.close(fig)

# Figure 3: trie with cached top-3 lists (hand-worked example)
fig, ax = plt.subplots(figsize=(7.2, 3.3)); ax.axis("off"); ax.set_xlim(0, 12); ax.set_ylim(0, 6.2)
def box(x, y, label, top, w=2.5, hl=False):
    ax.add_patch(FancyBboxPatch((x - w/2, y - .45), w, .9, boxstyle="round,pad=0.03", fc="#fbe9e7" if hl else "#eaf3fa",
                                ec="#c0392b" if hl else "#2a7fb8", lw=1.3))
    ax.text(x, y + .17, label, ha="center", va="center", fontsize=9, weight="bold")
    ax.text(x, y - .18, top, ha="center", va="center", fontsize=7.2)
def edge(x1, y1, x2, y2, ch):
    ax.plot([x1, x2], [y1 - .48, y2 + .48], color="#555", lw=1); ax.text((x1 + x2)/2 + .12, (y1 + y2)/2, ch, fontsize=8, color="#333")
box(6, 5.6, "root", "[cat, dog, car]", 2.8)
box(6, 4.2, "'c'", "[cat, car, card]"); edge(6, 5.6, 6, 4.2, "c")
box(6, 2.8, "'ca'", "[cat, car, card]", hl=True); edge(6, 4.2, 6, 2.8, "a")
box(2.2, 1.0, "'cab'", "[cab]", 1.9); edge(6, 2.8, 2.2, 1.0, "b")
box(6, 1.0, "'car'", "[car, card, care]", 2.6); edge(6, 2.8, 6, 1.0, "r")
box(9.8, 1.0, "'cat'", "[cat]", 1.9); edge(6, 2.8, 9.8, 1.0, "t")
ax.text(.1, 5.9, "Scores: cat 90, car 50, card 30, care 30,\ncart 20, cab 10, dog 70   (K = 3)", fontsize=7.5, va="top")
ax.text(11.9, 5.9, "suggest('ca') = walk 2 edges,\nreturn node.top: O(L + K)", fontsize=7.5, va="top", ha="right", color="#c0392b")
fig.tight_layout(); fig.savefig("fig3_trie_topk.png", dpi=200); plt.close(fig)

# derived: break-even updates per query
print("n, query saving (TopK vs Rank, us), extra update cost (us), break-even updates/query")
for n in sorted({r["n"] for r in rows}):
    g = {r["impl"]: r for r in rows if r["n"] == n}
    save = g["TrieRank"]["q_us"] - g["TrieTopK"]["q_us"]; extra = g["TrieTopK"]["upd_us"] - g["TrieRank"]["upd_us"]
    save_b = g["SortedBisect"]["q_us"] - g["TrieTopK"]["q_us"]; extra_b = g["TrieTopK"]["upd_us"] - g["SortedBisect"]["upd_us"]
    print(n, round(save, 1), round(extra, 1), round(save / extra, 1), "| vs bisect:", round(save_b, 1), round(extra_b, 1), round(save_b / extra_b, 1),
          "| mem ratio", round(g["TrieTopK"]["mem_mb"] / g["TrieRank"]["mem_mb"], 2), "| speedup vs linear", round(g["LinearScan"]["q_us"] / g["TrieTopK"]["q_us"]),
          "| B/word", round(g["TrieTopK"]["mem_mb"] * 1e6 / n), round(g["TrieRank"]["mem_mb"] * 1e6 / n), "| nodes/word", round(g["TrieRank"]["nodes"] / n, 2))
