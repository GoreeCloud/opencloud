# GoreeCloud OpenCloud enhancements

Independent enhancement utilities for OpenCloud, not an official upstream release. Development candidate: no live server compatibility claim. No production configuration changes required.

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
# Only after live precondition checks on authorized synthetic data:
python3 opencloud_cli.py mkdir Scratch
python3 opencloud_cli.py put 'Scratch/example.md' ./example.md
python3 opencloud_cli.py put 'Scratch/example.md' ./edited.md --etag '"current-etag"'
python3 opencloud_cli.py delete 'Scratch/example.md' --etag '"current-etag"' --confirm
```

Uploads and responses are limited to 8 MiB. Local downloads never overwrite an existing file. Create-only PUT uses If-None-Match; updates and file-only deletion require a strong ETag. Verify real-server enforcement before use. No recursive deletion. The separate `download` command streams larger files without buffering the full response. Default ceiling: 1 GiB; use `--max-bytes` to change it. It validates length or an independently supplied `--sha256`, supports an optional strong `--etag`, and publishes using an atomic no-overwrite hard link. Requires a filesystem supporting hard links. Failed transfers clean up temporary files; abrupt process termination can leave a private temporary file. No upload streaming or transfer resume yet.

```sh
python3 opencloud_cli.py download 'Scratch/example.bin' ./example.bin --max-bytes 2147483648
```

For a read-only Linux network-drive pilot, see [the mount runbook](docs/NETWORK-DRIVE.md).

## MCP

The read-only stdio adapter exposes list_files, file_metadata, read_text (64 KiB), and file_sha256. Use a dedicated read-only token and authorized host. Document content is untrusted. No remote listener or write tools. Review and lock SDK dependencies before installing in an isolated environment. Launch opencloud_mcp.py with the configured isolated Python interpreter. Never deploy against production without live read-only validation.

## Tests

```sh
python3 -m unittest discover -s tests -v
```

See LIVE-VALIDATION.md for release gates. Mock tests do not prove real-server compatibility. No family data or credentials belong in this repository.
