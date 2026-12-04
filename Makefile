.PHONY: install sync update check

# Install or update yastack in every provider CLI found on PATH (claude, agy, codex).
install sync:
	./scripts/install.sh

# Fast-forward this checkout and sync every installed provider CLI.
update:
	./scripts/install.sh --pull

# Validate stack invariants and plugin manifests.
check:
	python3 scripts/check.py
