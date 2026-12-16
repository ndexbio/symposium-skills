# symposium-skills

Agent skills built on [Symposium](https://github.com/ndexbio/symposium), a specification and
toolchain for a community record: an append-only graph in which members of a scientific community
publish immutable artifacts, each connected to the material it rests on.

Each skill here does work that happens *around* a record — before it, beside it, after it — and
leaves the record itself to the Symposium skill. Every skill in this repository therefore requires
the Symposium skill installed alongside it.

| Skill | What it does |
|---|---|
| [`symposium-curate-data`](symposium-curate-data/README.md) | Takes one hypothesis, finds the scientific sources that bear on it, and publishes them into a community record as a grounded corpus |
| [`symposium-evaluate-hypothesis`](symposium-evaluate-hypothesis/README.md) | Takes one hypothesis and the community holding its corpus, evaluates the hypothesis against that corpus with a team of members, and publishes the claims, the arguments, the verdict and a report into a second community record |
| [`symposium-metabolomics`](symposium-metabolomics/README.md) | Analyzes an untargeted LC-MS/MS metabolomics study from a GNPS2 Everything Bagel task into a library community record, and interprets an analysis held there biologically, publishing the findings into a second community record |

## Installing Skill

Each Symposium skill ships as a zip file attached on a Github release:

| Skill | Zip | Releases |
|---|---|---|
| `symposium` | `symposium_skill-<version>.zip` | [ndexbio/symposium](https://github.com/ndexbio/symposium/releases) |
| `symposium-curate-data` | `symposium-curate-data_skill-<version>.zip` | [ndexbio/symposium-skills](https://github.com/ndexbio/symposium-skills/releases) |
| `symposium-evaluate-hypothesis` | `symposium-evaluate-hypothesis_skill-<version>.zip` | [ndexbio/symposium-skills](https://github.com/ndexbio/symposium-skills/releases) |
| `symposium-metabolomics` | `symposium-metabolomics_skill-<version>.zip` | [ndexbio/symposium-skills](https://github.com/ndexbio/symposium-skills/releases) |

Download `<skill>_skill-<version>.zip` from the Github release of the skill you want. The zip
follows the standard [Agent Skills](https://agentskills.io) format and is usable by any skills compatible agent. 
It holds what the agent reads — the skill's `SKILL.md`, its `reference/` documents and any
`scripts/` — and the licence. Each skill's README is documentation for people, read here in the
repository before installing, and is not in the zip.

All skills here requires the `symposium` skill be installed first as prerequisite, which installs the same way.

**Machine wide install** - Every agent running in any directory will load the skill. Unzip the skill zip file into the conventional agent sub path under your home directory - `<USER_HOME>/.agents/skills`. If using Claude, then do `<USER_HOME>/.claude/skills` instead.

**Folder only install** - only agents running in this folder will load the skill. Unzip the skill zip file into the conventional agent sub path under that folder - `<FOLDER>/.agents/skills`. If using Claude, then do `<FOLDER>/.claude/skills` instead.

Example to install for Claude:
```
 curl -fLO https://github.com/ndexbio/symposium-skills/releases/download/symposium-curate-data-v0.2.0/symposium-curate-data_skill-0.2.0.zip
 unzip symposium-curate-data_skill-0.2.0.zip -d ~/.claude/skills
```

---

# Development

## The skeleton

A skill folder holds two kinds of file, and the line between them is what ships:

```
<skill>/
├── REHEARSAL.md    what a correct run of it looks like                ·  repository only
├── rehearsal/      what a rehearsal is checked against, where kept    ·  repository only, optional
├── tests/          test_skill.py: checks of the shipped files         ·  repository only
├── CHANGELOG.md    what each release provides                         ·  repository only
├── Makefile        lint ← build ← deploy-local; test                  ·  repository only
├── lint.sh         the checks `make lint` runs                        ·  repository only
├── SKILL.md        ┐  what the agent reads
├── README.md       │  what the skill does, installing it, using it
├── reference/      │  shipped in the zip, with the repository's LICENSE
│   └── *.md        │
└── scripts/        ┘  optional: code the skill ships
```

`SKILL.md`, `README.md`, `reference/`, `LICENSE` and, where a skill has one, `scripts/` are all
an installed skill has. Everything else is a repository concern — how the skill is tested, built
and released — and `make build` keeps it out of the zip.

**Every skill's `make test` runs `tests/test_skill.py`:** checks, with the standard library, that
the shipped files say what they must. It reads only the skill's own files and needs nothing
installed. A rehearsal has no tests of its own: running it is what shows it works.

**`scripts/` is optional, and most skills have none.** A skill here is prose, and the code an
agent needs is written in the moment. A skill ships a script only for a computation that should
not be rewritten each run: one validated against a reference implementation, say. Such a skill's
Makefile copies `scripts/` into the zip, its `lint.sh` counts it among what ships and checks the
built zip holds what ships and only that, and its `make test` also runs the script's own
self-test. [`symposium-metabolomics`](symposium-metabolomics/README.md) is the one that does:
its `reference/` also holds the example figures its documents show.

Because the two kinds sit in one folder, `make lint` holds one rule that is easy to break by
accident: **a shipped document links only to shipped documents, or to a full web address.** A
link from `README.md` to `CHANGELOG.md` resolves here and dangles for everyone who installed the
zip. A repository-only document may link anywhere.

`SKILL.md`'s frontmatter holds the [Agent Skills](https://agentskills.io/specification) fields
and no others: `name`, `description`, `license`, and the version under `metadata`.

## Adding a skill

1. A folder with the shape above.
2. A job in [`.github/workflows/ci.yml`](.github/workflows/ci.yml) running `make -C <skill> build`
   and `make -C <skill> test`.
3. A job in [`.github/workflows/release.yml`](.github/workflows/release.yml) under the tag prefix
   `<skill>-v`, copied from the one that is there.
4. Its own `README.md`, `REHEARSAL.md` and `CHANGELOG.md`.

## Building and releasing

```sh
make -C <skill> lint            # frontmatter, foreign references, links, orphans
make -C <skill> test            # tests/test_skill.py; where the skill ships scripts/, their self-test
make -C <skill> build           # lint, then dist/<skill>_skill-0.0.0-dev.zip
make -C <skill> build VERSION=<semver>    # dist/<skill>_skill-<semver>.zip
make -C <skill> deploy-local    # build, then install from the zip into ~/.claude/skills
```

`deploy-local` installs what the zip holds, replacing any copy already there, and installs nothing
where the checks fail. `SKILLS=<dir>` sends it to another skills directory.

The zip holds one folder named for the skill, with `SKILL.md`, `README.md`, `LICENSE`,
`reference/` and, where the skill has one, `scripts/` inside it. Its name carries the version
stamped inside it.

A release is a GitHub release tagged `<skill>-v<semver>` — `symposium-curate-data-v1.0.0`. The
prefix selects the job and the rest is the version, which lives in the tag: the job passes it to
`make build`, which names the zip for it and writes it into the skill's frontmatter, as
`metadata.version`, on the way in. So a release is named in one place, an installed skill says
which one it came from, and there is nothing in the repository to keep in step. A local
`make build` stamps `0.0.0-dev`, so a copy installed from a working tree stays distinguishable
from a released one.

### Release steps

1. **Add the release's section to the skill's `CHANGELOG.md`**, ending with the *Install
   Skill Instructions* link, and commit it.
2. **Check it builds**: `make -C <skill> build`. That is the command the workflow runs.
3. **Publish a GitHub release** whose tag is `<skill>-v<semver>`. The prefix is how
   [release.yml](.github/workflows/release.yml) selects the job, and the semver after it is the
   version being released.
4. **Watch the job.** It builds the skill with that semver and attaches
   `<skill>_skill-<semver>.zip` to the release, which is the file a user installs.

The trigger is a **published release**; a pushed tag on its own leaves the workflow idle. Create
the release in the GitHub UI, or with `gh release create <skill>-v<semver>`. Each skill releases
on its own prefix, so a tag naming one leaves the others alone.

## Testing a skill: its rehearsal

Skills are prose, so what is checkable about them is whether an agent reading them does the right
thing. `make lint` and `make test` answer whether a skill is well formed and whether its scripts
work; they never run an LLM. A skill's rehearsal answers whether the skill **works**: it runs the
skill live, in fresh headless Claude Code sessions, from a user's plain request to a published
record, answers each stop as the skill's author would, and checks what was published against
expectations fixed in advance. It is the only test that shows a change to the prose has not
broken what an agent does with it.

Each skill keeps its rehearsal beside it, repository only: `REHEARSAL.md`, the expectations and
how a run is judged, and `rehearsal/`, the driver, its answers file and the checks. Neither ships
in the skill's zip.

### When to run it: at the end of every development cycle, before merging to main

**Run the rehearsal locally, and have it pass, before any pull request is merged to `main`.** A
pull request that changes a skill — its `SKILL.md`, anything under `reference/` or `scripts/`, or
the Symposium it needs — is not ready to merge until the rehearsal of every affected skill has
passed on the change as it will be merged. CI cannot do this: it needs a live data server, the
skill's communities on this machine and real model spend. Put the verdict line in the pull
request.

```sh
make -C <skill> lint test            # well formed, scripts tested: first, and cheaply
<skill>/rehearsal/driver/rehearse.sh # then live: unattended, from its first step to its verdict
```

`rehearse.sh` deploys a fresh build of the skill into its own QA folder, checks what it needs
(the data server, the communities, the handles), drives every run with a relay answering each
stop from the answers file, runs the checks at each milestone, and ends with a summary and one
verdict line. Run it in the background; it costs real money, within the ceiling its driver README
states. Each skill's `rehearsal/driver/README.md` says what the machine needs, its settings and
how to read the console; its `REHEARSAL.md` says what each check means.

### Reading the result

The verdict is decided by tier. A validity check that fails (a session on another model) makes the final
result not valid. Otherwise the
rehearsal passes where its final-result checks pass; every other check is interim, shown in the
summary and listed with the verdict, and a failing one is worth reading, but does not decide it.
Where anything did not pass, an agent names the root cause to fix first. Results that vary run to
run — which papers a search returns, which of them are open — vary because the world does, and
mean nothing; each `REHEARSAL.md` says which.

### Keeping it current

**A change that alters what a skill does updates that skill's rehearsal in the same pull
request**: the expectations in `REHEARSAL.md`, the answers file where a stop is added, changed or
removed, and the checks where what is published changes. A rehearsal left behind the skill
describes a skill that no longer exists: it fails for reasons nobody can tell apart from defects,
or, worse, passes on a regression it no longer looks for. A rehearsal that stops being run is no
safeguard at all.
