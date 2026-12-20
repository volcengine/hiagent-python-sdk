## ADDED Requirements

### Requirement: Existing calls use valid endpoints and types
The SDK MUST retain explicit ports, accept endpoints with no explicit port, and parse qa_retrieve_end using its end-event model. Config on the archived tool invocation MUST be optional.

#### Scenario: Default endpoint
- **WHEN** a user configures a standard HTTPS endpoint without a port
- **THEN** the outgoing TOP host contains no synthetic port.

#### Scenario: QA retrieval finished
- **WHEN** a stream contains a qa_retrieve_end event
- **THEN** its duration and documents are available and stream processing can continue.

### Requirement: Compatible query results and file attachment
The client MUST support the extended public query and result fields while accepting legacy responses; Hibot MUST support file upload without replacing UploadBlob.

#### Scenario: Explicit attachment
- **WHEN** a caller uploads multipart content and uses the returned FileID for chat
- **THEN** the request carries the workspace header and chat can reference that file.

#### Scenario: Read a live tool
- **WHEN** a tool supplies a raw InputSchemaJSON
- **THEN** the component uses its JSON schema in preference to the legacy FieldDefinition.

#### Scenario: Update a managed channel
- **WHEN** an update supplies no credential fields
- **THEN** the request omits both VaultID and inline credentials so the binding is preserved.
