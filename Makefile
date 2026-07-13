# Thin wrappers around docker compose for everyday tasks.
# Dev is the default (docker-compose.yml + docker-compose.override.yml auto-merge).

COMPOSE      = docker compose
COMPOSE_PROD = docker compose -f docker-compose.yml -f docker-compose.prod.yml

.PHONY: help up up-build down logs ps migrate makemigrations superuser \
        backend-shell db-shell fmt prod-up prod-down

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-16s\033[0m %s\n", $$1, $$2}'

up: ## Start the dev stack (foreground)
	$(COMPOSE) up

up-build: ## Rebuild images and start the dev stack
	$(COMPOSE) up --build

down: ## Stop the stack and remove containers
	$(COMPOSE) down

logs: ## Tail logs of all services
	$(COMPOSE) logs -f

ps: ## Show service status
	$(COMPOSE) ps

migrate: ## Apply database migrations
	$(COMPOSE) exec backend python manage.py migrate

makemigrations: ## Generate new migrations from model changes
	$(COMPOSE) exec backend python manage.py makemigrations

superuser: ## Create a Django superuser (admin)
	$(COMPOSE) exec backend python manage.py createsuperuser

backend-shell: ## Open a shell in the backend container
	$(COMPOSE) exec backend bash

db-shell: ## Open a psql shell in the database
	$(COMPOSE) exec db psql -U $${POSTGRES_USER:-sia} -d $${POSTGRES_DB:-sia}

prod-up: ## Build and start the production stack (nginx + gunicorn)
	$(COMPOSE_PROD) up --build -d

prod-down: ## Stop the production stack
	$(COMPOSE_PROD) down
