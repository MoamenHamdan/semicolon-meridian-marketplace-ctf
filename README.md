# Semicolon Meridian Marketplace CTF

Separate, self-contained web-security CTF. The main workshop URL is **http://127.0.0.1:8087**.

It has ten flags: three easy, three medium, three hard, and one extra-hard controlled request-boundary lab. The main gateway is a small purpose-built service so the cache and request-boundary exercises work without an external dependency.

## Start

```bash
cd ~/Documents/ChatGPT/SOC\ level2/semicolon-marketplace-ctf
./generate_ctf_secrets.sh
docker compose up -d --build
```

## Export flags

```bash
./export_flags.sh
```

Upload `semicolon-marketplace-flags.json` to the scoring platform. It contains ten flags totaling **2,300 points**. Keep `.env` and this generated JSON private.

## Reset the round

```bash
docker compose down
docker compose up -d --build
```

This resets the in-memory rewards and gateway cache while preserving your generated flag values.
