# Third-party licensing and provenance

The root MIT license covers original GoreeCloud-controlled source and documentation in this independent enhancement repository. It does not license the upstream OpenCloud server, trademarks, Python runtime, or separately installed dependencies. No third-party wheels or server source are bundled in the reviewed tree. Retain all applicable upstream copyright and license notices when distributing dependencies or bundled binaries; reassess the exact wheel contents and embedded libraries before distributing a packaged runtime. This source-only review is not packaged-distribution clearance.

## Locked MCP environment — reviewed December 4, 2026

At source commit `b62b0c5233c01391ccd9afc3349ec58694761b25`, all 28 locked SHA-256 values matched files in the corresponding version-specific PyPI JSON records. The following are publisher-declared license metadata, not an independent audit of every embedded binary or wheel notice. The Python standard library is separately licensed. MCP is the only external direct Python import; the other pins are environment dependencies.

| Package | Version | Declared license | Metadata |
| --- | --- | --- | --- |
| annotated-types | 0.8.0 | MIT | [PyPI](https://pypi.org/project/annotated-types/0.8.0/) |
| anyio | 4.16.0 | MIT | [PyPI](https://pypi.org/project/anyio/4.16.0/) |
| attrs | 26.1.0 | MIT | [PyPI](https://pypi.org/project/attrs/26.1.0/) |
| cffi | 2.1.1 | MIT-0 | [PyPI](https://pypi.org/project/cffi/2.1.1/) |
| click | 8.5.1 | BSD-3-Clause | [PyPI](https://pypi.org/project/click/8.5.1/) |
| cryptography | 50.0.2 | Apache-2.0 OR BSD-3-Clause | [PyPI](https://pypi.org/project/cryptography/50.0.2/) |
| h11 | 0.16.0 | MIT | [PyPI](https://pypi.org/project/h11/0.16.0/) |
| httpcore2 | 2.17.0 | BSD-3-Clause | [PyPI](https://pypi.org/project/httpcore2/2.17.0/) |
| httpx2 | 2.17.0 | BSD-3-Clause | [PyPI](https://pypi.org/project/httpx2/2.17.0/) |
| idna | 3.20 | BSD-3-Clause | [PyPI](https://pypi.org/project/idna/3.20/) |
| jsonschema-specifications | 2025.9.1 | MIT | [PyPI](https://pypi.org/project/jsonschema-specifications/2025.9.1/) |
| jsonschema | 4.26.0 | MIT | [PyPI](https://pypi.org/project/jsonschema/4.26.0/) |
| mcp-types | 2.0.0 | MIT | [PyPI](https://pypi.org/project/mcp-types/2.0.0/) |
| mcp | 2.0.0 | MIT | [PyPI](https://pypi.org/project/mcp/2.0.0/) |
| opentelemetry-api | 1.45.3 | Apache-2.0 | [PyPI](https://pypi.org/project/opentelemetry-api/1.45.3/) |
| pycparser | 3.12 | BSD-3-Clause | [PyPI](https://pypi.org/project/pycparser/3.12/) |
| pydantic | 2.14.4 | MIT | [PyPI](https://pypi.org/project/pydantic/2.14.4/) |
| pydantic_core | 2.50.5 | MIT | [PyPI](https://pypi.org/project/pydantic_core/2.50.5/) |
| PyJWT | 2.15.1 | MIT | [PyPI](https://pypi.org/project/PyJWT/2.15.1/) |
| python-multipart | 0.0.34 | Apache-2.0 | [PyPI](https://pypi.org/project/python-multipart/0.0.34/) |
| referencing | 0.37.0 | MIT | [PyPI](https://pypi.org/project/referencing/0.37.0/) |
| rpds-py | 2026.9.1 | MIT | [PyPI](https://pypi.org/project/rpds-py/2026.9.1/) |
| sse-starlette | 3.7.1 | BSD-3-Clause | [PyPI](https://pypi.org/project/sse-starlette/3.7.1/) |
| starlette | 1.10.0 | BSD-3-Clause | [PyPI](https://pypi.org/project/starlette/1.10.0/) |
| truststore | 0.10.5 | MIT | [PyPI](https://pypi.org/project/truststore/0.10.5/) |
| typing-inspection | 0.4.5 | MIT | [PyPI](https://pypi.org/project/typing-inspection/0.4.5/) |
| typing_extensions | 4.16.0 | PSF-2.0 | [PyPI](https://pypi.org/project/typing_extensions/4.16.0/) |
| uvicorn | 0.55.0 | BSD-3-Clause | [PyPI](https://pypi.org/project/uvicorn/0.55.0/) |

## Source review boundary

The reviewed tree has 31 regular tracked files and 15 commits under the GoreeCloud account, from initial creation through incremental enhancement work. Inspection of file paths, history, imports, attribution markers and source structure found no vendored upstream implementation or separately licensed asset in this baseline. Account attribution and absence of markers are evidence, not a legal certification. The grant applies only to rights actually controlled by GoreeCloud; report any newly identified upstream or contributor material, preserve its original terms and correct the scope. Update this inventory when the lock changes. Do not infer distribution rights from public visibility or dependency metadata alone.
