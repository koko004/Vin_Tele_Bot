# Vin Tele Bot 🦝

A real-time Vinted search and notification bot with a dark-themed web UI. Monitor multiple search queries, get instant Telegram alerts, track prices, and manage favorites — all from one place.

---

## Quick Start

```bash
git clone https://github.com/koko004/Vin_Tele_Bot.git
cd Vin_Tele_Bot
docker compose up -d --build
```

Then open [http://localhost:8000](http://localhost:8000)

**Default login:** `admin` / `vintedadmin`

---

## Features

- **Dark Theme UI** — Modern dark interface across all pages
- **Login System** — Protected web UI with user/password authentication
- **Favorites / Watchlist** — Save products you like and track price changes
- **Per-Query Search** — Start/stop search for each query individually from the Queries page
- **Show Old Articles** — Toggle to bypass time threshold and see all results
- **Telegram Notifications** — Get instant alerts for new listings
- **Telegram /search Command** — Trigger manual search from Telegram
- **Multiple Queries** — Monitor multiple Vinted searches simultaneously
- **Image Search** — Search by image UUID for visual matching
- **Country Allowlist** — Filter items by seller country
- **RSS Feed** — Subscribe to search results with any RSS reader
- **Button Animations** — Smooth hover and click effects throughout the UI
- **Configurable Threshold** — Set how many minutes an item counts as "new"

---

## Installation

### Docker Compose (Recommended)

```yaml
version: '3.8'
services:
  vinted-notifications:
    build: ./app
    ports:
      - "8000:8000"
    volumes:
      - VN_data:/app/data
      - VN_logs:/app/logs
    restart: unless-stopped

volumes:
  VN_data:
  VN_logs:
```

```bash
docker compose up -d --build
```

### Self-Build

```bash
git clone https://github.com/koko004/Vin_Tele_Bot.git
cd Vin_Tele_Bot
pip install -r app/requirements.txt
cd app
python vinted_notifications.py
```

---

## Web UI Pages

| Page | Description |
|------|-------------|
| **Dashboard** | Overview of stats, recent items, and last found item |
| **Queries** | Add/edit/remove search queries, start search per query |
| **Items** | Browse all found items with card/list view, filter by query, favorite button |
| **Favorites** | Watchlist of saved items with price change tracking |
| **Allowlist** | Filter by seller country (ISO3166) |
| **Configuration** | Telegram, RSS, proxy, system settings, password change |
| **Logs** | View application logs in real time |

---

## Telegram Commands

| Command | Description |
|---------|-------------|
| `/start` | Welcome message |
| `/search` | Trigger manual search of all queries |
| `/add_query <url>` | Add a Vinted search URL |
| `/remove_query <number>` | Remove a query |
| `/remove_query all` | Remove all queries |
| `/queries` | List all active queries |
| `/hello` | Check if bot is responding |
| `/add_country XX` | Add country to allowlist (ISO3166) |
| `/remove_country XX` | Remove country from allowlist |
| `/allowlist` | View current allowlist |

---

## Configuration

All settings can be managed from the web UI at `/config`:

- **Telegram Bot** — Token, Chat ID, auto-start toggle, test button
- **RSS Feed** — Enable/disable, port, max items
- **System** — Items per query, refresh delay, new item threshold, show old articles, banwords
- **Proxies** — Proxy list, proxy list URL, check before use
- **Advanced** — Notification message template, user agents, default headers
- **Account Security** — Change admin password

---

## Tech Stack

- **Backend:** Python, Flask, SQLite
- **Frontend:** Bootstrap 5, Bootstrap Icons
- **Vinted API:** pyVintedVN
- **Telegram:** python-telegram-bot
- **Deployment:** Docker, Docker Compose

---

## License

[GNU AGPL v3](app/LICENSE)

---

## Acknowledgements

- Original project: [Fuyucch1/Vinted-Notifications](https://github.com/Fuyucch1/Vinted-Notifications)
- pyVinted library: [@herissondev](https://github.com/herissondev)
