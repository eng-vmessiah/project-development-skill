# PD References Index

Canonical navigation map for this `references/` directory. Each reference is
listed once under its main purpose or gate; follow the link for the full text.

## Planning and specification (G1–G2)

- [create-implementation-plan.md](create-implementation-plan.md) — standard multi-file plan template the agent can execute.
- [writing-plans.md](writing-plans.md) — bite-sized, zero-context plans with exact paths and verification steps.
- [multi-plan-decomposition.md](multi-plan-decomposition.md) — split a product vision into ordered, interdependent plans.
- [cross-repo-environment-discovery.md](cross-repo-environment-discovery.md) — read-only map of repos, runtimes and write sets before choosing lanes.
- [external-repo-adoption.md](external-repo-adoption.md) — audit checklist before adopting an external repository or service.
- [product-ai-pds.md](product-ai-pds.md) — planning pattern for AI-assisted products acting on user-owned artifacts.
- [vertical-slice-pds.md](vertical-slice-pds.md) — single-user, artifact-to-outcome vertical slice pattern.
- [generic-platform-pds.md](generic-platform-pds.md) — evolve a concrete MVP into a reusable automation platform.
- [skill-repository-pds.md](skill-repository-pds.md) — review rules when the project itself is a process or skill library.
- [google-workspace-adoption.md](google-workspace-adoption.md) — adoption notes for multi-account Gmail and Calendar integrations.

## Execution, contracts and closeout (G3–G6)

- [phase-closeout.md](phase-closeout.md) — checklist to close a phase: integrity, scope separation and state updates.
- [execution-and-closeout.md](execution-and-closeout.md) — run a registered or standing plan through wave closeout.
- [multi-wave-closeout.md](multi-wave-closeout.md) — verify and merge results from several parallel waves.
- [integration-seam-plan-review.md](integration-seam-plan-review.md) — pre-implementation review for external runtime, plugin or owner-controlled seams.
- [runtime-seam-planning.md](runtime-seam-planning.md) — plan local-first integrations with multi-entrypoint runtimes.
- [cross-boundary-tdd.md](cross-boundary-tdd.md) — optional TDD example for cross-boundary telemetry infrastructure.
- [action-contract-persistence.md](action-contract-persistence.md) — durable persistence and replay for versioned HTTP action contracts.
- [domain-action-contract-migrations.md](domain-action-contract-migrations.md) — introduce action contracts into an existing API.
- [stateful-invalidation-review.md](stateful-invalidation-review.md) — review checklist for task-status invalidation and mutation APIs.
- [read-only-reconciliation-cli.md](read-only-reconciliation-cli.md) — reconcile a durable snapshot store with an append-only event log.
- [lifecycle-event-projections.md](lifecycle-event-projections.md) — derive read-only lifecycle events from an append-only log.
- [readiness-facade.md](readiness-facade.md) — closeout pattern for a derived, read-only readiness surface.
- [documentation-only-reconciliation.md](documentation-only-reconciliation.md) — capture review findings as docs when execution is blocked.
- [vertical-slice-execution-checklist.md](vertical-slice-execution-checklist.md) — execution checklist for a new repo with legacy adapter, SQLite and AI domain logic.

## Fleet, supervision and integration

- [fleet-orchestration.md](fleet-orchestration.md) — supervised multi-agent execution when a goal outgrows one linear agent.
- [fleet-orchestration-closeout.md](fleet-orchestration-closeout.md) — closeout hardening for local or simulated fleet builds.
- [fleet-hardening-contracts.md](fleet-hardening-contracts.md) — contracts, reconciliation and review loops for fleet hardening.
- [fleet-supervisor-handoff-closeout.md](fleet-supervisor-handoff-closeout.md) — closeout for supervisor/handoff slices with persistence and read-only CLI.
- [pd-fleet-hermes-boundaries.md](pd-fleet-hermes-boundaries.md) — ownership boundaries between PD core, Fleet and Hermes layers.
- [runtime-adapters-and-hermes-plugin.md](runtime-adapters-and-hermes-plugin.md) — adapter and plugin boundary for PD Fleet integrations with Hermes.
- [multi-branch-integration.md](multi-branch-integration.md) — assemble one release candidate from multiple independent branches.

## Security and release (G6–G7)

- [security-hardening-wave.md](security-hardening-wave.md) — wave recipe for security-sensitive systems, gateways and privileged APIs.
- [release-hardening-and-publish.md](release-hardening-and-publish.md) — checklist for shipping safely beyond local verification.

## Tooling and skill distribution

- [cli-tool-architecture.md](cli-tool-architecture.md) — architecture of the deterministic PD CLI and its state files.
- [multi-platform-skill-development.md](multi-platform-skill-development.md) — build, validate and distribute skills across agent platforms.
- [skill-source-reconciliation.md](skill-source-reconciliation.md) — reconcile a skill source repo with installed copies.
