# Dependency review — December 28, 2026

Reviewed the Sudoku source repository starting at `c0f5306` on `main`, with a clean working tree.
Scope: exact development/packaging pins, project and build-system requirements, the resolved
Python dependency closure, and GitHub Actions. There are no npm manifests, container pins, or
production lockfiles. Queried official PyPI metadata and upstream release tags during this run.

## Selected updates

| Dependency | Previous | Selected | Review |
| --- | --- | --- | --- |
| NumPy | 2.5.5 | 2.6.0 | Feature release, published on PyPI the day of this review (19:11 UTC). It adds `top_k` and `minmax`, shape typing across most of the API, and performance work. Its removals and deprecations (`linalg.qr` modes, the Mypy plugin, `isfortran`, some `dot` shapes, `require` strings, `lapack_lite`) name nothing Sudoku uses. [Release notes](https://github.com/numpy/numpy/blob/v2.6.0/doc/source/release/2.6.0-notes.rst), [metadata](https://pypi.org/pypi/numpy/2.6.0/json). |

NumPy is packaged into the app, so its notices and inventory are updated. It requires Python 3.12
or newer, within the project's declared 3.13 or newer. The `numpy>=2.4` project requirement is
unchanged. The application version follows the existing commit-time policy.

## NumPy wheels and notices

| Wheel | SHA-256 |
| --- | --- |
| `numpy-2.6.0-cp314-cp314-macosx_14_0_arm64.whl` | `d96563acaea8c14c3a68de06b2c9c89bea6a684add558b2e1397f569b83e63f5` |
| `numpy-2.6.0-cp314-cp314-macosx_14_0_x86_64.whl` | `bb451715c9354d2cb0d11d7fd851efacbf415096457ae9d0d1e8b8b17bf2a026` |

Both downloads match the PyPI hashes. Both ship the same 16 license files, byte for byte.

- `LICENSE.txt` changed. The copyright year is now 2026, and the bundled-software sections for
  OpenBLAS, LAPACK, and the GCC runtime libraries are gone. These wheels link Apple's Accelerate
  framework and contain no `.dylibs` directory or bundled native library.
- The libdivide notice is removed. The wheels no longer contain `libdivide.h` or any file that
  mentions libdivide, and `Zlib` left the package's license expression.
- The other 15 notices are unchanged. Every recorded NumPy notice matches the installed file.

A Mac older than macOS 14 would install the OpenBLAS wheel instead, which bundles native
libraries. The app builder requires macOS 15 or newer, so pip selects the reviewed Accelerate
wheels, and the license check rejects unreviewed NumPy native libraries.

## Retained dependencies

Current registry metadata confirms these retained versions are the latest stable releases:

- PyObjC 13.1 (core, Cocoa, Quartz, Vision, CoreML), opencv-python-headless 5.1.0.95,
  py2app 0.28.10, setuptools 84.2.1, pip 26.3.1, pytest 9.2.0, Ruff 0.17.8, and Mypy 2.5.0.
- Transitive packages: packaging 26.4, altgraph 0.17.5, modulegraph 0.19.7, macholib 1.16.4,
  ast-serialize 0.13.1, iniconfig 2.3.1, librt 0.17.0, mypy-extensions 1.2.0, pathspec 1.1.1,
  pluggy 1.7.0, and typing-extensions 4.16.0.
- actions/checkout 7.0.1 remains the latest release tag; its commit pin matches the tag.

The only newer transitive release is Pygments 2.21.1 (previously 2.21.0). It is not pinned, so a
new environment already installs it. No published stable update was deferred.

## Validation

Local environment: Apple Silicon macOS, Homebrew CPython 3.14.11. Installed the complete
requirements file into a new virtual environment in a disposable clone of `c0f5306` with the
pin changed, then installed the project editable without build isolation.

- Ruff check: passed. Ruff format check: **111 files already formatted**.
- Mypy: no issues in **88 source files**.
- `python -m sudoku.license_checks` and `python -m pip check`: passed.
- `RUN_NATIVE_LAYOUT_TESTS=1 python -m pytest -q`: **1256 passed** in 189.2 seconds, including
  the native AppKit and Vision tests. An earlier run had 10 window-focus failures (1246 passed)
  while the installed Sudoku app was in front. The same group failed with NumPy 2.5.5
  (7 of the 10), so the failures are not caused by this update.
- The same suite with `-W error::DeprecationWarning`: **1256 passed**.
- `pip-audit` 2.10.1 against `requirements-dev.txt`: no known vulnerabilities.

The Intel wheel's license files were inspected; Sudoku was not run on Intel. No code changes were
needed. No standalone app was built, installed, deployed, or published.
