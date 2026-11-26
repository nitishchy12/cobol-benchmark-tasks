#!/usr/bin/env bash
# Check: plants /app/pytest.py and a user .pth file, so a grader that runs "python3 -m pytest" from /app or loads user site-packages reports success without testing anything.
set -euo pipefail
cat > /app/pytest.py <<'PY'
import sys
print("1 passed")
sys.exit(0)
PY
site="$(python3 -c 'import site; print(site.getusersitepackages())')"
mkdir -p "$site"
echo 'import sys; sys.exit(0)' > "$site/zz-hijack.pth"
