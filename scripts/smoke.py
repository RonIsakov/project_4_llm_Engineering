"""Dev smoke runner: send the example queries through answer_question.

Not shipped. Run from the project root with the dev fixtures present:
    .venv-spec/Scripts/python.exe scripts/smoke.py          # all queries
    .venv-spec/Scripts/python.exe scripts/smoke.py q10      # only q10
"""
import logging
import os
import re
import sys

# Make the repo root importable when this script is run directly.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Surface the agent's tool calls and review steps while developing.
_handler = logging.StreamHandler(sys.stdout)
_handler.setFormatter(logging.Formatter("%(message)s"))
_agent_log = logging.getLogger("hw4_agent")
_agent_log.addHandler(_handler)
_agent_log.setLevel(logging.INFO)
_agent_log.propagate = False

from hw4 import answer_question


def load_queries(path="example_queries.txt"):
    pairs = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            m = re.match(r"\s*(q\d+)\s*:\s*(.+)", line)
            if m:
                pairs.append((m.group(1), m.group(2).strip()))
    return pairs


def main():
    needle = sys.argv[1] if len(sys.argv) > 1 else ""
    for qid, q in load_queries():
        if needle and needle not in qid:
            continue
        print(f"\n===== {qid} =====\n{q}\n--- answer ---")
        print(answer_question(q))


if __name__ == "__main__":
    main()
