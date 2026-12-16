# HookSafe

A small webhook receiver that **never loses or double-processes an event**. It verifies who sent each webhook, ignores duplicates, delivers events to your service with retries, and keeps failed events in a list you can replay.

Webhooks are how services like payment providers tell your app that something happened. They are sent over the network, so they can arrive twice, arrive forged, or hit a destination that is down. HookSafe handles those cases.

## How it works

```mermaid
flowchart LR
    S[Sender] -->|signed POST| R[Receive endpoint]
    R -->|bad signature| X[401 rejected]
    R -->|already seen| D[200 duplicate, ignored]
    R -->|new event| DB[(PostgreSQL queue)]
    DB --> W[Worker]
    W -->|success| OK[delivered]
    W -->|failure, retry with backoff| DB
    W -->|5 failures| DL[dead-letter list]
    DL -->|manual replay| DB
```

| Problem | What HookSafe does |
|---|---|
| Anyone can send a fake webhook | Checks an HMAC-SHA256 signature of the raw body (`X-Signature: sha256=...`) |
| The sender retries and the event arrives twice | A unique constraint on the event id; the second copy gets `200 duplicate` and is not saved again |
| The destination is down | Retries after 2s, 4s, 8s, 16s (exponential backoff) |
| An event keeps failing | After 5 attempts it is marked `dead` and listed at `GET /dead-letters/` |
| You fixed the destination | `POST /dead-letters/<id>/replay/` puts the event back in the queue |
| Two workers run at once | `SELECT ... FOR UPDATE SKIP LOCKED` so each event is taken by only one worker |

PostgreSQL is used as the queue. There is no Redis or Celery.

## Run it locally

You need Python 3.12+ and PostgreSQL.

```
pip install -r requirements.txt
```

Create a database called `hooksafe`, then set these variables (PowerShell shown; on Mac/Linux use `export`):

```
$env:DB_NAME="hooksafe"
$env:DB_PASSWORD="your-password"
python manage.py migrate
```

Without `DB_NAME`, the project falls back to SQLite, which is fine for trying it but cannot do row locking.

## Demo: fail, retry, dead, replay

Open four terminals in the project folder (set the `$env:` variables in each).

```
# 1  the HookSafe server
python manage.py runserver

# 2  the worker
python manage.py run_worker

# 3  send an event while the destination is DOWN (nothing is running on port 9000)
python demo/send_event.py evt_100
python demo/send_event.py evt_100      # same id again: 200 duplicate
```

Watch terminal 2: five failed attempts over about 30 seconds, then the event is `dead`.

```
python demo/dead_letters.py list       # shows evt_100 and the error
```

```
# 4  bring the destination UP
python demo/fake_target.py
```

```
# 3  replay
python demo/dead_letters.py replay evt_100
```

Terminal 4 prints the received event and terminal 2 shows `delivered`.

## Tests

```
python -m pytest
```

The tests cover signatures (valid, missing, wrong, tampered body), duplicate handling, retry and backoff timing, the move to `dead` after 5 attempts, replay, the admin key, and two workers running together (this one needs PostgreSQL and is skipped on SQLite). GitHub Actions runs the suite against PostgreSQL on every push.

## Configuration

| Variable | Purpose | Default |
|---|---|---|
| `HOOKSAFE_SIGNING_SECRET` | Shared secret used to verify signatures | `dev-secret-change-me` |
| `HOOKSAFE_ADMIN_KEY` | Header `X-Admin-Key` needed for the dead-letter endpoints | `dev-admin-key` |
| `HOOKSAFE_TARGET_URL` | Where events are delivered | `http://127.0.0.1:9000/` |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | PostgreSQL connection | SQLite if `DB_NAME` is unset |

The defaults are for development only. Change the secret and admin key before using this for anything real.

## Limitations

- **At-least-once delivery.** If the worker crashes after the destination received an event but before the result is saved, the event is sent again. Destinations should tolerate a repeat, using the event id.
- One destination for all events, and one shared signing secret.
- The worker polls once a second and keeps a database transaction open while it delivers, so it suits small volumes, not heavy traffic. I have not load tested it.
- Admin access is a single shared key, not user accounts.
- Retry settings (5 attempts, 2 second base delay) are constants in `webhooks/worker.py`, not configuration.

## How I built this

I built this with help from an AI assistant (Claude). It wrote the first versions of the code and tests; I worked through each piece, typed and ran the code, made changes myself, and checked it with the tests.