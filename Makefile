.PHONY: sandbox up down test

sandbox:
	docker build -t swarm-sandbox:latest docker/sandbox/

up:
	docker-compose up --build -d

down:
	docker-compose down

test:
	uv run pytest
