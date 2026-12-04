# Changelog

Pairs with the `vectra-ai-mcp-server` changelog. 1.1.0-rc.2 is the last release handed to a customer; everything below accumulates for the next one.

## Unreleased

### Added
- `vectra-note-writing` skill: formats notes written to Vectra hosts and accounts so they read cleanly in the Vectra UI (layout, length, and the spacing rules the panel needs). Registered in `AGENTS.md`, the README, the skills README, and both bundle scripts.

### Changed
- `vectra-investigator`: the `create_entity_note` step now points at `vectra-note-writing`.
