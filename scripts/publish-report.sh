#!/usr/bin/env bash
# Run from the trusted checkout. Never stage the checkout or the artifact directory.
set -euo pipefail
dir=${1:?Expected the public report directory}
ref=refs/heads/public-reports
for file in latest.md latest.json; do
  test -s "$dir/$file" && test ! -L "$dir/$file" || exit 1
done
scanned=$(PYTHONPATH=src python3 -c '
from pathlib import Path
from scout.public_report import validate
import sys
print(validate(Path(sys.argv[1])))
' "$dir")

parent=()
remote=$(git ls-remote --heads origin "$ref")
if [[ -n "$remote" ]]; then
  git fetch --no-tags --depth=1 origin "$ref"
  parent=(-p FETCH_HEAD)
  previous=$(git show FETCH_HEAD:latest.json | python3 -c 'import json,sys; print(json.load(sys.stdin)["scanned_at"])')
  if [[ "$scanned" < "$previous" || "$scanned" == "$previous" ]]; then
    echo "Already published this scan or a newer one."
    exit 0
  fi
fi

md=$(git hash-object -w -- "$dir/latest.md")
json=$(git hash-object -w -- "$dir/latest.json")
tree=$(printf '100644 blob %s\tlatest.md\n100644 blob %s\tlatest.json\n' "$md" "$json" | git mktree)
commit=$(git -c user.name='github-actions[bot]' \
  -c user.email='41898282+github-actions[bot]@users.noreply.github.com' \
  commit-tree "$tree" "${parent[@]}" -m "Refresh competition shortlist $scanned")
git push origin "$commit:$ref"
