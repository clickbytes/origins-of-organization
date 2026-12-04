# Working in this repository

The first engineering goal is a reusable simulation framework for material interactions at different resolutions in 2D and 3D. Read the [framework study](docs/SIMULATION_FRAMEWORK.md) for what has run, the validity limits and the next implementation task. The [research programme](docs/RESEARCH_PROGRAMME.md) gives the scientific questions for polymers, minerals and nucleic-acid droplets. Select the observable before choosing the geometry or solver.

Whoever you are, a person or an agent, read this before changing anything. Why each rule exists is in [docs/FRAMEWORK.md](docs/FRAMEWORK.md); this file is how to work.

## Start or resume a session

1. Read [build/BRIEF.md](build/BRIEF.md). It is generated, it holds the state in computed numbers, and it leads with what has already been overturned.
2. Run `python research.py work`. It lists what the project can do unaided (`data`) apart from what waits for the author or for someone outside.
3. Inspect `git status --short --branch` and compare it with what you were told. If the branch has moved, read the intervening commits before repeating work. Preserve other contributors' edits.
4. Open only the records of the task in hand: `python research.py context ID` prints one record and what it rests on.

For a simulation task, use the project [verify-simulation skill](.claude/skills/verify-simulation/SKILL.md) and its replay guide.

## The rule that matters most

**When a new thread opens while something is unresolved, write the unresolved thing down before going further.** A thing owed is a task (`python research.py new task "TITLE"`); a fork in the thinking is a question. Record it even when it looks trivially resumable.

## What each kind of record is

| Kind | Folder | What it holds | What may change |
| --- | --- | --- | --- |
| claim | `claims/C-NNNN.md` | one statement, its evidence, the competing reading, what would end it | its status, never its statement |
| question | `questions/Q-NNNN.md` | a fork in the thinking, what would close it, what it needs | status; dated lines are appended |
| decision | `decisions/D-NNNN.md` | a reformulation of the hypothesis, a criterion, a falsifier, a definition, or a rule of this repository | nothing; a later decision supersedes it |
| task | `tasks/T-NNNN.md` | a thing owed | status, with a line saying by what |
| source | `sources/S-NNNN.md` | one publication or dataset and how far it was read | its reading level, as it is read further |
| iteration | `iterations/I-NNNN.md` | one question taken from a prediction to a decision | filled in order; the prediction is fixed before the result |

`python research.py new KIND "TITLE"` makes one from its template with the next identifier. `python research.py set ID FIELD VALUE` changes one field and is undone if the validator refuses it. An identifier is never reused and a record is never deleted.

## How claims are handled

- **Evidence is append-only. Claims change status. The hypothesis gets reformulated.** These are three kinds of object and are not edited as if they were one.
- **Assumed and derived are kept apart.** An input of a model is a claim of type `assumption`; a result names the assumptions it rests on in `assumes`.
- **A claim is not reworded to earn a status.** If the statement was wrong, it becomes `refuted` or `withdrawn` and a new claim says the right thing.
- **Novelty is recorded honestly**: `known`, `reformulation`, `new` (not found in a literature search the record describes; not a claim of priority) or `unknown` (no search yet). Most mechanisms have precedents.
- **Do not introduce a parameter only to fit an expected result.**
- **Never add a claim to the manuscript prose.** Add the record; the table follows.

## How sources and numbers are handled

- A source carries its **reading level**: `fulltext`, `abstract`, `extract`, `secondary` or `not read`. **An abstract supports its own words and nothing more.**
- A claim carries a mark saying whether its statement was found in what was read of its source: `found`, `found in part`, `differs`, `not found`, `not compared`. `not compared` is an honest value and `found` on a guess is not. `not found` is not *false* and `found` is not *true*.
- **The pass that marks does not correct, and the pass that finds a gap does not fill it.** A correction is its own pass.
- A figure is quoted with its denominator, its unit and its date. An absence carries the queries used to look for it.
- A measured negative and a missing observation are different things; say which one it is.
- Repeated reporting of one observation is not independent replication.
- Every number in the manuscript comes from a record or from a script listed in the [analysis guide](analysis/README.md). A number typed twice drifts.

## An iteration

One iteration takes one question to a decision, lives on one branch `version/0.Y` and ends with one release, `0.Y.Z`.

1. Open it from `main`: `python tools/release.py --open 0.Y --question Q-NNNN`. It makes the branch, sets the version to `0.Y.0` and makes the iteration record. Write the **prediction before the result**, with what each outcome would mean, and commit it on its own.
2. Do the work on the branch, or on `research/<topic>` branches that enter it. Record the method: entities, inputs with version or checksum, the command, the seed.
3. Close it: fill *Result*, *Decision* and *What it opens*; record the claims; set the question's status; add the changelog entry with the way it cut. Recommend one next question and say why it has priority.
4. Report to the author in the same order: what was decided, what it changes in the hypothesis, what it opens.

About every third iteration consolidates (turns `checked` claims into `derived` ones, searches the literature for claims whose novelty is `unknown`); a review of the whole programme for errors, drift and overclaims comes before every change of the formulation.

## Branches and versions

| Branch | What it is | What may be done to it |
| --- | --- | --- |
| `main` | an index: it always holds the highest released version, and its version is always *released* | only the author's merge of a `version/0.Y` branch, by pull request, always as a merge commit. That merge is the release |
| `version/0.Y` | one iteration and one version, `0.Y.Z`; exactly one is open at a time | the work of that iteration, and the merges of `research/*` branches. Closed with `--close`, then merged into `main`. It stays after the release; the truth about a version is its tag `v0.Y.Z` |
| `research/<topic>` | a parallel thread | work freely; it enters the open `version/0.Y` branch, never `main` |

There is no `next`. A version is *in progress* until `CHANGELOG.md` has a section for it and *released* once it has; both are read from the files, and the `branch` check warns, and fails nothing, when `main` is in progress or `version/0.Y` holds another number.

- **Push no version tag.** The pipeline sets it when `version/0.Y` is merged into `main`. A tag and a branch never share a name.
- **A research branch carries no version number** and enters the open version branch. After a merge run `python build.py` and commit what it regenerates; never join a generated file by hand. Where generated files conflict, take either side, resolve the conflict in the sources, then build.
- **Reserve identifiers on the open version branch before parallel branches make records**, or two branches will give the same number to different things.
- **The number is `0.Y.Z`.** `Y` is the iteration and `Z` an erratum to it. Whether the formulation changed is not in the number: it is the field `formulation: changed` of a decision record, and a column of [VERSIONS.md](VERSIONS.md). A change of the formulation needs the author's approval of the pull request. Tooling and rules take no number.
- Close a version with `python tools/release.py --close` on its branch: it needs a closed iteration of that version and a non-empty *Unreleased* in the changelog.
- Merge with a merge commit, never squash or rebase, so that the iteration's history stays on `main`; set the repository to allow merge commits only.

## Before a commit, before a version

```sh
python build.py --check     # before every commit; the gate runs it too
python build.py --test      # before a version: every suite, each seen to pass on its own
```

- **Never hand-edit a generated file**: `README.md`, `TODO.md`, `OPEN_QUESTIONS.md`, `claims/README.md`, everything under `build/`.
- One substantive change per commit. The message says what was overturned, not only what was added.
- A command that gates a commit is never piped through a filter, and commit and push are joined by a condition (`&&`), never by a semicolon.
- After a change of status, read `python research.py stat` before writing the message: the record and the report of it are one step.
- Verify the remote branch points to your commit before reporting that something is published.

## Division of labour

- **The author's part**: scope, which variant of the hypothesis to keep, contact with other people, and anything that puts material in front of others. Put such a thing as a task of sort `decide`: a choice between stated options with their costs, never an open problem.
- **The project's part**: analysis, verification, drafting, keeping the record consistent, and proposing criteria and falsifiers.
- Treat a suggestion as a hypothesis to examine. If the evidence points elsewhere, say why. When two explanations fit one observation, name the measurement that would tell them apart.

## The clickbytes index

This project is one of several compiled into the README of [clickbytes/clickbytes](https://github.com/clickbytes/clickbytes). The index runs `python tools/findings.py` on a clone of `main` and ranks what it prints; it reads nothing else. So what reaches the index is what the records say: each claim's title, type, status, novelty, short and full statements, assumptions, sources, evidence and competing explanation. Links in exported Markdown sections resolve relative to the record's path. An open question can carry a dated *Measurement gap* with the scope and search log.

- **Write a claim's title so that it stands alone**, outside this repository: it is what the index shows.
- At close, compare the iteration results, controls, sensitivity checks and missing observations with the exported records. Link each result that changes the interpretation to a claim or open question. Identify post hoc comparisons and retain the original scores.
- **Keep `tools/findings.py` when updating the tooling.** Its shape, `clickbytes-findings/1`, is a contract with the index: a key is never removed or renamed under that number. `tests/test_findings.py` holds it.
- On a push to `main`, `.github/workflows/findings.yml` tells the index to compile again. Without the secret `CLICKBYTES_DISPATCH_TOKEN` it does nothing, and the index picks the change up on its daily run.

## Language

The repository is written in English. Working conversation may be in another language; sources in their original language stay as they are, with an English version beside them where one is needed.
