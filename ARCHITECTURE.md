# Architecture

```text
Browser → FastAPI /api/chat → intent parser → FastMCP.call_tool
External MCP client → bearer middleware → /mcp → FastMCP
REST client → bearer middleware → /api/<tool> → validated arguments
                                      ↓
                       shared Python commerce functions
                           ↙                     ↘
             read-only catalogue JSON          SQLite
Browser ← authenticated SSE ← simulated status from order timestamps
```

## Trust and persistence

Signups store a random salt and scrypt password hash. Sessions map a SHA-256 digest of a random token to one user and an expiry. Eval accounts have no password. Middleware sets a request-local user id. Tool parameters cannot select another account. The browser keeps its token in session storage, so same-origin script compromise is a risk. Logout revokes the current token. Production needs abuse controls, expired account cleanup, TLS and backups.

Users hold a validated JSON profile, a dish-to-quantity cart and the current confirmation state. Limits holds additional cart restrictions keyed by user. Orders contain a random id, owner, creation time, immutable priced cart snapshot and cancellation flag. The simulator does not dispatch to a physical address. SQLite BEGIN IMMEDIATE serializes even short reads for simplicity. This favors a single small instance. At higher load use row-level transactional locking and separate cart lines in Postgres.

## Optional model boundary

For opted-in searches, planner.py sends the request and minimal cart context over HTTPS to Groq. The single allowed function is a proposal for search_restaurants. The server checks the function name, rejects extra fields, validates ranges and combines the proposed filters with locally detected constraints. The MCP search and cart handlers retain final authority over the profile and stored limits. The model has no route to checkout. A declined web confirmation also revokes the matching server ticket. The text parser can still miss restrictions that are absent from the profile.

## Decisions to explain

- Search filters open restaurants in the profile city. Ratings apply to restaurants. The catalogue is authoritative for diet and allergens. Jain requires vegetarian and Jain-friendly. Eggetarian excludes nonveg. Descriptions are discarded at load time, including R007's embedded instruction.
- ETA uses a local planar distance approximation at 24 km/h rounded up to whole travel minutes plus prep time. Without coordinates the city centre is used. One kitchen prepares lines concurrently, so the slowest ETA wins. No fees or taxes are inferred.
- The parser asks for a missing dish or ambiguous edit target, searches for eligible matches, then ranks by dish rating, ETA and price. The web agent calls the registered SDK tools in-process. Its trace emits one event per call. External clients use the SDK transport. A typed-output refactor initially broke chat because SDK calls return serialized dictionaries. Accessing matches by key restored the evaluation baseline.
- The server issues one random five-minute ticket per user. Every successful cart edit, profile change or newer preview invalidates it. Placement rechecks the cart inside the same transaction that consumes the ticket and writes the order. A total over ₹2,000 rotates the ticket once before placement. The server can verify the token sequence. Only the client can establish that a human said yes. Genie forwards the id on a recognized approval turn.
- Status advances every 30 seconds from PLACED through ACCEPTED, PREPARING and OUT_FOR_DELIVERY to DELIVERED. A cancellation before preparation overrides progression. The SSE handler checks every two seconds and emits changes. Simulated time is intentionally faster than the displayed ETA.

## Next engineering priorities

Verify the optional model on live requests, retain the deterministic checkout rules, and test paraphrases and mixed constraints on an independent set. Add external-client approval UX and persistent delivery snapshots before any real fulfilment.
