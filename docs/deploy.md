# Putting the product online (real mode)

One Linux server runs three containers from `deploy/compose.yml`:
- **app:** `--real --live --channel telegram`
- **proxy:** Caddy, which gets the HTTPS certificate by itself
- **backup:** an archive a day; the newest 14 are kept

All data sits in one Docker volume. The public demo (https://vouchsafe-demo.onrender.com) stays as it is: offline, sample data only.

The app refuses to start on a public address unless:
- `SIGNUP_CODES` is set (sign-up is by invite only), and
- with real AI or real messages, `PAID_LLM=yes` is set (real bills never go through a free AI tier).

## 1. Get a server (Oracle Cloud, Always Free) — about 15 minutes, needs your own account

1. Sign up at cloud.oracle.com (Free Tier). It asks for a card to verify you; Always Free resources are not charged.
   Pick **India South (Hyderabad)** or **India West (Mumbai)** as your home region (it can't be changed later).
2. **Compute → Instances → Create instance:**
   - Image: **Ubuntu 24.04**.
   - Shape: **Ampere VM.Standard.A1.Flex, 2 OCPU, 12 GB** (the free allowance is 4 OCPU and 24 GB).
     - If it says "out of capacity", try another availability domain, or try again later.
   - Add your SSH public key.
   - Keep "Assign a public IPv4 address" on.
3. **Networking → your VCN → Security list → Add ingress rules:** TCP **80** and **443** from `0.0.0.0/0`.
4. Note the instance's **public IP**.

## 2. Give it a name — 2 minutes

Pick one:
- **No account:** use `<ip-with-dashes>.sslip.io`, for example `152-67-10-20.sslip.io`. It already points at that IP.
- **A nicer name:** a free subdomain at duckdns.org (sign in there), pointed at the public IP.

This is your `DOMAIN`.

## 3. Prepare the server — about 10 minutes

```bash
ssh ubuntu@<public-ip>
```

Oracle's Ubuntu image blocks incoming ports in its own firewall; open 80 and 443:

```bash
sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 80 -j ACCEPT && sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 443 -j ACCEPT && sudo netfilter-persistent save
```

Install Docker from Ubuntu's own packages:

```bash
sudo apt-get update && sudo apt-get install -y docker.io docker-compose-v2 git && sudo usermod -aG docker ubuntu
```

Log out and back in, so the `docker` group applies. Then get the code:

```bash
git clone https://github.com/daks19/vouchsafe.git && cd vouchsafe
```

## 4. Settings and keys — 5 minutes

Create `~/vouchsafe/.env`. It's never committed; only you type it, on the server:

```
LLM_PROVIDER=claude            # or gemini, with a PAID key
ANTHROPIC_API_KEY=...          # the paid key for the provider above
PAID_LLM=yes                   # say yes only when the key is paid
SARVAM_API_KEY=...             # voice
TELEGRAM_BOT_TOKEN=...         # the product's bot (not the one your laptop demo polls)
SIGNUP_CODES=pick-a-long-code  # give it only to the CAs you invite
```

Accounts (optional): add the three Supabase values and the demo login to the same file, and passwords are checked by
Supabase instead of the local store. Take them from Project Settings → API Keys (the `sb_publishable_` and
`sb_secret_` ones, not the legacy keys). The secret one stays on the server.

```
SUPABASE_URL=https://<project>.supabase.co
SUPABASE_PUBLISHABLE_KEY=sb_publishable_...
SUPABASE_SECRET_KEY=sb_secret_...         # secret: server only
DEMO_LOGIN_EMAIL=demo@vouchsafe.app       # the public demo shows these two on its sign-in page
DEMO_LOGIN_PASSWORD=...
```

On the public demo (Render) add the same five values in the service's Environment settings. A free Supabase project
pauses after a week with no use: sign in with the demo login once a week, or press Restore in the dashboard.

**Live AI on the public demo (optional).** Add `LIVE_AI=1` and `GEMINI_API_KEY` (a free key from aistudio.google.com)
to the same Environment settings. Then Ask, a typed reply the script doesn't know, and an unrecorded translation use
the AI, with a budget of 200 live calls a day for the whole demo (25 per client). Past the budget, or when the free
tier is busy, the demo answers from its recorded readings and says so. Free tiers may train on what they receive:
this is for the fictional demo only, never for `--real`.

**Put the keys in a Secret File named `.env`.** On a Docker service Render mounts it at `/etc/secrets/.env`, and the app reads
that path as well as `.env` in its own folder. Keep `LLM_PROVIDER=gemini` for live AI: it refuses a Lyzr or Claude key on the
public demo. Add `SARVAM_API_KEY` for voice typing in browsers without a speech service (Brave); each recording uses one of
the day's live calls.

A Telegram bot can be polled by only one server at a time. Stop any laptop dashboard that uses the same bot.

## 5. Start it — about 10 minutes for the first build

```bash
cd ~/vouchsafe/deploy && DOMAIN=<your-domain> docker compose up -d --build
```

Check that it's up:
- `docker compose ps` shows `app` as healthy.
- `https://<your-domain>` opens the sign-in page.
- Create your account with the invite code, then add the sample client and open a case.

## Every day after

**Update** to the latest `main`:

```bash
cd ~/vouchsafe && git pull && cd deploy && DOMAIN=<your-domain> docker compose up -d --build
```

**Logs:**

```bash
cd ~/vouchsafe/deploy && docker compose logs --tail 100 app
```

**Backups** are in the volume, one a day. List them, and copy the newest off the server:

```bash
cd ~/vouchsafe/deploy && docker compose exec backup ls -l /data/backups
```

```bash
cd ~/vouchsafe/deploy && docker compose cp backup:/data/backups ./backups-copy
```

**Restore** a backup:
1. Stop the app: `docker compose stop app`.
2. Unpack the archive over an empty `/data/var` in the `app` container's volume.
3. Start the app again: `docker compose start app`.

## Paid Render instead of Oracle

The same `compose.yml` setup runs on any Docker host. On Render, use one web service built from the repo's
`Dockerfile`:
- Start command: the `app` command from `compose.yml`, with `--var /data/var`.
- A 1 GB disk mounted at `/data`.
- The settings above as environment variables.

Render provides HTTPS itself, so the proxy isn't needed. The daily backup needs a Render cron job.
