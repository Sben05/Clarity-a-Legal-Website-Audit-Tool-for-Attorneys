# Deployment guide

[Back to README](../README.md)

## Current public demo

| Service | Address |
|---|---|
| Clarity app | https://clarity-production-e6f6f8fa.up.railway.app/ |
| Lanternway fictional site | https://lanternway-fictional-site-production.up.railway.app/ |

Both returned HTTP 200 on Dec 7, 2026.

## Railway

The app and the fictional website are separate Railway services.

- **App service.** Built from `Dockerfile` using `railway.json`. Mount a persistent volume at `/data` so checks are
  kept. Railway checks `/healthz` on start. Railway supplies the public hostname in `RAILWAY_PUBLIC_DOMAIN`, and the
  app builds the demo address from it.
- **Website service.** Same image with `CLARITY_SITE_ONLY=1`. The app links to it through `DEMO_SITE_URL`.

Railway references: [variables](https://docs.railway.com/variables/reference),
[volumes](https://docs.railway.com/volumes).

## Render

`render.yaml` is an alternative blueprint. It uses a paid compute plan and a persistent disk.

## What the Docker image contains

The image starts with five fictional client entries, with names and matter numbers only. It locks the model settings
form. Clients already in the data folder are kept. It leaves out this computer's clients, reviews, API key, model
cache, recordings and screenshots. Local saved reviews are never imported. Old captures keep their original source addresses. New checks use the current demo client address.

## Environment variables

Set these in the host, never in source.

| Variable | Use |
|---|---|
| `GEMINI_API_KEY` | Server-side key for reviews and chat. |
| `GEMINI_MODEL` | Model used when no model is saved. Default `gemini-3-flash-preview`. |
| `PUBLIC_URL` | Optional app origin, such as a custom HTTPS domain. Overrides the Railway hostname. |
| `CLARITY_DATA_DIR` | Persistent directory. `/data` in the container. |
| `CLARITY_DEMO_ONLY` | `1` adds the five fictional presentation clients once and skips test-company seeding. |
| `CLARITY_LOCK_SETTINGS` | `1` hides the model settings and rejects settings changes from visitors. |
| `CLARITY_PASSWORD` | Optional shared password. Leave unset for the public demo. |
| `HOST` | `0.0.0.0` in the container. |
| `PORT` | Listening port. Default `8765`. |
| `DEMO_SITE_URL` | Address of the fictional company website service. |
| `CLARITY_SITE_ONLY` | `1` serves only the fictional website and rejects form submissions. |

## Temporary public sharing from a Mac

`scripts/share_public_demo.py` starts a separate demo instance on port 8877 using `data/public-demo`. It passes the
configured model key to that process and keeps local clients private.

Give it a tunnel in one of two ways:

- `--cloudflared /path/to/cloudflared`
- Start a [localhost.run tunnel](https://localhost.run/docs/http-tunnels) with
  `ssh -R 80:127.0.0.1:8877 nokey@localhost.run` and pass its HTTPS address with `--public-url`.

The script checks the public health address, then saves both addresses to `data/public-demo/share.json`. Keep both
processes running and the Mac awake. Temporary addresses change, so use Railway for any link that must keep working.

## After deploying

Validate the fictional site before a presentation:

```bash
python3 scripts/demo_preflight.py "$PUBLIC_URL/demo/"
```

Then open **Settings** and press **Save and test** to confirm the model key works.
