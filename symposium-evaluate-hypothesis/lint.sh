#!/bin/sh
# Checks that make this skill loadable and whole. Repository only; not shipped.
#
# Usage: ./lint.sh
set -eu

cd "$(dirname "$0")"

SKILL="symposium-evaluate-hypothesis"
fail=0

say() { printf '%s\n' "$*" >&2; }
bad() { say "FAIL: $*"; fail=1; }

# What ships: SKILL.md and reference/*.md, with the repository's LICENSE.
# README.md is read in the repository, before installing; it and everything else
# in this folder stay out of the zip.
ships() {
	case "$1" in
	SKILL.md | reference/*.md | reference/*.json) return 0 ;;
	*) return 1 ;;
	esac
}

# ---------------------------------------------------------------- frontmatter

if [ "$(head -n 1 SKILL.md)" != "---" ]; then
	bad "SKILL.md does not open with a frontmatter fence"
else
	fm=$(awk 'NR>1 && /^---$/ {exit} NR>1 {print}' SKILL.md)
	printf '%s\n' "$fm" | grep -q '^name:[[:space:]]*[^[:space:]]' ||
		bad "SKILL.md frontmatter has no name"
	printf '%s\n' "$fm" | grep -q '^description:[[:space:]]*[^[:space:]]' ||
		bad "SKILL.md frontmatter has no description"
	name=$(printf '%s\n' "$fm" | sed -n 's/^name:[[:space:]]*//p')
	[ "$name" = "$SKILL" ] ||
		bad "SKILL.md frontmatter name is '$name', expected '$SKILL'"
	printf '%s\n' "$fm" | grep -q '^license:[[:space:]]*[^[:space:]]' ||
		bad "SKILL.md frontmatter has no license"
	# The build rewrites this line's value from VERSION. With the key gone,
	# it writes the file through unchanged and ships whatever is committed.
	printf '%s\n' "$fm" | awk '
		/^metadata:[[:space:]]*$/ { inside = 1; next }
		/^[^[:space:]]/ { inside = 0 }
		inside && /^  version:[[:space:]]*"[0-9]+\.[0-9]+\.[0-9]+[^"]*"[[:space:]]*$/ { found = 1 }
		END { exit !found }
	' || bad "SKILL.md frontmatter has no metadata.version line for the build to stamp"
	# The Agent Skills format names the keys a frontmatter may hold.
	extra=$(printf '%s\n' "$fm" | sed -n 's/^\([A-Za-z][A-Za-z0-9_-]*\):.*/\1/p' |
		grep -Ev '^(name|description|license|compatibility|metadata|allowed-tools)$' || true)
	[ -z "$extra" ] ||
		bad "SKILL.md frontmatter holds a key outside the Agent Skills format: $extra"
fi

# ----------------------------------------------------------------- the links
#
# A shipped document links only to shipped documents: REHEARSAL.md and
# CHANGELOG.md live in this folder and stay out of the zip, so a link to one of
# them from SKILL.md or README.md resolves here and dangles for everyone who
# installed the release.

for doc in $(find . -name '*.md' -not -path './dist/*' -not -path './rehearsal/driver/runs/*' | sed 's|^\./||' | LC_ALL=C sort); do
	dir=$(dirname "$doc")
	# Markdown inline links, minus absolute URLs and pure anchors.
	targets=$(sed -n 's/.*](\([^)#][^)]*\)).*/\1/p' "$doc" |
		grep -v '^[a-z][a-z0-9+.-]*://' || true)
	for t in $targets; do
		t=${t%%#*}
		[ -n "$t" ] || continue
		case "$t" in
		@*) continue ;;
		/*) bad "$doc links to an absolute path: $t" ; continue ;;
		esac
		resolved=$(cd "$dir" && readlink -f "$t" 2>/dev/null || true)
		here=$(pwd -P)
		repo=$(cd .. && pwd -P)
		if [ -z "$resolved" ] || [ ! -e "$resolved" ]; then
			bad "$doc links to a file that does not exist: $t"
			continue
		fi
		if ships "$doc"; then
			# A shipped document reaches only shipped documents: anything
			# else resolves here and dangles for whoever installed the zip.
			case "$resolved" in
			"$here"/*) rel=${resolved#"$here"/} ;;
			*) bad "$doc ships, and links outside the skill folder: $t" ; continue ;;
			esac
			ships "$rel" ||
				bad "$doc ships, and links to $rel, which does not"
		else
			# A repository-only document may reach anywhere in the repository.
			case "$resolved" in
			"$repo"/*) ;;
			*) bad "$doc links outside the repository: $t" ;;
			esac
		fi
	done
done

# ------------------------------------------------- no reach into another skill
#
# Shipped prose reaches Symposium by saying what it is doing, in the record's
# own vocabulary, and lets Symposium's documents route from there. Two things
# break that: a path into Symposium's folder, which freezes a layout this
# repository does not own, and an instruction to use the Symposium skill by
# name, which couples to a skill rather than to the work. The install message
# is the one place the skill is named, and it is named to the user.

foreign_paths='toolchain/|~/\.claude/skills|\.claude/skills/|~/\.symposium/'
by_name='[Ss]ymposium skill'
install_section='## Before you start'

for doc in SKILL.md reference/*.md; do
	hits=$(grep -nE "$foreign_paths" "$doc" || true)
	[ -z "$hits" ] || {
		bad "$doc ships, and holds a path into another skill:"
		printf '%s\n' "$hits" | sed 's/^/        /' >&2
	}

	# The skill may be named in its own section, which tells the user to
	# install it. Anywhere else is an instruction to the agent.
	named=$(awk -v pat="$by_name" -v sec="$install_section" '
		/^## / { inside = (index($0, sec) == 1) }
		!inside && $0 ~ pat { printf "%d:%s\n", NR, $0 }
	' "$doc")
	[ -z "$named" ] || {
		bad "$doc ships, and names the Symposium skill outside the install section:"
		printf '%s\n' "$named" | sed 's/^/        /' >&2
	}
done

# -------------------------------------------------------------- no orphans

for ref in reference/*.md; do
	grep -q "$ref" SKILL.md || bad "$ref is not linked from SKILL.md"
done

# ---------------------------------------------------------------------- done

[ "$fail" -eq 0 ] || exit 1
say "lint: frontmatter, foreign references, links, orphans"
