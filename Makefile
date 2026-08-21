ROOT_DIR := $(patsubst %/,%,$(dir $(abspath $(lastword $(MAKEFILE_LIST)))))
COMPOSE := docker compose -p weather-local --env-file $(ROOT_DIR)/docker/.env -f $(ROOT_DIR)/docker/docker-compose.yml
APK_TARGETS := apk-local-build apk-test-publish
APK_VERSION := $(filter-out $(APK_TARGETS),$(MAKECMDGOALS))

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

.PHONY: help build restart cli apk-local-build apk-test-publish

help:
	@printf '%s\n' 'build' 'restart' 'cli' 'apk-local-build VERSION' 'apk-test-publish VERSION'

build:
	$(COMPOSE) build

restart:
	$(COMPOSE) down --remove-orphans
	$(COMPOSE) up -d --build --remove-orphans

cli:
	$(COMPOSE) exec cli python -m cli
