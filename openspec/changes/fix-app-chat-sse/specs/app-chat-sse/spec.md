## ADDED Requirements

### Requirement: App chat event compatibility

The SDK SHALL expose valid App Key chat events without discarding unrecognized event data.

#### Scenario: Sparse usage and memory

- **WHEN** a chat frame omits a usage measurement or an optional memory field
- **THEN** it remains readable as the corresponding typed event
- **AND** absent measurements are distinct from zero

#### Scenario: Unknown type and optional fields

- **WHEN** the server sends an unknown event or sends stream metadata on a known event
- **THEN** the SDK returns the event, exposes supported metadata, and retains the original JSON

#### Scenario: Stream termination

- **WHEN** any sync or async chat stream closes or sends `[DONE]`
- **THEN** iteration stops without yielding a transport marker
- **AND** malformed business frames still raise an error
