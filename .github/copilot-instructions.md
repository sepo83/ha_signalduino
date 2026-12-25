# Copilot instructions for ha_signalduino

## Safe file-writing workflow

Apply these rules to all agent edits in this repository:

1. Never edit the same file from concurrent tool calls, parallel subagents, or overlapping edit operations.
2. Do not combine an edit with a read, test, lint, or diagnostic tool call for the same file in parallel. Wait until the write tool has completed successfully before starting any follow-up operation.
3. Modify several files sequentially, not in parallel. Within one file, combine related changes into a single edit operation whenever possible.
4. If a save/tool call remains in a `Saving`, `Writing into file`, pending, or otherwise incomplete state, do not start another write, retry the same write, or edit the file through a different mechanism. Treat the first operation as still active.
5. After a file write completes, verify the result with one read or error check before making another change to that file.
6. Use the provided file-editing tools. Do not use shell redirection, temporary replacement, or external scripts to work around an incomplete save.
7. Keep each change set small and finish validation before moving to another file. A stalled operation must be reported with the exact file and last completed tool result instead of guessing whether the write succeeded.
8. Before final review, run `git diff --check` and the relevant tests only after all file writes are confirmed complete.

## Current documentation

For multi-step implementation, read `docs/DEVELOPMENT.md`, `docs/ARCHITECTURE.md`, and `docs/ROADMAP.md` before editing. Use `docs/archive/FINAL_REVIEW.md` only as the historical release-review record; update current architecture and status documents after validated work.
