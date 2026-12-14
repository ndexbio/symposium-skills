#!/bin/sh
# Checks that make this skill loadable and whole. Repository only; not shipped.
#
# Usage: ./lint.sh              the source checks
#        ./lint.sh --zip <zip>  what a built zip holds, and only that
set -eu

cd "$(dirname "$0")"

# ------------------------------------------------------------- a built zip
#
# The zip holds what an installed skill has and nothing the repository keeps for
# itself: the tests, the rehearsal and its fixture, the changelog, the build files.

if [ "${1:-}" = "--zip" ]; then
	zip=$2
	names=$(python3 -m zipfile -l "$zip" | awk 'NR>1 {print $1}')
	zfail=0
	for want in SKILL.md LICENSE requirements.lock.txt scripts/qcrsc.py scripts/run_limited.py scripts/runtime.py; do
		printf '%s\n' "$names" | grep -qx "symposium-metabolomics/$want" ||
			{ printf 'FAIL: %s does not hold %s\n' "$zip" "$want" >&2; zfail=1; }
	done
	printf '%s\n' "$names" | grep -q '^symposium-metabolomics/reference/.*\.md$' ||
		{ printf 'FAIL: %s holds no reference document\n' "$zip" >&2; zfail=1; }
	stray=$(printf '%s\n' "$names" | grep -Ev '^symposium-metabolomics/(SKILL\.md|LICENSE|requirements\.lock\.txt|reference/.*|scripts/.*)?$' || true)
	[ -z "$stray" ] || { printf 'FAIL: %s holds what should not ship:\n%s\n' "$zip" "$stray" >&2; zfail=1; }
	[ "$zfail" -eq 0 ] || exit 1
	printf 'lint: the zip holds what ships, and only that\n' >&2
	exit 0
fi

SKILL="symposium-metabolomics"
fail=0

say() { printf '%s\n' "$*" >&2; }
bad() { say "FAIL: $*"; fail=1; }

# What ships: SKILL.md, reference/ (its documents and the figures they show),
# scripts/ and requirements.lock.txt, with the repository's LICENSE. README.md is read in the
# repository, before installing; it and everything else stay out of the zip.
ships() {
	case "$1" in
	SKILL.md | requirements.lock.txt | reference/* | scripts/*) return 0 ;;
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

for doc in $(find . -name '*.md' -not -path './dist/*' -not -path './.venv/*' -not -path './rehearsal/driver/runs/*' | sed 's|^\./||' | LC_ALL=C sort); do
	dir=$(dirname "$doc")
	# Markdown inline links, minus absolute URLs and pure anchors.
	targets=$(sed -n 's/.*](\([^)#][^)]*\)).*/\1/p' "$doc" |
		grep -v '^[a-z][a-z0-9+.-]*://' || true)
	for t in $targets; do
		t=${t%%#*}
		[ -n "$t" ] || continue
		case "$t" in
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

# A link to a section names a heading that is there: renaming a heading would
# otherwise leave its links pointing nowhere, with nothing to say so. Anchors
# are the headings slugged the way GitHub renders them.
anchors=$(python3 -I - <<'EOF'
import pathlib, re

def slugs(path):
    found, seen, fenced = set(), {}, False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.lstrip().startswith("\x60" * 3):  # a code fence
            fenced = not fenced
            continue
        m = None if fenced else re.match(r"#{1,6}\s+(.*?)\s*#*\s*$", line)
        if not m:
            continue
        slug = re.sub(r"[^\w\- ]", "", m.group(1).lower()).replace(" ", "-")
        n = seen.get(slug, 0)
        seen[slug] = n + 1
        found.add(slug if n == 0 else f"{slug}-{n}")
    return found

skip = ("dist", ".venv")
for doc in sorted(pathlib.Path(".").rglob("*.md")):
    if doc.parts[0] in skip or "runs" in doc.parts:
        continue
    text = doc.read_text(encoding="utf-8")
    for target, anchor in re.findall(r"\]\(([^)#\s]*)#([^)\s]+)\)", text):
        if re.match(r"[a-z][a-z0-9+.-]*:", target):
            continue
        dest = (doc.parent / target) if target else doc
        if dest.suffix != ".md" or not dest.is_file():
            continue
        if anchor not in slugs(dest):
            print(f"{doc} links to a section {target or doc.name} does not have: #{anchor}")
EOF
)
if [ -n "$anchors" ]; then
	while IFS= read -r line; do bad "$line"; done <<ANCHORS
$anchors
ANCHORS
fi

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

# ------------------------------------------------- nothing kept as local files
#
# What a run keeps, it keeps in the record: artifacts, files they cite, and
# Messages. The skill this one was built from kept versioned folders of files,
# and its words for them are how that habit would come back: a file name with a
# version in it, a versioned folder, a hand-off package, a record kept as a
# YAML or a log on disk. The run's own folder and its working file are the one
# place local state belongs, and they are named in SKILL.md.

local_files='_vN|_v[0-9]+\.|tables_v|figures_v|analysis_code_v|hand-off package|handoff package|hypothesis_record|user_supplied_input_files|input_prompt_v|input_files_manifest|decision_log|standing_preferences|standing-preferences'

# A link's target is a heading's anchor, not a file the run keeps: "#3a-intake-and-standing-
# preferences" names a section. Targets are blanked before the words are looked for.
for doc in SKILL.md README.md reference/*.md; do
	hits=$(sed -E 's/\]\([^)]*\)/]()/g' "$doc" | grep -nE "$local_files" || true)
	[ -z "$hits" ] || {
		bad "$doc ships, and keeps something as a local file where the record should hold it:"
		printf '%s\n' "$hits" | cut -c1-160 | sed 's/^/        /' >&2
	}
done

# -------------------------------------------------------------- no orphans

for ref in reference/*.md; do
	grep -q "$ref" SKILL.md || bad "$ref is not linked from SKILL.md"
done

# A section is named by its title, and linked by it: "Section 13A" or "§3" tells a reader nothing.
for doc in SKILL.md README.md reference/*.md; do
	hits=$(grep -nE '\bSections? [0-9]|§' "$doc" || true)
	[ -z "$hits" ] || {
		bad "$doc ships, and refers to a section by number instead of by its title:"
		printf '%s\n' "$hits" | cut -c1-160 | sed 's/^/        /' >&2
	}
done

# SKILL.md is read whole whenever the skill is used: kept under 500 lines, the rest in reference/.
lines=$(wc -l <SKILL.md | tr -d ' ')
[ "$lines" -le 500 ] || bad "SKILL.md is $lines lines; keep it under 500 and move detail to reference/"

# ---------------------------------------------------------------------- done

[ "$fail" -eq 0 ] || exit 1
say "lint: frontmatter, foreign references, links, local files, section titles, length, orphans"
