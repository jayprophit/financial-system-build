# Failure-and-recovery protocol (concise, shared-environment)

Applies to all Pi chats working in the shared Codespace (`/workspaces/genesis-portfolio`) and to
`financial-system-build`. Never claim execution, publication, compatibility or acceptance without
verified evidence.

1. **Detect, don't guess.** Record the exact failing command, exit code, job/run ID, commit SHA and
   raw error line. If a UI/session drops, treat the command as **not executed** until output is read.
2. **Bounded retry.** Retry at most once after a short pause. If the second attempt fails the same
   way, stop retrying and switch channel: hosted GitHub Actions job, local repo verification, or
   another authorised worker. Never sit in a reconnect loop.
3. **Checkpoint before action.** For any multi-step remote action, first run a read-only probe
   (`pwd && git rev-parse HEAD && git status --short`) and keep each command short and idempotent.
   Avoid bypassing normal cleanup with forced exits or suppressed warnings.
4. **Preserve before repair.** Never delete, reset, force-push, rebase shared branches, or rebuild
   another chat's worktree/Codespace. Work only in your own branch/worktree; failed runs, logs and
   snapshots are kept as evidence.
5. **Isolate the fault.** Classify: (a) transport/UI (reconnect, extension host crash), (b) tool or
   dependency missing, (c) resource limit (disk < ~4 GiB free, CPU/RAM), (d) code/test defect,
   (e) external authority gate. Do not modify code to fix a transport fault.
6. **Storage and concurrency guard.** Check `df -h /workspaces` before installing anything; defer
   large SDKs, never fill the volume; run heavy builds serially and lightweight checks concurrently.
7. **Fix smallest cause with regression evidence.** Reproduce the failure locally/hosted, patch the
   root cause (not the assertion), add a regression test, rerun the affected suite and then the
   exact-commit hosted CI. Stale generated artifacts are regenerated with the authoritative
   generator, never hand-edited.
8. **Atomic publication.** Commit on a dedicated branch; verify the commit exists and CI result
   matches that exact SHA before reporting success. If CI is queued/failed, say so.
9. **Escalate clearly.** When blocked, report: what was attempted, exact evidence, remaining
   prerequisite and the next executable batch that does not depend on it — then continue that
   independent work.
10. **Financial/safety invariants stay on.** £0 new expenditure; no live trades, payments,
    transfers, credential expansion or real-funds operations without separate owner authorisation;
    independent acceptance is never self-issued.

## Stop and escalation policy

**Stop immediately (do not retry, do not work around) when any of these is true:**

- The action would breach an authorisation boundary: merging a PR, bypassing owner approval,
  expanding credentials, spending money, enabling live execution, or modifying another chat's
  branch/worktree or the preserved Special Sniffle codespace.
- Required authority is missing or ambiguous (owner decision, independent acceptance, licence
  permission), or evidence would need to be fabricated, weakened or hand-edited.
- A failure indicates data loss, corruption, credential exposure, cross-tenant leakage, financial
  invariant violation, or irreversible/destructive effect.
- Storage headroom falls below ~2 GiB free, or a build risks exhausting shared CPU/RAM/storage.
- Two bounded retries of the same operation fail, or the same transport/UI disconnect recurs three
  times in one session.
- A command would affect shared state outside your assigned repository scope.

**Escalate with this exact payload (no prose-only handoff):**

1. What was being attempted (batch ID, repository, branch, worktree).
2. Exact command(s) and exit codes; run/job/PR/issue IDs and commit SHAs.
3. Raw error output (verbatim, sanitised of secrets) and when it occurred.
4. What was already verified and what remains unverified.
5. Fault classification (transport, dependency, resource, code, external gate) and why lower
   retries/fallbacks did not apply.
6. The smallest decision or access needed from the owner/orchestrator.
7. Safe state left behind (HEAD SHA, clean/dirty status, no partial push) and the next independent
   batch that can proceed without the blocked item.

**Routing:** repository blockers -> that repository's GitHub issue/PR plus the Projects Pi
orchestrator; cross-repository contracts -> Agent-Bridge / Agent-Bridge-Comm; durable work records
-> Hive Mind (stable work ID, retries and failed attempts preserved separately from success).

**After escalation:** continue only work that is independent of the blocked item; re-check the
gate before resuming. Do not self-approve, self-merge, self-acknowledge, or mark an escalated item
complete.
