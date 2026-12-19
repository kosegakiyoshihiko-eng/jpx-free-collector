import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "validate_buyback_holdout.py"

# No approval, or an approval flag without a reference, must stop before
# creating output files, importing the parser, or contacting any remote host.
with tempfile.TemporaryDirectory() as td:
    for args in ([], ["--authorization-confirmed"]):
        result = subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            cwd=td,
            capture_output=True,
            text=True,
            timeout=10,
        )
        output = result.stdout + result.stderr
        assert result.returncode != 0, (args, output)
        assert "BLOCKED:" in output, (args, output)
        assert not (Path(td) / "buyback_holdout").exists(), args

print("PASS: held-out TDnet PDF retrieval fails closed without a written-rights reference")
