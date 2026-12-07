# web release

This package is independently versioned and targets Clyth 1.0.0. Its source manifest specifies compile order. Install the versioned dependencies from the official registry or supply their source manually. The compiler accepts explicit --module bindings.

Run `python3 build-release.py --out /path/to/new-release` with the installed SDK on PATH. Compare the named source ZIP and its notice companion with a second local build. Create the release tag matching vVERSION and attach the assets. Submit release.json to the official registry through a reviewed pull request. Never replace published release bytes.

For v0.1.0 use the source tree under `release-sources/v0.1.0` and the existing `artifacts/v0.1.0` assets. For v0.1.1 use the current source tree and `artifacts/v0.1.1`.
