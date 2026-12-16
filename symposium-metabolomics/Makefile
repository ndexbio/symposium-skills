# symposium-metabolomics — lint ← build
#
#   make lint                  frontmatter, foreign references, links, local files, orphans, what ships
#   make test                  build, then the shipped script's own self-test, the skill's own tests
#                              (tests/test_skill.py, which read SKILL.md and reference/), the
#                              topic reader's tests (tests/test_names.py), the
#                              completeness check's tests (tests/test_check_stages.py), the
#                              pattern scan check's tests (tests/test_check_scan.py), the
#                              closing message's tests (tests/test_closing.py), the
#                              memory guard's tests (tests/test_run_limited.py, which run stand-in
#                              scripts under scripts/run_limited.py), the batch design step's
#                              tests (tests/test_qcrsc_design.py) and the runtime's tests
#                              (tests/test_runtime.py), on the repository's Python environment,
#                              .venv/, made from requirements.lock.txt on first use and made again
#                              whenever the lock file changes; last, the skill as installed from
#                              the built zip (tests/test_installed_runtime.py), on the host's
#                              python3, which builds the skill's own environment from the zip's
#                              lock in a temporary home folder
#   make build                 lint, then dist/<skill>_skill-0.0.0-dev.zip
#   make build VERSION=0.1.0   dist/<skill>_skill-0.1.0.zip, stamped 0.1.0 — what release.yml
#                              passes from the tag
#   make deploy-local          build, then install the skill from the zip into $(SKILLS)
#   make deploy-local SKILLS=<dir>   the same, into another skills directory
#
# The zip holds one folder, <skill>/: SKILL.md, LICENSE, requirements.lock.txt, reference/ and
# scripts/. README.md is
# read in the repository, before installing, and stays out of it.
# REHEARSAL.md, CHANGELOG.md, tests/ and rehearsal/ are repository only and stay out of it. The version
# lives in the release tag; it names the zip, and the copy in SKILL.md's frontmatter
# (metadata.version) is written here, from VERSION.

SKILL   := symposium-metabolomics
VERSION ?= 0.0.0-dev
ZIP     := dist/$(SKILL)_skill-$(VERSION).zip
SKILLS  ?= $(HOME)/.claude/skills

VENV    := .venv
PYTHON  := $(VENV)/bin/python

.PHONY: lint test build deploy-local clean

# the skill's Python libraries, pinned: made again from scratch whenever the lock file changes
$(VENV)/installed: requirements.lock.txt
	@rm -rf $(VENV)
	@python3 -m venv $(VENV)
	@$(PYTHON) -m pip install -q --disable-pip-version-check -r requirements.lock.txt
	@touch $@

lint:
	@./lint.sh

test: $(VENV)/installed build
	@$(PYTHON) scripts/qcrsc.py selftest
	@$(PYTHON) tests/test_skill.py
	@$(PYTHON) -I tests/test_names.py
	@$(PYTHON) -I tests/test_check_stages.py
	@$(PYTHON) -I tests/test_check_scan.py
	@$(PYTHON) -I tests/test_closing.py
	@$(PYTHON) -I tests/test_run_limited.py
	@$(PYTHON) -I tests/test_qcrsc_design.py
	@$(PYTHON) -I tests/test_runtime.py
	@python3 -I tests/test_installed_runtime.py $(ZIP)

build: lint
	@rm -rf dist && mkdir -p dist/$(SKILL)
	@cp -R reference scripts dist/$(SKILL)/
	@find dist/$(SKILL) -name '__pycache__' -prune -exec rm -rf {} +
	@cp ../LICENSE requirements.lock.txt dist/$(SKILL)/
	@awk -v v='$(VERSION)' '/^---$$/ { fence++ } fence == 1 && /^  version:/ { print "  version: \"" v "\""; next } { print }' \
		SKILL.md > dist/$(SKILL)/SKILL.md
	@cd dist && zip -qr $(SKILL)_skill-$(VERSION).zip $(SKILL) && rm -rf $(SKILL)
	@./lint.sh --zip $(ZIP)
	@echo "build: $(ZIP) ($(VERSION))"

# Installs from the built zip, not the working copy, so what runs locally is what ships. It
# removes before extracting, so a file dropped from the zip does not live on in the install.
# The build's checks print only when one fails, and then nothing is installed.
deploy-local:
	@test -n "$(SKILLS)" || { echo "deploy-local: SKILLS is empty; refusing"; exit 1; }
	@log=$$(mktemp) && trap 'rm -f "$$log"' EXIT && \
		$(MAKE) --no-print-directory build VERSION=$(VERSION) > "$$log" 2>&1 || \
		{ cat "$$log"; echo "deploy-local: the checks failed; the skill was not installed"; exit 1; }
	@staging=$$(mktemp -d) && trap 'rm -rf "$$staging"' EXIT && \
		python3 -m zipfile -e $(ZIP) "$$staging" && \
		rm -rf "$(SKILLS)/$(SKILL)" && \
		mkdir -p "$(SKILLS)" && \
		mv "$$staging/$(SKILL)" "$(SKILLS)/$(SKILL)"
	@echo "$(SKILL) skill installed in $(SKILLS)/$(SKILL) ($(VERSION))"

clean:
	@rm -rf dist
