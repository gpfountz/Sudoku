# Dependency review — December 6, 2026

Reviewed the Sudoku source repository starting at `8048bb6` on `main`, with a clean working tree.
Scope: exact development/packaging pins, project and build-system requirements, the full resolved
Python dependency closure, packaged notices and native-library inventory, and GitHub Actions.
There are no npm manifests, container pins, or production lockfiles. Queried official PyPI
metadata for all 25 resolved third-party distributions and upstream release tags during this run.

## Selected updates

| Dependency | Previous | Selected | Review |
| --- | --- | --- | --- |
| pyobjc-core, pyobjc-framework-Cocoa, pyobjc-framework-Quartz, pyobjc-framework-Vision, pyobjc-framework-CoreML | 13.0 | 13.1 | Fixes a reference leak in the `CGEventTap` callback and a memory leak during Swift-object support initialization, updates bindings for the macOS 27.3 SDK, and excludes `.dSYM` debug files from binary wheels. It adds a deprecation warning when `objc.loadBundle` is called without `scanClasses`; Sudoku does not call `objc.loadBundle`, and importing every PyObjC module the app uses with `-W error::DeprecationWarning` succeeds. Requires Python 3.11 or later; `universal2` wheels exist for CPython 3.13 and 3.14. [Changelog](https://github.com/ronaldoussoren/pyobjc/blob/v13.1/docs/changelog.rst), [metadata](https://pypi.org/pypi/pyobjc-core/13.1/json). |

`pyobjc-framework-CoreML` was previously installed only through Vision's `>=13.1` requirement,
while the inventory and license check require one exact version. It is now pinned alongside the
other PyObjC packages, so a later PyObjC patch release cannot fail the license check on a fresh
install before it is reviewed.

Unpinned transitive packaging (via pytest) resolves to 26.4 instead of 26.3 without a manifest
change. That release drops Python 3.9 support and adds marker, specifier, and range APIs.
[Changelog](https://github.com/pypa/packaging/blob/26.4/CHANGELOG.rst). The `packaging` copy
vendored in setuptools 84.2.1, and its inventoried notices, are unchanged. The `>=12.0` PyObjC
ranges in `pyproject.toml` already admit 13.1 and remain unchanged. The application version
remains subject to the existing commit-time policy.

## Retained dependencies

Current registry metadata confirms these retained versions are the latest stable releases:

- opencv-python-headless 5.1.0.95, NumPy 2.5.5, py2app 0.28.10, setuptools 84.2.1, pip 26.3,
  pytest 9.2.0, Ruff 0.17.6, and Mypy 2.4.1.
- Transitive packages: altgraph 0.17.5, modulegraph 0.19.7, macholib 1.16.4, ast-serialize
  0.13.1, iniconfig 2.3.1, librt 0.17.0, mypy-extensions 1.2.0, pathspec 1.1.1, pluggy 1.7.0,
  Pygments 2.21.0, and typing-extensions 4.16.0.
- actions/checkout 7.0.1 and actions/setup-python 7.1.0 remain the latest release tags. Their
  existing commit pins match those tags.

PyObjC 13.1.1 appears in the upstream development changelog but is not published to PyPI.
No published stable update was deferred.

## Integrity and notices

Resolved and downloaded all requirements in binary-only mode for CPython 3.13 and 3.14 on
macOS `arm64` and `x86_64`. Each target resolves 25 distributions. All 100 downloaded artifacts
match SHA-256 values from non-yanked version-specific PyPI metadata.

| Wheel | SHA-256 |
| --- | --- |
| `pyobjc_core-13.1-cp314-cp314-macosx_10_15_universal2.whl` | `46f7e1cbc9280c2ec6affb8d7ff463912c8f19b4718ae94add0f392340180125` |
| `pyobjc_framework_cocoa-13.1-cp314-cp314-macosx_10_15_universal2.whl` | `72f64c1990c424ccaa5ebc3014860220003b28269c41e35b0ad9f104e84baa43` |
| `pyobjc_framework_coreml-13.1-cp314-cp314-macosx_10_15_universal2.whl` | `75fa60e465650c049f1135f7802998d67bb44661df347c6a66669d09dba23961` |
| `pyobjc_framework_quartz-13.1-cp314-cp314-macosx_10_15_universal2.whl` | `00c8a1d2b3927b6cdff43af3cbbe1e19cb78c8eefd277f66ec9b35cfd575537a` |
| `pyobjc_framework_vision-13.1-cp314-cp314-macosx_10_15_universal2.whl` | `010fcff659e2eefa2dea1711cb0b74f93cb680939d981ff6f4393de943fe3a9b` |
| `packaging-26.4-py3-none-any.whl` | `81383611a09c1bc0b08b76e0fd5829d7c6824c65b27a6aee339da133f4233ea2` |

The Cocoa and Quartz 13.1 wheels for CPython 3.13 and 3.14 contain `LICENSE.txt` files that are
byte-identical to the inventoried copies (SHA-256
`0ca04b07928d4872b9d9bb22187ca0426dd8bfab08f26eada0999a71dc81aaff`). The core, Vision, and CoreML
wheels still ship no license file. Their `License.txt` files at upstream tag
[`v13.1`](https://github.com/ronaldoussoren/pyobjc/tree/v13.1) are byte-identical to the
retained snapshots. Only versions and origins changed in `inventory.json`, together with the
version shown in `THIRD_PARTY_NOTICES.txt` and the [licensing guide](licensing.md). No 13.1
wheel contains `.dSYM` files. PyObjC wheels are not part of the OpenCV native-library inventory.
This review does not clear the
[standalone binary release restrictions](licensing.md#publishing-a-standalone-app).

## Validation

Local environment: Apple Silicon macOS, Homebrew CPython 3.14.10. Installed the complete
requirements file into a new isolated environment in a disposable clone, then installed the
project editable without build isolation, using the pinned build dependencies.

- `python -m pytest -q`: **711 passed, 530 skipped** in 57.81 seconds.
- `RUN_NATIVE_LAYOUT_TESTS=1 python -m pytest -q tests/test_import_images.py
  tests/test_ocr_experiment.py`: **75 passed** in 35.98 seconds, exercising local Vision
  and OpenCV recognition through PyObjC 13.1.
- `python -W error::DeprecationWarning -c "import objc, AppKit, Foundation, Vision, Quartz,
  PyObjCTools.AppHelper, sudoku.app"`: passed and reported PyObjC 13.1.
- Ruff lint and format checks: passed; **106 files already formatted**.
- Mypy: passed for **86 source files**.
- `python -m pip check` and `python -m sudoku.license_checks`: passed.
- `pip-audit` 2.10.1 against the clean environment: no known vulnerabilities. The local
  `pfountz-sudoku` distribution is the sole skipped entry because it is not on PyPI.
- Built the Python package wheel. All **48 files** under `sudoku/data/licenses/` are included.

The full native desktop UI suite (`tests/test_native_layout.py`, `tests/test_import_ui.py`,
`tests/test_statistics_ui.py`) was not run, because it takes window focus. Intel and Python
3.13 checks establish resolution and artifact metadata, not execution on those targets. No
standalone app was built, installed, deployed, or published. Hosted CI results are recorded on
[pull request #1](https://github.com/gpfountz/Sudoku/pull/1).
