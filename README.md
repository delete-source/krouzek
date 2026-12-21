# Python kroužek

Webová učebnice Pythonu pro děti od 10 do 15 let. Žáci v prohlížeči čtou výklad, píšou kód a ověřují úkoly. Učitel během lekce odemyká sekce, spouští kvízy a vede docházku.

Běží na [krouzek.deletesource.cz](https://krouzek.deletesource.cz).

## Funkce

- **Sekce s výkladem a úkoly**: krátké pojmy s ukázkami, úkoly ve čtyřech úrovních a automatická kontrola řešení.
- **Playground**:
  - Python přímo v prohlížeči přes [Skulpt](https://skulpt.org), bez instalace;
  - zvýraznění syntaxe, našeptávač a české vysvětlení chyb.
- **Účty žáků**:
  - přezdívka a PIN nebo heslo, nový účet jen s kódem třídy;
  - splněné úkoly a kód se ukládají na server.
- **Opakování**:
  - kvíz na čas pro celou třídu;
  - projekce na plátno a ovládání učitelem;
  - výsledky se ukládají.
- **Žebříček**: odznaky a body za kvízy a aktivitu.
- **Docházka**:
  - jen pro učitele;
  - návrhy přítomnosti podle přihlášení žáků;
  - osobní údaje se žákům nikdy neposílají.
- **Režim učitele**: odemykání sekcí naživo (SSE), poznámky k lekci, správa účtů.

## Technologie

- Server: Python 3.10+, pouze standardní knihovna (`http.server`, JSON soubory, PBKDF2, HMAC tokeny).
- Klient: [Svelte 5](https://svelte.dev) a [Vite](https://vite.dev), build do `web/dist/`. Lint přes Prettier a svelte-check.
- Provoz: nginx jako reverse proxy, systemd.

## Spuštění lokálně

Potřebuješ Python 3.10+ a Node.js 20.19+.

```bash
python3 server/app.py --dev --port 8765
```

```bash
cd web && npm install && npm run dev
```

Vývojový web běží na http://localhost:5173 a změny se projeví hned, `/api` jde na server na portu 8765. Po `npm run build` servíruje hotový web i sám server na http://localhost:8765. Data se ukládají do `server/.data/`. Heslo učitele a kód třídy nastavíš takto:

```bash
python3 server/app.py --dev set-password
python3 server/app.py --dev set-class-code
```

## Testy a lint

```bash
cd server && python3 -m unittest test_app
```

```bash
cd web && npm run lint
```

Testy ověřují API, účty, kvízy, docházku a to, že každé vzorové řešení projde kontrolou svého úkolu.

## Nasazení

| Soubor | Cíl |
|---|---|
| `server/app.py`, `server/content.json` | `/opt/krouzek/` |
| obsah `web/dist/` po `npm run build` | `/var/www/krouzek/` |
| `server/krouzek.service`, `server/krouzek-backup.service`, `server/krouzek-backup.timer` | `/etc/systemd/system/` |
| `server/nginx-krouzek.conf` | `/etc/nginx/sites-available/krouzek` |

Data aplikace leží v `/var/lib/krouzek` (systemd `StateDirectory`). Heslo učitele a kód třídy se nastavují na serveru:

```bash
sudo -u krouzek STATE_DIRECTORY=/var/lib/krouzek python3 /opt/krouzek/app.py set-password
sudo -u krouzek STATE_DIRECTORY=/var/lib/krouzek python3 /opt/krouzek/app.py set-class-code
```

## Záloha

Časovač `krouzek-backup.timer` každý čtvrtek ve 21:00 zabalí `/var/lib/krouzek` do `/var/backups/krouzek/krouzek-RRRR-MM-DD.tar.gz`. Zálohy jsou čitelné jen pro root a drží se 8 týdnů.

```bash
sudo systemctl enable --now krouzek-backup.timer
```

Obnova: zastavit službu, rozbalit archiv do `/var/lib` a službu znovu spustit.

## Struktura

```
server/    API, obsah kurzu (content.json), testy, konfigurace systemd a nginx
web/       klient ve Svelte (src/components, src/lib, src/styles)
programy/  ukázkové programy k lekcím
```
