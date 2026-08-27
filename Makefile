ROOT_DIR := $(patsubst %/,%,$(dir $(abspath $(lastword $(MAKEFILE_LIST)))))
COMPOSE := docker compose -p weather-local --env-file $(ROOT_DIR)/docker/.env -f $(ROOT_DIR)/docker/docker-compose.yml
APK_TARGETS := apk-local-build apk-test-publish
APK_VERSION := $(filter-out $(APK_TARGETS),$(MAKECMDGOALS))
TAG_NAME := $(word 2,$(MAKECMDGOALS))

ifneq ($(filter $(APK_TARGETS),$(MAKECMDGOALS)),)
ifneq ($(words $(APK_VERSION)),0)
ifneq ($(words $(APK_VERSION)),1)
$(error Pass exactly one version, for example: make apk-local-build 1.2.5)
endif
.PHONY: $(APK_VERSION)
$(APK_VERSION):
	@:
endif
endif

ifneq ($(filter tag,$(MAKECMDGOALS)),)
ifneq ($(words $(MAKECMDGOALS)),1)
ifneq ($(words $(MAKECMDGOALS)),2)
$(error Pass exactly one tag, for example: make tag v1.2.3)
endif
.PHONY: $(TAG_NAME)
$(TAG_NAME):
	@:
endif
endif

.PHONY: help build restart cli tag apk-local-build apk-test-publish

help:
	@printf '%s\n' 'build' 'restart' 'cli' 'tag TAG' 'apk-local-build VERSION' 'apk-test-publish VERSION'

build:
	$(COMPOSE) build

restart:
	$(COMPOSE) down --remove-orphans
	$(COMPOSE) up -d --build --remove-orphans

cli:
	$(COMPOSE) exec cli python -m weather_backend.auth.cli

tag:
	@test -n "$(TAG_NAME)" || (echo "Usage: make tag v1.2.3" >&2; exit 2)
	@git check-ref-format "refs/tags/$(TAG_NAME)" >/dev/null || (echo "Invalid tag: $(TAG_NAME)" >&2; exit 2)
	git fetch --tags origin
	@if git rev-parse --verify --quiet "refs/tags/$(TAG_NAME)" >/dev/null; then echo "Tag already exists: $(TAG_NAME)" >&2; exit 1; fi
	git tag -a "$(TAG_NAME)" -m "Release $(TAG_NAME)"
	git push origin "$(TAG_NAME)"
