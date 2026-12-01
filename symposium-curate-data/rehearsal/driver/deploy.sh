#!/bin/sh
# Deploy curate-data to the QA folder from the working copy: empty the QA folder's
# .claude/skills/ first, so only a clean install of the freshly built zip is there.
#   ./deploy.sh
set -eu
qa=${QA:-$HOME/dev/qa-curate}
skill_repo=${SKILL_REPO:-$(cd "$(dirname "$0")/../.." && pwd)}
rm -rf "$qa/.claude/skills"
mkdir -p "$qa/.claude/skills"
make -C "$skill_repo" --no-print-directory deploy-local SKILLS="$qa/.claude/skills"
ls "$qa/.claude/skills"
