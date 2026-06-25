"""Terminal interface for the customer-support agent.

Two ways to use it:

    # Interactive REPL: type questions, press Enter, get answers.
    python query.py

    # One-shot: pass the question as arguments and get a single answer.
    python query.py "where is my order?"

In the REPL, type 'exit', 'quit', or press Ctrl-D / Ctrl-C to leave.

to run:

python query.py
"""
from __future__ import annotations

import sys

from hw4 import answer_question


def _ask(question: str) -> None:
    """Answers one question and prints it, with a blank line for spacing."""
    answer = answer_question(question)
    print(f"\n{answer}\n")


def _repl() -> None:
    """Reads questions from the terminal until the user exits."""
    print("Customer-support agent. Type a question, or 'exit' to quit.")
    while True:
        try:
            question = input("query> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not question:
            continue
        if question.lower() in {"exit", "quit"}:
            break
        _ask(question)


def main(argv: list[str]) -> int:
    """One-shot if a question is passed as arguments, otherwise a REPL."""
    question = " ".join(argv).strip()
    if question:
        _ask(question)
    else:
        _repl()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
