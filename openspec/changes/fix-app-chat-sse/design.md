## Design

Use a shared decoder for SSE data and keep the current typed event dispatch. Separate sync and async iterators own the stream lifetime. This keeps termination local to chat instead of changing every caller of the shared SSE transport.

Keep the original data string outside Pydantic serialization and expose it through a property. Expose known optional fields on their event models. `None` means the server omitted a measurement; zero remains zero.
