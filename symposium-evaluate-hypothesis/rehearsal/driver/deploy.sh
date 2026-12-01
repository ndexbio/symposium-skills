#!/bin/sh
# Deploy to the QA folder, clean: empty its .claude/skills/ first, then install this skill and the
# curation skill, each from a freshly built zip, the way a user installs a release. The curation
# skill is there to build the corpus an evaluation reads.
#   ./deploy.sh
set -eu
qa=${QA:-$HOME/dev/qa-evaluate-hypothesis}
skill_repo=${SKILL_REPO:-$(cd "$(dirname "$0")/../.." && pwd)}
corpus_repo=${CORPUS_SKILL_REPO:-$(cd "$skill_repo/../symposium-curate-data" && pwd)}
rm -rf "$qa/.claude/skills"
mkdir -p "$qa/.claude/skills"
make -C "$skill_repo" --no-print-directory deploy-local SKILLS="$qa/.claude/skills"
make -C "$corpus_repo" --no-print-directory deploy-local SKILLS="$qa/.claude/skills"
ls "$qa/.claude/skills"
