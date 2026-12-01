#!/bin/sh
# Deploy metabolomics to the QA folder from the working copy: empty the QA folder's
# .claude/skills/ first, so only a clean install of the freshly built zip is there, and make the
# QA folder's pinned Python environment from requirements.lock.txt where it is missing.
#   ./deploy.sh
set -eu
here=$(cd "$(dirname "$0")" && pwd)
qa=${QA:-$HOME/dev/qa-metabolomics}
skill_repo=${SKILL_REPO:-$(cd "$here/../.." && pwd)}
rm -rf "$qa/.claude/skills"
mkdir -p "$qa/.claude/skills"
make -C "$skill_repo" --no-print-directory deploy-local SKILLS="$qa/.claude/skills"
if [ ! -x "$qa/.venv/bin/python" ] && [ -z "${NO_VENV:-}" ]; then
  python3 -m venv "$qa/.venv"
  "$qa/.venv/bin/pip" install -q -r "$here/requirements.lock.txt"
fi
ls "$qa/.claude/skills"
