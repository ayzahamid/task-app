set dollar := true

default:
    @just --list --unsorted

# Bring the whole stack up in the background.
up:
    @test -f .env || cp .env.example .env
    docker compose up -d --build
    @echo ""
    @echo "  app    http://localhost:3000"
    @echo "  api    http://localhost:8000/api/docs"
    @echo "  mail   http://localhost:8025"
    @echo ""

down:
    docker compose down

# Stop everything and drop the database volume.
reset:
    docker compose down -v

logs service="":
    docker compose logs -f {{ service }}

restart service:
    docker compose restart {{ service }}

migrate:
    docker compose exec api python manage.py migrate

makemigrations *args:
    docker compose exec api python manage.py makemigrations {{ args }}

# Load the demo organisation and its people.
seed:
    docker compose exec api python manage.py seed_demo

shell:
    docker compose exec api python manage.py shell

psql:
    docker compose exec postgres psql -U taskapp -d taskapp

test *args:
    docker compose exec api pytest {{ args }}

test-web *args:
    docker compose exec web npm test {{ args }}

lint:
    docker compose exec api ruff check .
    docker compose exec api ruff format --check .
    docker compose exec web npm run lint
    docker compose exec web npx tsc --noEmit

fmt:
    docker compose exec api ruff check --fix .
    docker compose exec api ruff format .
    docker compose exec web npx prettier --write .
