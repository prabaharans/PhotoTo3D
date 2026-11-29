# Changelog

All notable changes to `yourvendor/powerpack` are documented here.

Format follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).
This project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased]

### Added
- Nothing yet.

---

## [1.0.0] — 2024-01-01

### Added
- `StringHelper` — fluent, chainable string utility (titleCase, camelCase, snakeCase, slugify, truncate, mask, reverse).
- `ArrayHelper` — fluent array utility (filter, map, chunk, unique, flatten, sortBy, groupBy, dot-notation access).
- `DateHelper` — immutable date manipulation (addDays, diffInDays, startOfMonth, diffForHumans, timezone conversion).
- `ApiClient` — Guzzle-based HTTP client with retry middleware, rate-limit handling, and typed exception hierarchy.
- `ApiResponse` — Immutable response DTO with dot-notation access, pagination helpers, and JSON serialization.
- `PowerPackServiceProvider` — Auto-discovered Laravel service provider with full publishing support.
- `PowerPack` Facade — Laravel facade for `StringHelper` and `ArrayHelper`.
- `PowerPackCommand` — Symfony Console CLI tool (`powerpack:run`) with table output.
- `pp_str()` and `pp_arr()` global helper functions.
- PHPUnit 10 test suite: Unit, Feature, and Integration suites.
- GitHub Actions CI/CD pipeline: quality → tests matrix → security audit → release.
- PHPStan level-8 static analysis.
- Laravel Pint PSR-12 code formatting.

---

[Unreleased]: https://github.com/yourvendor/powerpack/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/yourvendor/powerpack/releases/tag/v1.0.0
