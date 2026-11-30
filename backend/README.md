# lbsim-backend

FastAPI backend for the deterministic load balancer simulation.

## Development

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
