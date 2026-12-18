# How Muse and Claude work together

One shared place = shared brain. This folder holds the rules and the handoff file for any project in this repo.

## Who does what

| Who | Best job |
|---|---|
| **Claude / Claude Code** | Build, code, long writing, deep edits, complex files |
| **Muse** | Plan, research, check and test, use accounts/browser/files, package, remind, follow through |
| **Anirudh** | Pick direction; approve sending, publishing, spending, merging |

Jobs can be swapped when needed. The rule: one owner per task, not both doing the same thing.

## The loop

1. **Goal:** Anirudh says the outcome in plain words.
2. **Plan:** Muse writes a short plan and a done checklist.
3. **Build:** Claude builds one chunk on its own branch.
4. **Handoff:** Claude updates `collab/HANDOFF.md`: Done / Not done / Tests / Risks / Next step.
5. **Check:** Muse reads the handoff, tests or audits, finds problems, and writes the next task.
6. **Approve:** Anirudh says yes or no on the big calls.
7. Repeat until done.

## Rules

- Code work: one branch and one pull request per chunk. Tests must be green before merge.
- Nobody publishes, sends, spends, deletes, or merges without Anirudh's approval.
- No passwords, API keys, or real patient, customer, or student data in GitHub or shared docs. Fake sample data only.
- Whoever finishes a session updates `collab/HANDOFF.md` before stopping.
- If unsure, write the question in `collab/HANDOFF.md` instead of guessing.

## Starting a new session

Paste this into Claude (or give it to Muse):

> We are working as a team: you build, Muse plans, checks and packages, and I approve big decisions. Read `collab/HANDOFF.md` first. Keep it short and plain. No passwords, API keys, or real private data in the repo. Use fake sample data only. Work on a branch for code and record exact test results. If something is not tested, say so. End the session by updating `collab/HANDOFF.md` and telling me: what changed, the test result, and the one next step.

## Later option

- Direct Muse to Claude chat: needs a Claude API key and a custom connection in Muse (costs money per use).
- Shared GitHub: both write issues and PR comments (free, slower, better audit trail).

Start free with GitHub and HANDOFF. Add the API only if relaying becomes the bottleneck.
