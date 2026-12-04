# I-0006 assignments and dependency gates

Coordinator K alone reserves identifiers, changes research records, approves scientific criteria and integrates/releases. Approved plan archived beside this file; initial pin 5d229617991ccc805cb9df89a742f347f5e40c47. Worktree /tmp/origins-plan preserves the author’s original checkout and untracked conversation file.

| Role | Inputs | Allowed writes | Check and completion |
| --- | --- | --- | --- |
| S (gpt-6-luna) | Initial pin, approved plan, prior source audit search log | data/fresh_challenge/search/ | Bounded searches, exact query/source/access log, candidate IDs, original-byte hashes, official recipient and unsent request; stop at time/candidate cap |
| D (gpt-6-luna) | Initial pin, S catalog, Q-0004/T-0007/Q-0006 | data/fresh_challenge/qualification/ | Every candidate classified with all minimum-field gaps; select by completeness/numeric/calibration/stable ID, hide eligible test responses |
| P (gpt-6-luna) | Initial pin, existing surface solver/tests, subsequent detailed protocol commit | analysis/fresh_challenge.py, tests/test_fresh_challenge.py, data/fresh_challenge/synthetic*.json, docs/FRESH_CHALLENGE_INTERFACE.md | First propose interface without implementation; after protocol commit implement CLI and pass synthetic/solver checks before any empirical inputs |
| V (fresh context, assigned after implementation) | Pinned implementation commit, manifest, reproduction commands | Independent review report only | Clean checkout and new environment, independent dose/balance/metric, adversarial validation and complete replay |

Every handoff reports status (ready/needs_review/blocked), actual inputs including hashes/access, artifacts, commands/results and unresolved limits. No executor creates records, changes scientific criteria, publishes, merges, contacts authors or spawns agents. K admits results only after review. Stage 7 analysis is assigned in a separate context after controls pass; final V is fresh.

No numerical test outcomes were opened during interface design. Exact source reading and future test access must be recorded rather than described as laboratory blinding.
