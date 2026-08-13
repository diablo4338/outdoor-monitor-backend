ROOT_DIR := $(patsubst %/,%,$(dir $(abspath $(lastword $(MAKEFILE_LIST)))))

-include $(ROOT_DIR)/docker/.env

REGISTRY_LOGIN ?=
IMAGE_NAME ?= weather-backend
TAG ?= latest
PLATFORM ?= linux/amd64,linux/arm64
COMPOSE_PROJECT ?= weather-local

IMAGE_BASE := $(if $(REGISTRY_LOGIN),$(REGISTRY_LOGIN)/$(IMAGE_NAME),$(IMAGE_NAME))
COMPOSE := docker compose -p $(COMPOSE_PROJECT) --env-file $(ROOT_DIR)/docker/.env \
	-f $(ROOT_DIR)/docker/docker-compose.yml \
	-f $(ROOT_DIR)/docker/docker-compose.local.yml

.PHONY: help build restart publish cli

help:
	@printf '%s\n' \
		'Targets:' \
		'  build             Build Compose images' \
		'  restart           Stop, rebuild, and start the stack' \
		'  publish          Build and push all service images' \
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

cli:
	$(COMPOSE) exec cli python -m cli
