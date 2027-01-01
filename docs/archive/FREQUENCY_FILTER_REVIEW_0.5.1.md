# Gateway Frequency Filter Review

## Baseline and scope

- Baseline: release commit `7a8e771` plus the current uncommitted workspace.
- Scope: protocol registry frequency metadata, config-flow defaults and options, receiver decoder selection, translations, tests, and current documentation.

## Findings

No blocking findings remain.

- A 433.92 MHz gateway offers and decodes only 433.92 MHz protocol definitions.
- An 868.35 MHz gateway offers and decodes only 868.35 MHz protocol definitions.
- Protocol 0 is explicitly limited to the 433.92 MHz `MS` reception path.
- New config entries receive frequency-compatible defaults.
- Existing options remain valid under the current schema; incompatible IDs are not shown as selectable and are rejected if submitted programmatically.
- Technical identifiers and approved sender records remain unchanged.

## Validation

- 193 Python tests pass.
- Frequency-filter positive and negative options-flow cases pass.
- Translation parity tests pass.
- `git diff --check` passes.

## Decision

Gateway-frequency protocol filtering is accepted without a config-entry schema or persistence migration.
