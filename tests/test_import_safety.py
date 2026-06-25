"""Import-safety gate: `from hw4 import answer_question` must not pull heavy deps.

Checked in a fresh subprocess so the result is unaffected by the test runner's
own imports. Re-run after every build step.
"""
import subprocess
import sys
import textwrap

HEAVY = ["torch", "sentence_transformers", "chromadb", "openai"]


def _run(snippet: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-c", textwrap.dedent(snippet)],
        capture_output=True,
        text=True,
    )


def test_import_does_not_pull_heavy_deps():
    result = _run(
        f"""
        import sys
        from hw4 import answer_question
        assert callable(answer_question)
        leaked = {{m for m in {HEAVY!r} if m in sys.modules}}
        assert not leaked, f"import pulled heavy deps: {{sorted(leaked)}}"
        print("OK")
        """
    )
    assert result.returncode == 0, result.stderr
    assert "OK" in result.stdout
