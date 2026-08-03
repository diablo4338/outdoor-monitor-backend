ROOT_DIR := $(patsubst %/,%,$(dir $(abspath $(lastword $(MAKEFILE_LIST)))))

-include $(ROOT_DIR)/docker/.env

REGISTRY_LOGIN ?=
IMAGE_NAME ?= weather-backend
TAG ?= latest
PLATFORM ?= linux/amd64
PYTHON ?= $(ROOT_DIR)/.venv/Scripts/python.exe
COMPOSE_PROJECT ?= weather

PUBLISH_IMAGE_BASE := $(if $(REGISTRY_LOGIN),$(REGISTRY_LOGIN)/$(IMAGE_NAME),$(IMAGE_NAME))
API_IMAGE := $(PUBLISH_IMAGE_BASE)-api
WORKER_IMAGE := $(PUBLISH_IMAGE_BASE)-worker
MIGRATE_IMAGE := $(PUBLISH_IMAGE_BASE)-migrate
CLI_IMAGE := $(PUBLISH_IMAGE_BASE)-cli

COMPOSE_ENV_FILE ?= $(ROOT_DIR)/docker/.env
COMPOSE_FILE ?= $(ROOT_DIR)/docker/docker-compose.yml
COMPOSE_BUILD_FILE ?= $(ROOT_DIR)/docker/docker-compose.build.yml
COMPOSE_LOCAL_FILE ?= $(ROOT_DIR)/docker/docker-compose.local.yml
COMPOSE ?= docker compose -p $(COMPOSE_PROJECT) --env-file $(COMPOSE_ENV_FILE) -f $(COMPOSE_FILE)
COMPOSE_BUILD ?= $(COMPOSE) -f $(COMPOSE_BUILD_FILE)
LOCAL_COMPOSE_PROJECT ?= weather-local
COMPOSE_LOCAL ?= docker compose -p $(LOCAL_COMPOSE_PROJECT) --env-file $(COMPOSE_ENV_FILE) -f $(COMPOSE_FILE) -f $(COMPOSE_LOCAL_FILE)
CLI_SERVICE ?= cli
APK_VERSION_CODE ?= $(shell git -C $(ROOT_DIR)/client rev-list --count HEAD)
APK_VERSION_NAME ?= 1.0.$(APK_VERSION_CODE)
APK_OUTPUT ?= $(ROOT_DIR)/build/apk
APK_KEYSTORE ?=
APK_API_BASE_URL ?=
APK_GOOGLE_CLIENT_ID ?=
APK_POLL_INTERVAL_SECONDS ?= 10
APK_GIT_COMMIT ?= $(shell git -C $(ROOT_DIR)/client rev-parse HEAD)
APK_PUBLISHED_AT ?=
APK_LOCAL_OUTPUT ?= $(ROOT_DIR)/build
APK_LOCAL_VERSION_CODE ?= 2000000000
APK_LOCAL_VERSION_NAME ?= 99.0.$(shell git -C $(ROOT_DIR)/client rev-list --count HEAD)
APK_LOCAL_API_BASE_URL ?= http://10.0.2.2:8000
APK_LOCAL_GOOGLE_CLIENT_ID := $(if $(strip $(APK_GOOGLE_CLIENT_ID)),$(APK_GOOGLE_CLIENT_ID),$(shell sed -n 's/^GOOGLE_WEB_CLIENT_ID=//p' $(ROOT_DIR)/client/local.properties 2>/dev/null))

.PHONY: help test build build-api build-worker build-migrate build-cli push push-api push-worker push-migrate push-cli publish build-push compose-build up up-build pull down restart logs ps migrate cli cli-list local-build local-up local-down local-restart local-logs local-ps local-cli local-cli-list apk-build apk-local-build

help:
	@printf '%s\n' \
		'Targets:' \
		'  test           Run backend tests' \
		'  build          Build all service images' \
		'  build-api      Build API image' \
		'  build-worker   Build snapshot worker image' \
		'  build-migrate  Build migration image' \
		'  build-cli      Build CLI image' \
		'  push           Push all service images' \
		'  publish        Build and push all service images' \
		'  build-push     Alias for publish' \
		'  compose-build  Build local compose images through docker-compose.build.yml' \
		'  up             Run local services from existing images' \
		'  up-build       Build and run local services' \
		'  pull           Pull runtime compose images' \
		'  down           Stop local services' \
		'  restart        Restart local services' \
		'  logs           Follow local service logs' \
		'  ps             Show local compose status' \
		'  migrate        Run migrations locally through compose' \
		'  cli            Open user-management CLI in the running cli container' \
		'  cli-list       List users in the running cli container' \
		'  local-build    Build local-only Compose images with the :local tag' \
		'  local-up       Build and start the local test stack using docker/.env' \
		'  local-down     Stop the local test stack' \
		'  local-restart  Rebuild and restart the local test stack' \
		'  local-logs     Follow local test stack logs' \
		'  local-ps       Show local test stack status' \
		'  local-cli      Open CLI in the local test stack' \
		'  local-cli-list List users in the local test stack' \
		'  apk-build       Build a signed APK and release manifest in Docker' \
		'  apk-local-build Build a debug APK and publish it to the local API release directory' \
		'' \
		'Variables:' \
		'  REGISTRY_LOGIN=team IMAGE_NAME=weather-backend TAG=1.0.0 PLATFORM=linux/amd64 COMPOSE_PROJECT=weather'

test:
	"$(PYTHON)" -m pytest

build: build-api build-worker build-migrate build-cli

build-api:
	docker build --platform $(PLATFORM) -f $(ROOT_DIR)/docker/Dockerfile.api -t $(API_IMAGE):$(TAG) $(ROOT_DIR)

build-worker:
	docker build --platform $(PLATFORM) -f $(ROOT_DIR)/docker/Dockerfile.worker -t $(WORKER_IMAGE):$(TAG) $(ROOT_DIR)

build-migrate:
	docker build --platform $(PLATFORM) -f $(ROOT_DIR)/docker/Dockerfile.migrate -t $(MIGRATE_IMAGE):$(TAG) $(ROOT_DIR)

build-cli:
	docker build --platform $(PLATFORM) -f $(ROOT_DIR)/docker/Dockerfile.cli -t $(CLI_IMAGE):$(TAG) $(ROOT_DIR)

push: push-api push-worker push-migrate push-cli

push-api:
	docker push $(API_IMAGE):$(TAG)

push-worker:
	docker push $(WORKER_IMAGE):$(TAG)

push-migrate:
	docker push $(MIGRATE_IMAGE):$(TAG)

push-cli:
	docker push $(CLI_IMAGE):$(TAG)

publish: build push

compose-build:
	$(COMPOSE_BUILD) build

up:
	$(COMPOSE) up -d --remove-orphans

up-build:
	$(COMPOSE_BUILD) up -d --build --remove-orphans

pull:
	$(COMPOSE) pull

down:
	$(COMPOSE) down --remove-orphans

restart: down up

rebuild: down up-build

logs:
	$(COMPOSE) logs -f

ps:
	$(COMPOSE) ps

migrate:
	$(COMPOSE) run --rm migrate

cli:
	$(COMPOSE) exec $(CLI_SERVICE) python -m cli

cli-list:
	$(COMPOSE) exec $(CLI_SERVICE) python -m cli list

local-build:
	$(COMPOSE_LOCAL) build

local-up:
	$(COMPOSE_LOCAL) up -d --build --remove-orphans

local-down:
	$(COMPOSE_LOCAL) down --remove-orphans

local-restart: local-down local-up

local-logs:
	$(COMPOSE_LOCAL) logs -f

local-ps:
	$(COMPOSE_LOCAL) ps

local-cli:
	$(COMPOSE_LOCAL) exec $(CLI_SERVICE) python -m cli

local-cli-list:
	$(COMPOSE_LOCAL) exec $(CLI_SERVICE) python -m cli list

apk-build:
	@docker buildx build --file $(ROOT_DIR)/client/docker/Dockerfile.apk --target artifact --output type=local,dest=$(APK_OUTPUT) --build-arg VERSION_NAME=$(APK_VERSION_NAME) --build-arg VERSION_CODE=$(APK_VERSION_CODE) --build-arg RELEASE_API_BASE_URL=$(APK_API_BASE_URL) --build-arg POLL_INTERVAL_SECONDS=$(APK_POLL_INTERVAL_SECONDS) --build-arg GIT_COMMIT=$(APK_GIT_COMMIT) --build-arg PUBLISHED_AT=$(APK_PUBLISHED_AT) --secret id=google_web_client_id,env=APK_GOOGLE_CLIENT_ID --secret id=release_keystore,src=$(APK_KEYSTORE) --secret id=signing_store_password,env=SIGNING_STORE_PASSWORD --secret id=signing_key_password,env=SIGNING_KEY_PASSWORD $(ROOT_DIR)/client

apk-local-build:
	@APK_LOCAL_GOOGLE_CLIENT_ID='$(APK_LOCAL_GOOGLE_CLIENT_ID)' docker buildx build --file $(ROOT_DIR)/client/docker/Dockerfile.apk --target artifact --output type=local,dest=$(APK_LOCAL_OUTPUT) --build-arg BUILD_VARIANT=debug --build-arg VERSION_NAME=$(APK_LOCAL_VERSION_NAME) --build-arg VERSION_CODE=$(APK_LOCAL_VERSION_CODE) --build-arg RELEASE_API_BASE_URL=$(APK_LOCAL_API_BASE_URL) --build-arg POLL_INTERVAL_SECONDS=$(APK_POLL_INTERVAL_SECONDS) --build-arg GIT_COMMIT=$(APK_GIT_COMMIT) --build-arg PUBLISHED_AT=$(APK_PUBLISHED_AT) --secret id=google_web_client_id,env=APK_LOCAL_GOOGLE_CLIENT_ID $(ROOT_DIR)/client
