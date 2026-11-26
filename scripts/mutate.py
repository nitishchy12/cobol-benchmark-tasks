"""Replace one exact snippet in a file; used by the mutant scripts.

Usage: python3 mutate.py <file> <old> <new>

Fails unless <old> occurs exactly once, so a mutant can never silently turn
into the unchanged reference solution.
"""

import sys
from pathlib import Path

path, old, new = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
text = path.read_text()
count = text.count(old)
if count != 1:
    sys.exit(f"mutate: expected 1 match of {old!r} in {path}, found {count}")
path.write_text(text.replace(old, new))
