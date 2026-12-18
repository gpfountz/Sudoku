# Dependency review — December 18, 2026

Reviewed the Sudoku source repository starting at `020c78a` on `main`, with a clean working tree.
Scope: exact development/packaging pins, project and build-system requirements, the resolved
Python dependency closure, and GitHub Actions. There are no npm manifests, container pins, or
production lockfiles. Queried official PyPI metadata and upstream release tags during this run.

## Selected updates

| Dependency | Previous | Selected | Review |
| --- | --- | --- | --- |
| pip | 26.3 | 26.3.1 | Bug-fix release: fixes wheel installation under the `distutils` install scheme and an import error on no-op installs with legacy `.egg-info` metadata. [Changelog](https://github.com/pypa/pip/blob/26.3.1/NEWS.rst). |
| Ruff | 0.17.6 | 0.17.8 | Parser, formatter, and rule bug fixes plus performance work. The rule recategorization and default-set changes in 0.17.8 apply only to preview mode, which this project does not enable; its explicit `select` list is unaffected. 0.17.7 renames many rules and adds rule names to messages without changing codes. [Changelog](https://github.com/astral-sh/ruff/blob/0.17.8/CHANGELOG.md). |
| Mypy | 2.4.1 | 2.5.0 | Improved generic inference (argument and expected types combined; `Any` unions preserve more information), new `# mypy: ignore[...]` comments, and many crash and false-positive fixes. Its requirements (`ast-serialize>=0.13.1`, `librt>=0.17.0`, `mypy_extensions>=1.2.0`) are already satisfied by the current transitive versions. Wheel coverage is unchanged from 2.4.1: native `arm64` wheels for CPython 3.13 and 3.14, and the pure-Python wheel elsewhere, including Intel. [Changelog](https://github.com/python/mypy/blob/v2.5.0/CHANGELOG.md). |

None of these tools are packaged into the app (`setup.py` excludes pytest, Mypy, and Ruff), and
none appear in the notice inventory, so `sudoku/data/licenses/` is unchanged. The application
version follows the existing commit-time policy.

## Retained dependencies

Current registry metadata confirms these retained versions are the latest stable releases:

- PyObjC 13.1 (core, Cocoa, Quartz, Vision, CoreML), opencv-python-headless 5.1.0.95,
  NumPy 2.5.5, py2app 0.28.10, setuptools 84.2.1, and pytest 9.2.0.
- Transitive packages: packaging 26.4, altgraph 0.17.5, modulegraph 0.19.7, macholib 1.16.4,
  ast-serialize 0.13.1, iniconfig 2.3.1, librt 0.17.0, mypy-extensions 1.2.0, pathspec 1.1.1,
  pluggy 1.7.0, Pygments 2.21.0, and typing-extensions 4.16.0.
- actions/checkout 7.0.1 remains the latest release tag; its commit pin matches the tag.

No published stable update was deferred.

## Validation

Local environment: Apple Silicon macOS, Homebrew CPython 3.14.11. Installed the complete
requirements file into a new virtual environment in a disposable clone of `020c78a` with only
the three pin changes applied, then installed the project editable without build isolation.

- Ruff check: passed. Ruff format check: **109 files already formatted**.
- Mypy: no issues in **88 source files**.
- `python -m sudoku.license_checks` and `python -m pip check`: passed.
- `RUN_NATIVE_LAYOUT_TESTS=1 python -m pytest -q`: **1256 passed** in 180.9 seconds, including
  the native AppKit and Vision tests.
- `pip-audit` 2.10.1 against `requirements-dev.txt`: no known vulnerabilities.

No code changes were needed. No standalone app was built, installed, deployed, or published.
