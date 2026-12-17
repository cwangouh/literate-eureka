COMPOSE := docker compose
TEST_COMPOSE := $(COMPOSE) -p literate-eureka-tests -f docker-compose.test.yml

.PHONY: up down ruff mypy pytest

up:
	$(COMPOSE) up --build

down:
	$(COMPOSE) down

ruff:
	$(TEST_COMPOSE) run --rm --no-deps --build tests ruff check app tests alembic

mypy:
	$(TEST_COMPOSE) run --rm --no-deps --build tests mypy app alembic

pytest:
	$(TEST_COMPOSE) up --build --abort-on-container-exit --exit-code-from tests
