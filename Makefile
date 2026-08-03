ROOT_DIR := $(patsubst %/,%,$(dir $(abspath $(lastword $(MAKEFILE_LIST)))))

-include $(ROOT_DIR)/docker/.env

REGISTRY_LOGIN ?=
IMAGE_NAME ?= weather-backend
TAG ?= latest
PLATFORM ?= linux/amd64
COMPOSE_PROJECT ?= weather-local

IMAGE_BASE := $(if $(REGISTRY_LOGIN),$(REGISTRY_LOGIN)/$(IMAGE_NAME),$(IMAGE_NAME))
COMPOSE := docker compose -p $(COMPOSE_PROJECT) --env-file $(ROOT_DIR)/docker/.env \
	-f $(ROOT_DIR)/docker/docker-compose.yml \
	-f $(ROOT_DIR)/docker/docker-compose.local.yml

APK_VERSION_CODE ?= $(shell expr 2000000000 + $$(git -C $(ROOT_DIR)/client rev-list --count HEAD))
APK_VERSION_NAME ?= 65.0.$(shell git -C $(ROOT_DIR)/client rev-list --count HEAD)
APK_API_HOST ?= 10.0.2.2
APK_API_BASE_URL := http://$(APK_API_HOST):$(API_PORT)
APK_POLL_INTERVAL_SECONDS ?= 10
APK_GIT_COMMIT ?= $(shell git -C $(ROOT_DIR)/client rev-parse HEAD)
APK_PUBLISHED_AT ?=
APK_GOOGLE_CLIENT_ID := $(if $(strip $(APK_GOOGLE_CLIENT_ID)),$(APK_GOOGLE_CLIENT_ID),$(shell sed -n 's/^GOOGLE_WEB_CLIENT_ID=//p' $(ROOT_DIR)/client/local.properties 2>/dev/null))

.PHONY: help build restart publish apk-build cli

help:
	@printf '%s\n' \
		'Targets:' \
		'  build             Build Compose images' \
		'  restart           Stop, rebuild, and start the stack' \
		'  publish          Build and push all service images' \
		'  apk-build         Build a debug APK for testing' \
		'  cli               Open the CLI in the stack' \
		'' \
		'Publish variables:' \
		'  REGISTRY_LOGIN=team IMAGE_NAME=weather-backend TAG=1.0.0 PLATFORM=linux/amd64'

build:
	$(COMPOSE) build

restart:
	$(COMPOSE) down --remove-orphans
	$(COMPOSE) up -d --build --remove-orphans

publish:
	docker build --platform $(PLATFORM) -f $(ROOT_DIR)/docker/Dockerfile.api -t $(IMAGE_BASE)-api:$(TAG) $(ROOT_DIR)
	docker build --platform $(PLATFORM) -f $(ROOT_DIR)/docker/Dockerfile.worker -t $(IMAGE_BASE)-worker:$(TAG) $(ROOT_DIR)
	docker build --platform $(PLATFORM) -f $(ROOT_DIR)/docker/Dockerfile.migrate -t $(IMAGE_BASE)-migrate:$(TAG) $(ROOT_DIR)
	docker build --platform $(PLATFORM) -f $(ROOT_DIR)/docker/Dockerfile.cli -t $(IMAGE_BASE)-cli:$(TAG) $(ROOT_DIR)
	docker push $(IMAGE_BASE)-api:$(TAG)
	docker push $(IMAGE_BASE)-worker:$(TAG)
	docker push $(IMAGE_BASE)-migrate:$(TAG)
	docker push $(IMAGE_BASE)-cli:$(TAG)

apk-build:
	@APK_GOOGLE_CLIENT_ID='$(APK_GOOGLE_CLIENT_ID)' docker buildx build --file $(ROOT_DIR)/client/docker/Dockerfile.apk --target artifact --output type=local,dest=$(ROOT_DIR)/build --build-arg BUILD_VARIANT=debug --build-arg VERSION_NAME=$(APK_VERSION_NAME) --build-arg VERSION_CODE=$(APK_VERSION_CODE) --build-arg RELEASE_API_BASE_URL=$(APK_API_BASE_URL) --build-arg POLL_INTERVAL_SECONDS=$(APK_POLL_INTERVAL_SECONDS) --build-arg GIT_COMMIT=$(APK_GIT_COMMIT) --build-arg PUBLISHED_AT=$(APK_PUBLISHED_AT) --secret id=google_web_client_id,env=APK_GOOGLE_CLIENT_ID $(ROOT_DIR)/client

cli:
	$(COMPOSE) exec cli python -m cli
