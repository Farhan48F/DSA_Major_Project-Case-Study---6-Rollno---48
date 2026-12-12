# Case Study 06 - Autocomplete for a Large Dictionary (Tries, prefix search)

Deliverables (as listed in the case study)
1. Algorithm design document ........ Case_Study_06_Design_Document.docx (4 pages)
2. Source code with test cases and expected outputs
     autocomplete.py ............... LinearScan, SortedBisect, TrieRank, TrieTopK
     tests.py ...................... 70 unit tests (hand-worked, edge cases, random vs independent oracle)
     demo.py ....................... hand-worked examples, expected vs actual
     expected_output_tests.txt ..... saved output of `python tests.py`
     expected_output_demo.txt ...... saved output of `python demo.py`
3. Benchmark and analysis report .... Case_Study_06_Benchmark_Report.docx (5 pages, labelled graphs)
     benchmark.py, make_charts.py, results.json  (code and raw data behind the report)
4. 4-slide presentation ............. Case_Study_06_Presentation.pptx (speaker notes for the viva)

Run (Python 3.12, standard library only; make_charts.py needs matplotlib)
    python tests.py
    python demo.py
    python benchmark.py          # several minutes; fixed seed 2026; or: python benchmark.py 1000 5000
    python make_charts.py        # merge results_<N>.json into results.json first
Timings depend on the machine; correctness results and operation counts do not.
