# Resumable upload integration: validation gates

OpenCloud documents the tus protocol for resumable uploads. Reuse its documented API and existing trusted client libraries before implementing a custom uploader.

References:
- https://docs.opencloud.eu/docs/dev/server/apis/http/tus-upload/
- https://docs.opencloud.eu/docs/dev/server/apis/http/webdav/
- https://tus.io/protocols/resumable-upload

No live authenticated capabilities or upload behavior have been verified. The following gates apply to a dedicated synthetic folder with a server-scoped token:

1. Confirm deployed OpenCloud version, exact DAV parent URL, advertised tus version, creation extension and size limits. Never probe outside the approved folder.
2. Verify create-only and conditional replacement enforcement at session creation and finalization, including a competing file creation/update during upload.
3. Validate same-origin session Location and documented data gateway path. Treat session URLs as secrets; never log or publish them. Reject redirects and unexpected hosts; never forward credentials to arbitrary endpoints.
4. Confirm offset and length using HEAD before PATCH. Bind persisted private session metadata to the source digest, length, destination and expected ETag. Verify local source stability and bounded chunk lengths. Handle offset conflicts without blind retries.
5. Simulate interrupted transfer, expired session, ambiguous final response and concurrent modification. Confirm uploaded content and metadata independently after completion.
6. Verify server-side postprocessing and any configured malware-scanning policy before declaring availability. Do not circumvent processing by writing directly to storage.
7. Confirm expiration and cleanup semantics. Never issue unconditional DELETE to a completed DAV file to cancel a session.

Until the gates pass, keep tus session creation and resumption disabled. Existing conditional single-request uploads remain experimental and require their separate live validation.
