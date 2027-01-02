#!/usr/bin/env bash
# Run from a checkout of the published main commit. Never check out a task or PR.
set -euo pipefail
main=$(git rev-parse HEAD)
git fetch --no-tags origin main
git merge-base --is-ancestor "$main" origin/main || { echo "HEAD is not on origin/main" >&2; exit 1; }
if [[ $(git ls-tree -r --name-only "$main" -- tasks) != tasks/.gitkeep ]]; then
    echo "Expected only tasks/.gitkeep on main" >&2
    exit 1
fi

for attempt in 1 2 3; do
    git fetch --no-tags origin task
    base=$(git rev-parse origin/task)
    if git merge-base --is-ancestor "$main" "$base"; then
        echo "task already contains $main"
        exit 0
    fi
    tree=$(git merge-tree --write-tree "$base" "$main") || { echo "$tree" >&2; exit 1; }
    git diff --quiet "$base" "$tree" -- tasks || { echo "Merge changed the task collection" >&2; exit 1; }
    git diff --quiet "$main" "$tree" -- . ':!tasks' || { echo "Framework differs from main" >&2; exit 1; }
    merge=$(git commit-tree "$tree" -p "$base" -p "$main" -m "Sync framework from main (${main:0:12})")
    if git push origin "$merge:refs/heads/task"; then
        exit 0
    fi
    # Retry only if a concurrent merge advanced task. Never force-push.
    git fetch --no-tags origin task
    if [[ $(git rev-parse origin/task) == "$base" || $attempt == 3 ]]; then
        exit 1
    fi
done
