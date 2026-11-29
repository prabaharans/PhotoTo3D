# Contributing to PowerPack

Thank you for considering contributing! Here's how to get started.

---

## Local Setup

```bash
git clone https://github.com/yourvendor/powerpack.git
cd powerpack
make install
```

## Running Tests

```bash
make test             # full suite
make test-unit        # unit only
make test-coverage    # with HTML report → coverage/index.html
```

## Code Style

This project follows **PSR-12** enforced by [Laravel Pint](https://laravel.com/docs/pint).

```bash
make format   # auto-fix
make lint     # dry-run check
```

## Static Analysis

PHPStan level 8 is required.

```bash
make analyse
```

## Pre-Push Checklist

Run `make check` — it formats, analyses, and tests in one shot.

---

## Pull Request Guidelines

1. Branch from `develop` using the convention: `feat/my-feature` or `fix/the-bug`
2. Write tests for every new behaviour
3. Update `CHANGELOG.md` under `[Unreleased]`
4. Pass all CI checks before requesting review

## Reporting Bugs

Open an [issue](https://github.com/yourvendor/powerpack/issues) with:
- PHP version
- Package version
- Minimal reproduction case
