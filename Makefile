PYTHON ?= python3

.DEFAULT_GOAL := help

.PHONY: all modules clean load unload sign test test-python lint-python check release-archive help

all: modules

modules:
	$(MAKE) -C driver modules

sign:
	$(MAKE) -C driver sign

clean:
	$(MAKE) -C driver clean

load: modules
	-sudo rmmod opengoodixspi
	sudo insmod driver/opengoodixspi.ko

unload:
	sudo rmmod opengoodixspi

test: test-python

test-python:
	$(PYTHON) -m unittest discover -s tests -p 'test_*.py' -v

lint-python:
	$(PYTHON) -m compileall -q tools tests

check: lint-python test-python

release-archive:
	@test -n "$(TAG)" || (echo "Usage: make release-archive TAG=v0.3.1" >&2; exit 2)
	bash scripts/package-source.sh "$(TAG)"

help:
	@printf '%s\n' \
	  'OpenGoodixSPI developer targets:' \
	  '  make modules       Build the out-of-tree kernel module' \
	  '  make test          Run offline protocol and tooling tests' \
	  '  make lint-python   Compile-check Python tooling and tests' \
	  '  make check         Run all offline checks' \
	  '  make clean         Remove local build artifacts' \
	  '  make load          Build and load the module (requires root)' \
	  '  make unload        Unload the module (requires root)' \
	  '  make sign          Sign the module (set SIGNING_KEY and SIGNING_CERT)'
