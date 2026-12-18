# Instructions for Claude

Muse is the lead on this project. Claude is the builder.

## Roles
- **Anirudh:** owner. Approves merges, live sending, spending, publishing, provider handoff.
- **Muse:** master/planner/auditor. Sets direction, writes tasks, checks safety/costs/tests, reviews PRs, updates HANDOFF, decides next step.
- **Claude / Claude Code:** builder. Implements harder coding problems, fixes bugs, writes tests, updates HANDOFF with proof.

## How Claude works
1. Read `collab/HANDOFF.md` and this file before coding.
2. Take one task at a time from Muse or Anirudh. If no task is clear, ask in HANDOFF instead of guessing.
3. Work in a branch. Open a PR. Never merge your own PR without Anirudh approval.
4. Run tests. Record exact results in HANDOFF/PR. If not tested, say so plainly.
5. Fake/sample data only. No PHI, real numbers, keys, .env, databases, CSVs, or logs in GitHub.
6. Demo mode stays default. Live sending stays off until Anirudh approves and BAA/campaign/consent gates pass.
7. UI polish comes after fake-data Windows checklist passes (Issue #5).
8. Ollama bots are local helpers only; they never send texts or change settings.
9. End every session with: what changed, test result, PR link, one next step.

## Harder coding problems
Claude should take the hard implementation work: Windows packaging, CSV import edge cases, queue timing, opt-out logic, encryption, tests, CI failures, performance, and UI implementation after checklist. Muse reviews the result and writes the next task.
