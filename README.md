# Clawboard

Elka's personal data-engineering command center and Claw worklog.

## Run

```bash
docker compose up -d --build
```

Open: http://10.10.20.10:8791

## CLI

```bash
export CLAWBOARD_URL=http://127.0.0.1:8791
export CLAWBOARD_API_TOKEN=<copy from .env>
python app/cli/clawboard.py projects
```
