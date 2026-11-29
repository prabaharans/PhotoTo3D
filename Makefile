.PHONY: help install test test-coverage lint analyse format check clean

# Default target
help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) \
	| sort \
	| awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}'
	@echo ""

# ─── Setup ───────────────────────────────────────────────────────────────────

install: ## Install all Composer dependencies
	composer install --prefer-dist --no-interaction

install-lowest: ## Install lowest compatible dependency versions
	composer update --prefer-lowest --prefer-dist --no-interaction

update: ## Update all dependencies to latest
	composer update --prefer-dist --no-interaction

# ─── Testing ─────────────────────────────────────────────────────────────────

test: ## Run the full test suite
	./vendor/bin/phpunit

test-unit: ## Run only Unit tests
	./vendor/bin/phpunit --testsuite Unit

test-feature: ## Run only Feature tests
	./vendor/bin/phpunit --testsuite Feature

test-integration: ## Run only Integration tests
	./vendor/bin/phpunit --testsuite Integration

test-coverage: ## Run tests with HTML coverage report
	./vendor/bin/phpunit --coverage-html coverage
	@echo "Coverage report: coverage/index.html"

test-watch: ## Watch for changes and re-run tests (requires entr)
	find src tests -name '*.php' | entr -c ./vendor/bin/phpunit

# ─── Code Quality ────────────────────────────────────────────────────────────

lint: ## Check code style with Pint (dry-run)
	./vendor/bin/pint --test

format: ## Auto-fix code style with Pint
	./vendor/bin/pint

analyse: ## Run PHPStan static analysis (level 8)
	./vendor/bin/phpstan analyse src --level=8

security: ## Audit dependencies for known vulnerabilities
	composer audit

# ─── Combined ────────────────────────────────────────────────────────────────

check: format analyse test ## Format, analyse, and test (pre-push checklist)

ci: lint analyse test ## Simulate the CI pipeline locally

# ─── Release ─────────────────────────────────────────────────────────────────

release: ## Tag and push a new release (usage: make release VERSION=1.2.0)
ifndef VERSION
	$(error VERSION is not set. Usage: make release VERSION=1.2.0)
endif
	@echo "Tagging v$(VERSION)..."
	git add -A
	git commit -m "chore: release v$(VERSION)" || true
	git tag -a "v$(VERSION)" -m "Release v$(VERSION)"
	git push origin main --tags
	@echo "✅ Released v$(VERSION)"

# ─── Cleanup ─────────────────────────────────────────────────────────────────

clean: ## Remove generated files (coverage, cache)
	rm -rf coverage .phpunit.cache .phpstan.cache vendor/
	@echo "Cleaned up."
