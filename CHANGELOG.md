# Changelog

All notable changes to TAKProto are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added

- Convert a v1 frame or decoded message to CoT XML with `proto2xml()` or
  `msg2xml()`. The package also exports `xml2message()` and `msg2proto()`.
- Run offline round-trip and malformed-input tests, Ruff, and strict mypy
  on Python 3.11, 3.12, and 3.13.

### Changed

- `parse_proto()` accepts XML with or without a declaration. Unknown headers
  now raise `ValueError` instead of returning `None`.
- Reorganized the changelog by release and change type (#12).

### Fixed

- Preserve repeated, extended, and unmappable detail elements in `xmlDetail`
  instead of losing attributes, children, or text. Merge all six v1 structured
  fields without duplicating GeoChat data or overriding opaque XML (#5).
- Convert UTC timestamps to integer milliseconds without floating-point rounding.

### Security

- Use `defusedxml` for events and embedded XML. Reject DTDs, excessive nesting,
  malformed protobuf, invalid lengths, truncated frames, and trailing stream data.
  Limit protobuf payloads and XML documents to 1 MiB each.

## [3.0.1] - 2024-08-30

### Fixed

- Restored Debian package installation with a post-install script.

## [3.0.0] - 2024-06-22

### Added

- Support mixed XML and protobuf reception (#17, #18, @sei-jmattson).

### Changed

- Renamed the Debian package from `python3-takproto` to `takproto`.
- Standardized Makefile and CI tasks, including Debian packaging and customization.
- Expanded the documentation, converted the README to Markdown, and moved media
  under `docs/`.

### Fixed

- Parse iTAK and other timestamps without fractional seconds
  (#15, #16, #19, @brian7704 and @sei-jmattson).

## [2.1.1] - 2024-01-15

### Fixed

- Restored the missing protobuf directory (#13) and surfaced import errors (#14).

## [2.1.0] - 2024-01-10

### Added

- Added Read the Docs documentation, Python 3.11 and 3.12 test targets, and
  a changelog (#8, #10, #12).

### Changed

- Moved package metadata to `setup.cfg` (#9).

### Fixed

- Included all remaining details in `xmlDetail` (#6, @sei-jmattson).
- Corrected CoT timestamps (#7) and Python 3.6 builds (#11).

## [2.0.0] - 2023-04-09

### Added

- Rewrote the encoder and decoder to support mesh and stream formats.

### Fixed

- Installed the generated protobuf package (#2, @shelbydavis).
- Corrected the README parsing example (#3, @sei-jmattson) and XML detail encoding.

## [1.0.2] - 2023-01-12

### Changed

- Updated documentation.

## [1.0.1] - 2023-01-12

### Changed

- Updated documentation.

## [1.0.0] - 2023-01-12

### Added

- Initial public release of the TAKProto rewrite by @ampledata.

## 0.0.1 - 2020-11-24

### Added

- Initial `takprotobuf` implementation by @dB-SPL.

[Unreleased]: https://github.com/snstac/takproto/compare/v3.0.1...HEAD
[3.0.1]: https://github.com/snstac/takproto/compare/v3.0.0...v3.0.1
[3.0.0]: https://github.com/snstac/takproto/compare/v2.1.1...v3.0.0
[2.1.1]: https://github.com/snstac/takproto/compare/v2.1.0...v2.1.1
[2.1.0]: https://github.com/snstac/takproto/compare/v2.0.0...v2.1.0
[2.0.0]: https://github.com/snstac/takproto/compare/v1.0.2...v2.0.0
[1.0.2]: https://github.com/snstac/takproto/compare/v1.0.1...v1.0.2
[1.0.1]: https://github.com/snstac/takproto/compare/v1.0.0...v1.0.1
[1.0.0]: https://github.com/snstac/takproto/releases/tag/v1.0.0
