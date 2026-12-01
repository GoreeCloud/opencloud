# Live validation gates

Use only an authorized synthetic scratch folder in GoreeCloud, with a server-restricted token. Do not access unrelated private resources or log credentials or contents.

1. Verify TLS, exact DAV root, permissions, depth-zero and depth-one PROPFIND.
2. Create a synthetic file with If-None-Match: * and confirm repeated creation is refused; verify contents unchanged.
3. Obtain strong ETag A, update with A, obtain B; stale A must be rejected and contents unchanged.
4. On the synthetic file only, directly test stale If-Match DELETE rejection, then current B deletion and absence. Verify unrelated scratch files are unchanged. Never issue recursive directory deletion.
5. Verify missing resource type, folders, invalid paths, expired and read-only tokens and redirect rejection. Disable writes if server preconditions fail.
6. Install reviewed pinned MCP dependencies in an isolated environment; test stdio handshake, exactly seven read-only tools, synthetic tool results and error redaction.
7. Clean up synthetic resources through an authorized client; revoke temporary tokens and record sanitized evidence. Do not claim live validation until gates pass.

## Status

The normal network transport rejects mutations before sending requests. This repository does not qualify live write behavior. Prior tests on an OpenCloud deployment showed create-only PUT and stale DELETE were not reliably enforced. Use an authorized, reviewed operator client for controlled live tests; never use real documents for negative-write tests. No production rollout is implied.

8. Verify inventory, search and storage summaries against an authorized known synthetic directory tree. Check limits, missing metadata and access-denied responses. Do not interpret logical file bytes as physical usage or quota.

9. On synthetic data, verify strong ETag and exact HTTP 206 ranges, interrupted download resume, final trusted digest and refusal of full or stale range responses. No production resumable transfer claim before this passes.
10. Perform an isolated backup restore drill and compare independently acquired manifests; separately verify metadata and application consistency.
