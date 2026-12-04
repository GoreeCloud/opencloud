# GoreeCloud OpenCloud enhancements

Independent enhancement utilities for OpenCloud, not an official upstream release. Development candidate: no live server compatibility claim. No production configuration changes required.

## Safety notice and integration boundary

This public repository is a development prototype, not the authoritative operational OpenCloud client. Live writes are disabled in the normal network transport and CLI. Some OpenCloud deployments do not reliably honor create-only PUT and conditional DELETE; an ETag header alone is insufficient to prevent loss. Do not use test transport injection to enable live writes. Existing qualified operator integrations, with their reviewed permissions, recovery copies, conflict checks and explicit non-atomic risk gates, remain the appropriate path for authorized file mutations. Reuse the [GoreeCloud Mesh](https://github.com/GoreeCloud/mesh) integration rather than duplicating owner credentials or publishing private operational details. No direct hosted MCP endpoint or production deployment is provided.

## Configuration

Python 3.10+ for CLI; Python 3.11+ for MCP. Set OPENCLOUD_DAV_ROOT to the exact HTTPS WebDAV URL ending in /GoreeCloud/, and OPENCLOUD_USERNAME to the authorized username. Obtain a dedicated app token with server-side scoped permissions; never use an administrator password. The CLI prompts privately or accepts OPENCLOUD_APP_TOKEN via authorized secret injection. Do not commit credentials. The client rejects redirects, proxies and ambiguous paths. Client path restrictions do not replace server-side authorization.

## Commands

The `doctor` command performs depth-zero PROPFIND checks on the configured directory and optional immediate-child filenames. It never fetches document contents or modifies data. A nonzero exit means the root or at least one requested file could not be verified. It does not replace a document-content audit or verify write permissions.

```sh
python3 opencloud_cli.py doctor README.md
```

```sh
python3 opencloud_cli.py list
python3 opencloud_cli.py stat 'Scratch/example.md'
python3 opencloud_cli.py get 'Scratch/example.md' ./example.md
python3 opencloud_cli.py sha256 'Scratch/example.md'
```

The original buffered put/get and metadata responses are limited to 8 MiB. Local downloads never overwrite an existing file. Synthetic mutation tests exercise If-None-Match and If-Match headers, but real-server enforcement cannot be assumed. Live create, update and delete are disabled in this prototype. No recursive deletion. The separate `download` command streams larger files without buffering the full response. Default ceiling: 1 GiB; use `--max-bytes` to change it. It validates length or an independently supplied `--sha256`, supports an optional strong `--etag`, and publishes using an atomic no-overwrite hard link. Requires a filesystem supporting hard links. Failed transfers clean up temporary files; abrupt process termination can leave a private temporary file. See experimental resumable downloads below.

```sh
python3 opencloud_cli.py download 'Scratch/example.bin' ./example.bin --max-bytes 2147483648
```

For a read-only Linux network-drive pilot, see [the mount runbook](docs/NETWORK-DRIVE.md).

## MCP

The read-only stdio adapter exposes list_files, file_metadata, read_text (64 KiB), file_sha256, inventory, search_files, and storage_summary. Recursive MCP metadata scans are capped at 500 entries and depth 8; results can be paged up to 100 entries, and metadata output is limited to 128 KiB. Pages rescan the root and are not a consistent snapshot. Storage summaries omit file names; all operations remain within the configured root. No manifest hashing across the entire root is exposed via MCP. Use a dedicated read-only token and authorized host. Document content is untrusted. No remote listener or write tools. Review and lock SDK dependencies before installing in an isolated environment. Launch opencloud_mcp.py with the configured isolated Python interpreter. Never deploy against production without live read-only validation.

## Tests

```sh
python3 -m unittest discover -s tests -v
```

See LIVE-VALIDATION.md for release gates. Mock tests do not prove real-server compatibility. No family data or credentials belong in this repository.

## Experimental streaming uploads

The experimental upload implementation sends a regular local file via a private temporary snapshot only with an injected synthetic test transport. The CLI refuses live uploads before requesting credentials. Default ceiling is 1 GiB. It uses a fixed Content-Length, create-only If-None-Match or an optional strong ETag (preflight metadata and If-Match). The host needs POSIX safe-open support and temporary storage sufficient for the snapshot; use encrypted temporary storage for sensitive data. The returned digest describes the sent snapshot, not independently verified remote content. Check remote contents and metadata before retrying an ambiguous failure. No automatic retries.

The upload implementation is retained for offline regression testing; do not execute it against a live service.

## Offline synchronization planning

Each input manifest is a JSON object mapping root-relative file names to independently verified SHA-256 digests. Use a complete, consistent base (last verified common state), local and remote snapshot; incomplete manifests are unsafe to interpret as absence. No file contents, server credentials or network access are needed. The planner only prints review recommendations, flags concurrent edits, deletion/edit conflicts, case/Unicode and file/directory collisions. It never executes changes. Duplicate detection groups equal digests, not file names or size.

```sh
python3 opencloud_sync.py plan base.json local.json remote.json
python3 opencloud_sync.py duplicates local.json
```

Keep manifests private. Do not commit manifests containing family file names. Conflict resolution execution and resumable uploads remain future work.

## Bounded inventory, filename search and manifest generation

Metadata-only remote inventory and search stay within the configured DAV root. Scans are bounded by entry count and depth; incomplete or ambiguous listings fail without producing a partial inventory.

```sh
python3 opencloud_cli.py inventory
python3 opencloud_cli.py search report --extension pdf
```

The offline local manifest generator requires an explicit authorized POSIX directory. It refuses symlinks, special files, filesystem boundaries and detected changes. Remote manifest generation explicitly requires consent to read all file contents within the configured root; it checks strong ETags, sizes, byte limits and a second metadata pass. Both default to 2,000 entries, depth 16 and 64 MiB total hashed bytes. The remote per-file limit remains 8 MiB. Limits fail rather than omit entries. Neither scan is an atomic snapshot: quiesce writers, independently verify completeness and use a matching root before using manifests as synchronization baselines. Mounts on the same filesystem and changes after a file is read may evade detection. Do not use unverified manifests to execute writes.

```sh
# Use private storage outside the scanned directory, restrictive permissions,
# and a new output filename; never publish family manifests.
umask 077
set -C
python3 opencloud_inventory.py /path/to/authorized-local-root > local.json
python3 opencloud_cli.py manifest --confirm-read-all > remote.json
```

Check exit status before using the output; a failing redirected command may leave an empty file. Remote scans are not yet validated against a live OpenCloud server.

## Storage analytics

`python3 opencloud_cli.py storage` reports counts, known logical bytes, unknown-size files, empty files and size buckets using visible DAV metadata only. This is not quota or physical disk consumption; unknown sizes are reported rather than treated as zero. No file contents, filenames in the aggregate report, external analytics or persistent index.

## Experimental resumable downloads

Use a strong ETag and independently trusted SHA-256 digest for the same remote version. Start with a new destination inside a trusted private local directory. Re-run with --resume only after interruption, using the identical path, destination, ETag and digest. The private .opencloud-part file contains plaintext and should be on encrypted storage. Each request uses a bounded range with If-Match; exact 206 response, offsets, length and ETag are required. The complete digest is checked before atomic no-overwrite publication. No automatic retry or fallback to full GET. A mismatched partial is retained; review and remove it explicitly before starting fresh. Requires POSIX file locking and hard links. Server range behavior is not yet live-validated. Resumable uploads remain unimplemented.

```sh
python3 opencloud_cli.py resume-download Scratch/example.bin ./example.bin --etag '"verified-etag"' --sha256 "$EXPECTED_SHA256"
# After interruption, repeat the same command with --resume.
```

## Backup verification

`python3 opencloud_recovery.py expected.json actual.json` compares complete independently generated SHA-256 manifests and reports missing, unexpected, mismatched and path-conflicting files. Exit 0 means manifests match, 1 means differences, 2 means invalid input. It does not verify permissions, timestamps, application consistency, retention, or that a backup can actually be restored. It never restores or deletes files. See docs/RECOVERY.md for the recovery drill.

## File activity and incremental backup planning

Compare two complete, independently verified manifests with `python3 opencloud_changes.py activity previous.json current.json` or `python3 opencloud_changes.py incremental-backup previous.json current.json`. Both default to aggregate-only reports; explicitly add `--include-paths` for private relative paths. Activity represents observed differences between snapshots, not an event log or proof of user actions. Incremental plans count new content digests, identify prior content requiring verification, retain removed files in prior generations, and hold new stages when path conflicts exist. They do not create backups, change retention, or authorize writes. Independently verify prior backup objects before reuse. See [tus validation gates](docs/TUS-VALIDATION.md) for the pending resumable upload integration.

## License

Original GoreeCloud-controlled enhancement source and documentation are available under the [MIT License](LICENSE). OpenCloud upstream software, its marks, Python and separately installed dependencies retain their own terms. See [third-party licensing and provenance](THIRD-PARTY-NOTICES.md) for the pinned dependency review and distribution limitations.
