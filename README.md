# Garapan Radar Agent

A personal agent built for **Fly.io Hack-mas**, running on a Fly.io Sprite.

It triages crypto, testnet and bounty opportunities for a phone-only,
zero-capital operator and returns a verdict in Indonesian work slang:
**GARAP** (do it), **PANTAU** (watch) or **LEWATI** (skip), with a
0 to 100 score, plain reasons, deadline pressure, and a persistent
decision memory stored on the Sprite filesystem.

## Sprites connector

The agent uses the **GitHub Sprites connector**. When the connector is
granted to the Sprite, the agent reads the connector gateway metadata
(`connectors.json`, refreshed at deploy time from
`fly sprites connectors list --json`) and calls the GitHub search API
through the connector `gateway_base_url` to check whether the project
behind an opportunity has a real, active repository. The GitHub
credential stays with the connector gateway and never reaches the
Sprite. Without the connector, scoring still works from the submitted
facts and the UI states the connector status honestly.

## Run

```sh
python3 app.py            # serves on $PORT, default 8080
```

On the Sprite it runs as the `http` service:

```sh
fly sprites services register http --port 8080 --cwd /home/sprite/garapan-radar -- python3 app.py
```

## Design rules

- Zero capital and phone-only first: cost and desktop requirements are
  scored hard, because that is the operator's real constraint.
- A passed deadline is an automatic heavy penalty. An unfinished task
  is not proof it is still open.
- No wallet, no secrets, no personal data. Decision memory holds only
  opportunity names, scores and timestamps.
- Python standard library only, so the Sprite needs no installs.
