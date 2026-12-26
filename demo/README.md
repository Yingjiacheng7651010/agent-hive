# Demo: offline Markdown search

Use only Python standard library. Example files in samples/ are synthetic data.

Run in this folder:

    python search.py Python
    python search.py 知识条目
    python -m unittest -v

The JSON output includes relative file name, first line number, and passage text. This is keyword matching, not semantic vector retrieval or generative RAG. No actual personal data, network or external model is needed.
