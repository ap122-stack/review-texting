# 5 Ollama HIPAA helper bots

Local-only helpers for this review-texting app. They run with Ollama on the practice PC/server so prompts stay on that machine.

## Hard rules
- No PHI ever: no patient names, phone numbers, visit details, CSV rows, screenshots with real data, keys, or .env values.
- Fake/sample data only. Masked numbers only (`***-***-0101` style).
- Bots advise; humans approve. Bots never send texts, change settings, merge code, or turn live mode on.
- Keep Ollama bound to localhost. Do not expose port 11434 to the internet.
- If a prompt contains real patient data, stop and delete it. Do not paste it into GitHub, Claude, Muse, or any cloud AI.

## The 5 bots
1. **privacy-guard** - checks text/code/logs for PHI, secrets, real numbers, review gating.
2. **checklist-coach** - walks staff through fake-data Windows checklist steps 18-25 in simple words.
3. **message-writer** - drafts neutral review texts: practice name, thank you, honest review link placeholder, STOP. No health details, no incentives.
4. **support-triage** - turns staff problem reports (no PHI) into pass/fail notes for HANDOFF.md.
5. **ui-reviewer** - reviews UI screenshots/descriptions with fake data only; simple language, clear DEMO badge, obvious per-patient toggle.

## Run one
```bat
ollama create privacy-guard -f ollama-bots\privacy-guard.Modelfile
ollama run privacy-guard
```
Repeat with the other Modelfiles. Suggested base model is in each file; change it to a model the PC can run.
