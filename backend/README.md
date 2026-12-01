# lbsim-backend

FastAPI backend for the deterministic load balancer simulation.

## Development

Copy .env.example to .env and edit it if necessary.

```bash
# With Just
just build
just test

# Without Just
docker compuse build
docker compose run --rm backend uv run pytest
```

## Run locally

```bash
# With Just
just up

# Without Just
docker compose up --build
```
