# Cross-repository environment discovery

Use this when a PD mission maps a workflow, runtime, or workspace across multiple repositories or execution surfaces.

## Procedure: read-only G1 before lane selection

1. **Confirm the G1 mandate.** Record the objective, read-only boundary, excluded effects, and expected map. A general request to create a mission does not authorize a worktree/floor, agent dispatch, code/config/skill edits, installation, or publication.
2. **Read the existing map first.** Start from the project index, latest architecture note, current PD specs, repo-native instructions, and relevant skills. Treat document recency as evidence, not proof; preserve contradictory versions and identify which one is live.
3. **Inventory candidate repos and surfaces.** For each candidate, capture its canonical path, branch/base, tracked and untracked WIP, existing worktrees/floors, active review, owner, and relevant source of truth. Inspect live interfaces read-only where authorized. Do not reuse a dirty checkout or overwrite a review in progress.
4. **Trace the workflow.** Map request/intake → context retrieval → proposal/mandate → SPEC/PLAN and approval → repo/floor selection → execution → test → independent review → correction/re-review → delivery gate → durable memory. For each edge record the owner, artifact, state store, observed behavior, and missing evidence.
5. **Classify every claim.** Use `OBSERVED`, `DOCUMENTED`, `INFERRED`, or `UNKNOWN`, with a path/command/source and date. Distinguish an installed skill from its versioned source, a configured executor from a successful run, and a status label from a verified artifact.
6. **Build the lane matrix.** For every repo/surface, decide `yes`, `no`, or `conditional`; state the concrete write set, acceptance evidence, dependencies, base/WIP, and authorization still needed. Open a lane only when the matrix shows a non-empty write set. Keep the PD method, coding/model lane, Maestri floor/worktree, and mission ledger as separate concepts with one owner per state.
7. **Close G1 with gaps, not repairs.** Rank contradictions, access failures, stale indexes, active reviews, and safety risks. Mark unavailable live evidence `UNKNOWN` or `BLOCKED`; do not repair an index, credentials, runtime, or update prompt during discovery. Continue independent read-only checks.
8. **Hand off the proposal.** Put raw observations in `DISCOVERY.md` and decisions/assumptions in `CONTEXT.md`. Use an Obsidian map as a linked discovery note only when it helps preserve context; it is not a second task tracker. After G1, propose the SPEC/PLAN, budget, schedule, repo write sets, and exact lanes for approval before G2/G3 changes.

## Distinctions that prevent duplicate control planes

| Term | Owns |
|---|---|
| PD stage/gate | Method, acceptance, and human decision boundaries |
| `.spec/<feature>/` | Durable plan/state in the repository that owns the change |
| Executor/model lane | Which coding/review tool and model performs a bounded task |
| Maestri floor | Isolated Git worktree for one repository's write set |
| `.isis/` mission ledger | Evidence/events for missions actually dispatched |
| Obsidian | Curated user/project memory and linked discovery notes |
| Kanban | Work queue only when a live board/card is actually in use |

Do not infer that all named repos need lanes: Hermes core may need no change when the gap is only a profile skill; PD can remain the method without changing its CLI; a Maestri floor is not itself a coding model lane.

## Evidence and handoff style

Write the map in concise pt-BR. Lead with the recommendation, then show the lane matrix and evidence. Separate `feito`, `falta`, `bloqueado`, and `aguardando aprovação`; do not call an incomplete G1 map final. Never turn a tool's status text or an agent's report into verification without checking the underlying artifact.