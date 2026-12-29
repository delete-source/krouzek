# Python kroužek

Dvanáctiletý programátor napíše svůj druhý program a dostane tohle:

```
TypeError: cannot concatenate 'str' and 'int' objects
```

V téhle učebnici k tomu dostane i vysvětlení:

> **Co to znamená:** Spojuješ text a číslo. Číslo převeď na text přes str(), nebo text na číslo přes int().

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/playground-dark.png">
  <img src="docs/playground-light.png" alt="Playground: podtržený řádek s chybou, výpis chyby z Pythonu a pod ním české vysvětlení">
</picture>

Anglická hláška zůstává, protože s ní se děti potkají i jinde. Web ji jen přeloží do řeči, které rozumí.

Učebnice je pro děti od 10 do 15 let a vznikla pro skutečný kroužek. Běží na [krouzek.deletesource.cz](https://krouzek.deletesource.cz), obsah se ukáže po přihlášení.

## Jak vypadá lekce

1. **Rozcvička.** Učitel pustí na plátno kvíz. Děti odpovídají ze svých počítačů a za rychlou správnou odpověď mají víc bodů.
2. **Nová látka.** Učitel odemkne sekci a ta se všem hned objeví, stránku nikdo neobnovuje.
3. **Psaní kódu.** Každý jde svým tempem od lehkých úkolů po úroveň Expert. Python běží přímo v prohlížeči, nic se neinstaluje.
4. **Ověření.** Web program spustí se zkušebními vstupy. Když neprojde, ukáže, co vypsal, ale správný výsledek neprozradí.
5. **Konec.** Rozdělaný kód zůstane u účtu a doma se dá pokračovat. Učitel potvrdí docházku, kterou web navrhl podle přihlášených.

Cesta vede od prvního `print` k vlastní hře: výstup, proměnné, operátory, podmínky, cykly, náhoda, seznamy, funkce, text, želva a projekt.

## Proč je to postavené takhle

| Rozhodnutí | Důvod |
|---|---|
| Server jen ze standardní knihovny Pythonu | Není co aktualizovat a kód si přečte každý, kdo umí Python. |
| JSON soubory místo databáze | Na jednu třídu stačí a záloha je jeden archiv. |
| [Skulpt](https://skulpt.org) místo Pythonu na serveru | Kód dětí se na serveru nikdy nespouští. Navíc umí kreslit želvou. |
| Přezdívka a PIN místo e-mailu | O dětech se sbírá co nejméně. Skutečná jména a kontakty vidí jen učitel v docházce. |
| Skulpt i písma z vlastního serveru | Funguje to i ve školní síti, která blokuje cizí služby. |
| Každé vzorové řešení se testuje | Úkol, který nejde splnit, se k dětem nedostane. |

Klient je ve [Svelte 5](https://svelte.dev) a sestavuje ho [Vite](https://vite.dev). Před serverem stojí nginx a o běh se stará systemd.

```
server/    API, obsah kurzu (content.json), testy, konfigurace nginx a systemd
web/       klient (src/components, src/lib, src/styles) a jeho testy
programy/  ukázkové programy k lekcím
```

## Spuštění

Potřebuješ Python 3.10+ a Node.js 20.19+. Nejdřív nastav heslo učitele a kód třídy, se kterým si žáci zakládají účty:

```bash
python3 server/app.py --dev set-password
python3 server/app.py --dev set-class-code
```

Pak spusť server a v druhém terminálu web:

```bash
python3 server/app.py --dev --port 8765
```

```bash
cd web && npm install && npm run dev
```

Web běží na http://localhost:5173 a data se ukládají do `server/.data/`. Po `npm run build` ho servíruje i sám server na http://localhost:8765.

## Testy

| Příkaz | Co hlídá |
|---|---|
| `cd server && python3 -m unittest test_app` | API, účty, kvízy, docházku a vzorová řešení |
| `cd web && npm test` | ukládání kódu, načtení postupu, varování v editoru |
| `cd web && npm run test:e2e` | celý kvíz s učitelem a třemi žáky v opravdovém prohlížeči |
| `cd web && npm run lint` | formátování a typy |

Prohlížeč pro třetí příkaz se jednou stáhne přes `npx playwright install --only-shell chromium`. Všechno se spouští i na GitHubu u každého pull requestu.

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

Časovač `krouzek-backup.timer` každý den ve 21:00 zabalí `/var/lib/krouzek` do `/var/backups/krouzek/krouzek-RRRR-MM-DD.tar.gz`. Zálohy jsou čitelné jen pro root a drží se 8 týdnů. Kopii pravidelně stahuj mimo server na šifrovaný disk, protože obsahuje osobní údaje.

```bash
sudo systemctl enable --now krouzek-backup.timer
```

Obnova: zastavit službu, rozbalit archiv do `/var/lib` a službu znovu spustit.

## Licence

Kód i obsah kurzu jsou pod licencí [MIT](LICENSE). Skulpt je pod licencí MIT, písma [Geist a Geist Mono](https://vercel.com/font) pod OFL 1.1. Úplné texty jsou po sestavení v `web/dist/license.md`.
