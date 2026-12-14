# FP-002 scoped VAL-001/002 dependency review

TS-001-D01 is OWNER_APPROVED for controlled development. This review covers the 14 Windows x64 wheels selected for CPython 3.12.10 and installed in .venv-fp002. The [hash-pinned lock](../../tooling/requirements-fp002.lock) specifies the complete set. FastAPI and Uvicorn are direct dependencies. The remaining entries are transitive.

| Package | Version | Requires Python | Wheel license | PyPI provenance |
|---|---|---|---|---|
| [annotated-doc](https://pypi.org/project/annotated-doc/0.0.7/) | 0.0.7 | >=3.11 | MIT | Registry hash and linked upstream |
| [annotated-types](https://pypi.org/project/annotated-types/0.8.0/) | 0.8.0 | >=3.10 | MIT | Registry hash and linked upstream |
| [anyio](https://pypi.org/project/anyio/4.16.0/) | 4.16.0 | >=3.10 | MIT | agronholm/anyio |
| [click](https://pypi.org/project/click/8.5.1/) | 8.5.1 | >=3.10 | BSD-3-Clause | pallets/click |
| [fastapi](https://pypi.org/project/fastapi/0.168.0/) | 0.168.0 | >=3.11 | MIT | Trusted Publishing and registry hash |
| [h11](https://pypi.org/project/h11/0.16.0/) | 0.16.0 | >=3.8 | MIT | Registry hash and linked upstream |
| [idna](https://pypi.org/project/idna/3.22/) | 3.22 | >=3.10 | BSD-3-Clause | kjd/idna |
| [opentelemetry-api](https://pypi.org/project/opentelemetry-api/1.46.1/) | 1.46.1 | >=3.10 | Apache-2.0 | Registry hash and linked upstream |
| [pydantic](https://pypi.org/project/pydantic/2.14.4/) | 2.14.4 | >=3.10 | MIT | pydantic/pydantic |
| [pydantic-core](https://pypi.org/project/pydantic-core/2.50.5/) | 2.50.5 | >=3.10 | MIT | Registry hash and linked upstream |
| [starlette](https://pypi.org/project/starlette/1.10.0/) | 1.10.0 | >=3.11 | BSD-3-Clause | Kludex/starlette |
| [typing-extensions](https://pypi.org/project/typing-extensions/4.16.0/) | 4.16.0 | >=3.9 | PSF-2.0 | python/typing_extensions |
| [typing-inspection](https://pypi.org/project/typing-inspection/0.4.5/) | 0.4.5 | >=3.10 | MIT | pydantic/typing-inspection |
| [uvicorn](https://pypi.org/project/uvicorn/0.57.0/) | 0.57.0 | >=3.11 | BSD-3-Clause | Kludex/uvicorn |

## Review evidence and limits

- All 14 downloaded wheels matched their official versioned PyPI JSON SHA-256, were non-yanked and matched CPython 3.12 requirements and supported wheel tags. Pydantic Core uses the CPython 3.12 Windows x64 wheel. Every wheel carries license notices.
- The [PyPI Integrity API](https://docs.pypi.org/api/integrity/) returned publisher attestations for eight wheels. For the other six, the review used the official registry hash and upstream project links. FastAPI's release also reports Trusted Publishing. Registry checks do not provide independent build attestations for those six wheels.
- The exact-version query to [OSV](https://google.github.io/osv.dev/post-v1-querybatch/) and PyPI release advisory fields returned zero matching advisories on 2026-12-14. This is a point-in-time database check.
- The existing application runtime, Application and Domain remain framework-independent. Frameworks are installed in .venv-fp002 without system-site packages. The existing validation environment supplies pip as an installer targeting the dedicated environment. No project packaging change adds these packages to the existing environments. pip check found no broken requirements in FP-002, and the actual Windows loopback tests exercise the selected stack.
- The scope is controlled Windows development. Production licensing and compatibility review, operational readiness and any other platforms remain subject to VAL-001/002 and the existing gates.

## Reproduce the offline installation

Use the reviewed wheelhouse at .local/fp002-wheelhouse. If repopulating it, fetch wheels only from official PyPI and revalidate the lock hashes and package review before use.

~~~powershell
.\.venv-validation\Scripts\python.exe -B -m venv --without-pip .venv-fp002
.\.venv-validation\Scripts\python.exe -B -m pip --isolated --python .venv-fp002 --disable-pip-version-check install --no-index --no-cache-dir --no-compile --only-binary=:all: --find-links .local/fp002-wheelhouse --require-hashes -r tooling/requirements-fp002.lock
.\.venv-validation\Scripts\python.exe -B -m pip --isolated --python .venv-fp002 --disable-pip-version-check check
~~~

Use the [control-plane startup instructions](../../apps/control-plane/README.md#fp-002-controlled-development) after installation.
