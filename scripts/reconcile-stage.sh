#!/usr/bin/env bash
set -euo pipefail
channel=release/media-stage
file=environments/stage/release.json
tree="$RUNNER_TEMP/stage-channel"
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
for attempt in 1 2 3; do
  echo "Reconciliation attempt $attempt"
  git fetch origin "refs/heads/$channel"
  git worktree add --detach "$tree" FETCH_HEAD
  cp "$tree/$file" "$file"
  python3 scripts/promote.py
  cp "$file" "$tree/$file"
  if git -C "$tree" diff --quiet -- "$file"; then exit 0; fi
  bash scripts/validate.sh
  git -C "$tree" add -- "$file"
  git -C "$tree" commit -m "Promote verified Media image to Stage"
  if git -C "$tree" push origin "HEAD:refs/heads/$channel"; then exit 0; fi
  git worktree remove "$tree"
done
exit 1
