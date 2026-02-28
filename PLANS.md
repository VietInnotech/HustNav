# HustNav Planning Playbook

Use this guide to create implementation plans before complex or high-risk work.

## When a Plan Is Required

Create a plan when any of the following is true:

- Change touches multiple components (`android-app`, `backend`, `infra/directus`, dataset pipeline).
- Requirement is ambiguous or success criteria are unclear.
- Work affects offline behavior, route correctness, or sync safety.
- Data model/schema changes are involved.
- Task likely exceeds ~2 hours of focused engineering effort.

If uncertain, write the plan.

## Inputs Before Planning

Review these files first:

1. `Brief.md`
2. `PRD.md`
3. `AGENTS.md`

Then inspect the relevant code and data contracts.

## Plan Structure (Required)

### 1. Mission Restatement

- Restate the problem in your own words.
- List goals, non-goals, and success criteria.

### 2. Current State Baseline

- Identify current entry points and data flow.
- Reference specific files/modules.
- Note existing metrics or known failures.

### 3. Unknowns and Assumptions

- List open questions that could block or invalidate design.
- State assumptions explicitly and how to verify each one.

### 4. Options and Trade-Offs

- Describe at least 2 feasible approaches when practical.
- Compare complexity, risk, blast radius, and maintainability.

### 5. Chosen Approach

- Explain why this option is preferred.
- List explicit mitigations for its main risks.

### 6. Implementation Chunks

- Break work into ordered, independently verifiable steps.
- For each step: files touched, expected output, validation check.

### 7. Validation Strategy

- Define functional validation cases.
- Define failure-mode validation (bad data, no route, sync interrupted).
- Define performance checks if latency-sensitive.

### 8. Risk and Rollback

- Describe failure modes.
- Define rollback strategy (feature flag, dataset rollback, revert path).

### 9. Execution Checklist

- [ ] Requirements traced to PRD/user ask
- [ ] Dependencies available
- [ ] Validation commands/tests identified
- [ ] Rollback approach documented

## Project-Specific Risk Focus

Plans should explicitly assess:

- Indoor map digitization accuracy
- Graph connectivity integrity
- Full-map and all-building data coverage against baseline snapshot
- Building-floor second-layer map completeness and QA criteria
- Sync atomicity and corruption handling
- Kiosk responsiveness on target hardware
- Offline resilience when backend is unavailable
- Localization completeness without runtime auto-translation fallback
- External data provenance/licensing constraints before adopting seed datasets
- Public API abuse/rate-limiting and endpoint exposure boundaries
- Public web performance budgets (Core Web Vitals) and self-hosted cache strategy
- Lean-team execution constraints and AI-agent-assisted delivery boundaries

## Plan File Handling

- Store active plans under `.mobius/` with descriptive names.
- Example: `.mobius/plan_sync_rollback_hardening.md`
- Do not commit plan files unless user explicitly requests it.

## Quality Bar

A good plan is:

- Actionable by another engineer without verbal context.
- Grounded in actual files/contracts rather than assumptions.
- Explicit about trade-offs and risks.
- Short enough to execute, detailed enough to prevent rework.
