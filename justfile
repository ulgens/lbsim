COMPOSE_CMD := "docker compose"

# List available commands
default:
    @just --list --unsorted

# Build the Docker containers
[group("compose")]
build *ARGS:
    {{ COMPOSE_CMD }} --progress plain build {{ ARGS }}

# Start the Docker containers
[group("compose")]
up *ARGS:
    {{ COMPOSE_CMD }} up --build {{ ARGS }}

# Stop the Docker containers
[group("compose")]
stop *ARGS:
    {{ COMPOSE_CMD }} stop {{ ARGS }}

# View container logs
[group("compose")]
logs *ARGS:
    {{ COMPOSE_CMD }} logs -f {{ ARGS }}

# Open a bash shell in the backend container
[group("backend")]
bash:
    {{ COMPOSE_CMD }} run --rm backend bash

# Run backend tests inside the container
[group("backend")]
test *ARGS:
    {{ COMPOSE_CMD }} run --rm backend uv run pytest {{ ARGS }}
