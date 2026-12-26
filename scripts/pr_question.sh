#!/usr/bin/env bash
# Write one question about BASE_SHA..HEAD_SHA to the job summary, and to the pull request if allowed.
set -euo pipefail
: "${BASE_SHA:?Run this on a pull_request event}" "${HEAD_SHA:?}"
here=$(cd "$(dirname "$0")/.." && pwd)
work=$(mktemp -d)
py=${UDA_PYTHON:-$(command -v python)}
export UDA_HOME="$work/home"

python3 -m venv "$work/venv"
"$work/venv/bin/pip" install -q "$here"
# Ubuntu 24.04 forbids unprivileged namespaces by default. The runner is thrown away afterwards.
if [ "${GITHUB_ACTIONS:-}" = true ]; then
  sudo sysctl -qw kernel.apparmor_restrict_unprivileged_userns=0 || true
fi

base=$(git merge-base "$BASE_SHA" "$HEAD_SHA")
git worktree add -q --detach "$work/base" "$base"
trap 'git worktree remove --force "$work/base"' EXIT
git diff --binary --no-ext-diff --no-textconv "$base" "$HEAD_SHA" > "$work/change.diff"

"$work/venv/bin/uda" audit "$work/base" --name pr --patch "$work/change.diff" --python "$py" --budget "${UDA_BUDGET:-8}"
"$work/venv/bin/uda" -p pr question --out "$work/question.md"
cat "$work/question.md" >> "${GITHUB_STEP_SUMMARY:-/dev/stdout}"

if [ "${UDA_COMMENT:-false}" = true ] && [ -n "${PR_NUMBER:-}" ]; then
  # Reuse our own earlier comment instead of adding another.
  id=$(gh api --paginate "repos/$GITHUB_REPOSITORY/issues/$PR_NUMBER/comments" \
        --jq '.[] | select(.user.type == "Bot" and (.body | startswith("<!-- understanding-debt-auditor -->"))) | .id' | head -1) || id=
  if [ -n "$id" ]; then
    gh api -X PATCH "repos/$GITHUB_REPOSITORY/issues/comments/$id" -F body=@"$work/question.md" >/dev/null
  else
    gh api "repos/$GITHUB_REPOSITORY/issues/$PR_NUMBER/comments" -F body=@"$work/question.md" >/dev/null
  fi || echo "Could not comment (pull requests from forks are read-only). The question is in the job summary."
fi
