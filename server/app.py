#!/usr/bin/env python3
"""Python kroužek – malý server pro odemykání sekcí naživo.

Jen standardní knihovna. Běží za nginx na 127.0.0.1, nginx posílá /api/ sem.

  python3 app.py                 # produkce (data v $STATE_DIRECTORY nebo /var/lib/krouzek)
  python3 app.py --dev           # lokálně: servíruje i ../web/dist (npm run build) a data dává do ./.data
  python3 app.py set-password    # nastaví heslo učitele (zeptá se v terminálu)
  python3 app.py set-class-code  # nastaví kód třídy pro zakládání účtů žáků
"""

import argparse
import base64
import getpass
import hashlib
import hmac
import json
import mimetypes
import os
import re
import secrets
import sys
import threading
import time
from datetime import date, datetime
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
COOKIE = "krouzek_admin"
TOKEN_TTL = 12 * 3600
PBKDF2_ITERATIONS = 600_000
MAX_BODY = 4096
CODE_MAX = 20_000                      # znaků kódu jednoho úkolu
PROGRESS_BODY = 4 * CODE_MAX + 1024    # JSON s diakritikou v \u escapech
MAX_STREAMS = 300
HEARTBEAT = 25
LOGIN_WINDOW = 600
LOGIN_MAX_FAILS = 30  # škola je za jednou IP; hádání brzdí PBKDF2 a limit v nginx
QUIZ_MAX_PLAYERS = 80
NAME_MAX = 20
ANSWER_GRACE = 0.5  # s tolerance na zpoždění sítě po konci času
STUDENT_COOKIE = "krouzek_zak"
STUDENT_TTL = 90 * 24 * 3600
PIN_ITERATIONS = 10_000  # 4místný PIN má 10 000 možností, silný hash by ho neochránil
BACKOFF_MAX = 60
NOTE_MAX = 80
MEDALS = ["gold", "silver", "bronze"]
BADGE_WEIGHTS = {"gold": 4, "silver": 3, "bronze": 2, "done": 1, "aktivita": 2}
TZ = ZoneInfo("Europe/Prague")
# Čtvrtky kroužku 2026/27 bez Vánoc; učitel je může v docházce přidat nebo smazat.
LESSONS = ["2026-12-03", "2026-12-10", "2026-12-17", "2027-01-07", "2027-01-14",
           "2027-01-21", "2027-01-28", "2027-02-04", "2027-02-11", "2027-02-18"]
MARKS = ("p", "o", "n")   # přítomen, omluven, chybí


# ---------- úložiště ----------

def write_json_atomic(path: Path, data) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)


def hash_password(password: str, salt: bytes | None = None, iterations: int = PBKDF2_ITERATIONS) -> dict:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, iterations)
    return {"salt": salt.hex(), "hash": digest.hex(), "iterations": iterations}


def secret_iterations(secret) -> int:
    """Žák si volí PIN (4 číslice) nebo heslo (aspoň 8 znaků)."""
    if isinstance(secret, str) and re.fullmatch(r"\d{4}", secret):
        return PIN_ITERATIONS
    if isinstance(secret, str) and len(secret) >= 8:
        return PBKDF2_ITERATIONS
    raise ValueError("PIN musí mít 4 číslice, heslo aspoň 8 znaků.")


def read_json_file(path: Path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


class TooSoon(ValueError):
    """Po špatném pokusu je potřeba chvíli počkat (účet se nikdy nezamyká)."""


def check_password(password: str, record: dict) -> bool:
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode(), bytes.fromhex(record["salt"]), int(record["iterations"])
    )
    return hmac.compare_digest(digest.hex(), record["hash"])


class Store:
    """Obsah, stav odemčení a verze. Změny probouzejí čekající SSE spojení."""

    def __init__(self, content_path: Path, data_dir: Path):
        self.data_dir = data_dir
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.content = json.loads(content_path.read_text(encoding="utf-8"))
        self.topic_ids = [t["id"] for t in self.content["topics"]]
        self.state_path = data_dir / "state.json"
        self.admin_path = data_dir / "admin.json"
        self.cond = threading.Condition()
        self.state = self._load_state()
        self.secret = self._load_secret()
        self.results_path = data_dir / "results.json"
        self.results = read_json_file(self.results_path, {})
        self.accounts_path = data_dir / "accounts.json"
        self.accounts: dict[str, dict] = read_json_file(self.accounts_path, {})  # přezdívka.casefold() -> účet
        self.badges_path = data_dir / "badges.json"
        self.badges: list[dict] = read_json_file(self.badges_path, [])          # ruční odznaky od učitele
        self.backoff: dict[str, tuple[int, float]] = {}
        self.class_path = data_dir / "class.json"
        self.progress_dir = data_dir / "progress"
        self.task_ids = {x["id"] for t in self.content["topics"] for x in t.get("tasks", [])}
        self.quizzes = {q["id"]: (t["id"], q) for t in self.content["topics"] for q in t.get("quizzes", [])}
        self.games: dict[str, "Game"] = {}
        self.quiz_rev = 0
        self.attendance_path = data_dir / "attendance.json"   # skutečná jména a údaje: jen pro učitele
        self.attendance = read_json_file(self.attendance_path, None) or {
            "dates": list(LESSONS), "students": [], "marks": {}, "seen": {}}

    def _load_state(self) -> dict:
        if self.state_path.exists():
            state = json.loads(self.state_path.read_text(encoding="utf-8"))
            state["unlocked"] = [t for t in state.get("unlocked", []) if t in self.topic_ids]
            state.setdefault("version", 1)
            return state
        state = {
            "unlocked": [t["id"] for t in self.content["topics"] if t.get("default_unlocked")],
            "version": 1,
        }
        write_json_atomic(self.state_path, state)
        return state

    def _load_secret(self) -> bytes:
        path = self.data_dir / "secret.key"
        if not path.exists():
            path.write_bytes(secrets.token_bytes(32))
            os.chmod(path, 0o600)
        return path.read_bytes()

    def revs(self) -> tuple[int, int]:
        with self.cond:
            return self.state["version"], self.quiz_rev

    def _bump(self, persist: bool = False) -> None:
        """Volat se zámkem. persist=True změní i verzi obsahu (seznam kvízů, vítěz)."""
        if persist:
            self.state["version"] += 1
            write_json_atomic(self.state_path, self.state)
        self.quiz_rev += 1
        self.cond.notify_all()

    def topics(self, admin: bool) -> dict:
        with self.cond:
            unlocked = set(self.state["unlocked"])
            version = self.state["version"]
        out = []
        for t in self.content["topics"]:
            is_open = t["id"] in unlocked
            item = {"id": t["id"], "title": t["title"], "summary": t.get("summary", ""), "unlocked": is_open, "quiz": "quizzes" in t}
            if is_open or admin:
                item["atoms"] = t.get("atoms", [])
                item["combos"] = t.get("combos", [])
                # Řešení úkolů a poznámky k výkladu vidí jen učitel.
                item["tasks"] = [
                    task if admin else {k: v for k, v in task.items() if k != "solution"}
                    for task in t.get("tasks", [])
                ]
                if admin and "notes" in t:
                    item["notes"] = t["notes"]
                if "quizzes" in t:
                    item["quizzes"] = [self._quiz_card(q) for q in t["quizzes"]]
            out.append(item)
        return {"version": version, "admin": admin, "topics": out}

    def set_unlocked(self, topic_id: str, unlocked: bool) -> int:
        if topic_id not in self.topic_ids:
            raise KeyError(topic_id)
        with self.cond:
            current = set(self.state["unlocked"])
            if (topic_id in current) != unlocked:
                current.add(topic_id) if unlocked else current.discard(topic_id)
                self.state["unlocked"] = [t for t in self.topic_ids if t in current]
                if not unlocked:
                    # Zamčené opakování: rozehrané hry končí bez zápisu výsledků.
                    for qid in [q for q, (tid, _) in self.quizzes.items() if tid == topic_id]:
                        self._stop_game(qid)
                self._bump(persist=True)
            return self.state["version"]

    def wait_for_change(self, seen: tuple[int, int], timeout: float) -> tuple[int, int]:
        with self.cond:
            self.cond.wait_for(lambda: (self.state["version"], self.quiz_rev) != seen, timeout=timeout)
            return self.state["version"], self.quiz_rev

    # --- účty žáků ---

    def _account_by_id(self, account_id: str) -> tuple[str, dict] | tuple[None, None]:
        return next(((k, a) for k, a in self.accounts.items() if a["id"] == account_id), (None, None))

    def _require_account(self, account_id: str) -> None:
        """Volat se zámkem. Účet smazaný během požadavku se už nesmí nikam zapsat."""
        if self._account_by_id(account_id)[1] is None:
            raise ValueError("Účet už neexistuje.")

    def set_class_code(self, code: str) -> None:
        write_json_atomic(self.class_path, hash_password(code))

    def register(self, nick, secret, code) -> str:
        class_record = read_json_file(self.class_path, None)
        if class_record is None:
            raise ValueError("Registrace zatím není zapnutá, řekni učiteli.")
        if not isinstance(code, str) or not check_password(code.strip(), class_record):
            raise ValueError("Kód třídy nesedí. Zeptej se učitele.")
        nick = clean_name(nick)
        if len(nick) < 3:
            raise ValueError("Přezdívka musí mít aspoň 3 znaky.")
        record = hash_password(secret, iterations=secret_iterations(secret))  # mimo zámek, je pomalé
        with self.cond:
            key = nick.casefold()
            if key in self.accounts:
                raise ValueError("Tahle přezdívka už existuje. Zvol jinou, nebo se přihlas.")
            self.accounts[key] = {"id": secrets.token_urlsafe(9), "nick": nick, "secret": record,
                                  "created": time.strftime("%Y-%m-%d %H:%M")}
            write_json_atomic(self.accounts_path, self.accounts)
            self._bump(persist=True)
            return self.student_token(self.accounts[key]["id"])

    def login(self, nick, secret) -> str:
        key = re.sub(r"\s+", " ", nick).strip().casefold() if isinstance(nick, str) else ""   # jako clean_name při registraci
        now = time.time()
        with self.cond:
            fails, until = self.backoff.get(key, (0, 0.0))
            if now < until:
                raise TooSoon(f"Moc pokusů. Zkus to za {int(until - now) + 1} s.")
            # Pokus se započítá už před pomalým ověřením, jinak by se souběžné pokusy zpomalení vyhnuly.
            if len(self.backoff) > 5000:  # neomezený růst při zkoušení náhodných přezdívek
                self.backoff = {k: v for k, v in self.backoff.items() if v[1] > now}
            self.backoff[key] = (fails + 1, now + min(BACKOFF_MAX, 2 ** fails))
            account = self.accounts.get(key)
            record = account and account["secret"]
        if record is None or not isinstance(secret, str) or not check_password(secret, record):
            raise ValueError("Špatná přezdívka, PIN nebo heslo.")
        with self.cond:
            # Učitel mohl během ověřování účet smazat nebo změnit PIN: starý PIN už neplatí.
            if self.accounts.get(key) is not account or account["secret"] is not record:
                raise ValueError("Špatná přezdívka, PIN nebo heslo.")
            self.backoff.pop(key, None)
            return self.student_token(account["id"])

    def _student_key(self, account_id: str) -> bytes | None:
        # Klíč závisí na hashi PINu/hesla: nový PIN odhlásí všechna zařízení.
        _, account = self._account_by_id(account_id)
        return self.secret + account["secret"]["hash"].encode() if account else None

    def student_token(self, account_id: str, now: float | None = None) -> str:
        exp = str(int((now or time.time()) + STUDENT_TTL))
        payload = f"{account_id}.{exp}"
        return f"{payload}.{hmac.new(self._student_key(account_id), payload.encode(), hashlib.sha256).hexdigest()}"

    def student_from_token(self, token: str, now: float | None = None) -> dict | None:
        try:
            account_id, exp, sig = token.split(".")
            with self.cond:
                key = self._student_key(account_id)
                _, account = self._account_by_id(account_id)
            if key is None or int(exp) <= (now or time.time()):
                return None
            good = hmac.new(key, f"{account_id}.{exp}".encode(), hashlib.sha256).hexdigest()
            return {"id": account["id"], "nick": account["nick"]} if hmac.compare_digest(sig, good) else None
        except (ValueError, AttributeError):
            return None

    def account_admin(self, action: str, nick, data: dict) -> None:
        key = nick.casefold() if isinstance(nick, str) else ""
        record = hash_password(data.get("secret"), iterations=secret_iterations(data.get("secret"))) if action == "reset" else None
        with self.cond:
            account = self.accounts.get(key)
            if account is None:
                raise KeyError(nick)
            if action == "award":
                note = data.get("note")
                note = re.sub(r"\s+", " ", "".join(c for c in note if c.isprintable())).strip() if isinstance(note, str) else ""
                if not note or len(note) > NOTE_MAX:
                    raise ValueError(f"Napiš krátce, za co odznak je (nejvýš {NOTE_MAX} znaků).")
                self.badges.append({"id": secrets.token_urlsafe(6), "account": account["id"], "kind": "aktivita",
                                    "note": note, "at": time.strftime("%Y-%m-%d %H:%M")})
            elif action == "unaward":
                before = len(self.badges)
                self.badges = [b for b in self.badges if not (b["id"] == data.get("badge") and b["account"] == account["id"])]
                if len(self.badges) == before:
                    raise ValueError("Takový odznak tenhle žák nemá.")
            elif action == "reset":
                account["secret"] = record
                self.backoff.pop(key, None)
            elif action == "delete":
                del self.accounts[key]
                for s in self.attendance["students"]:
                    if s["account"] == account["id"]:
                        s["account"] = None
                write_json_atomic(self.attendance_path, self.attendance)
                self._progress_path(account["id"]).unlink(missing_ok=True)
                self.badges = [b for b in self.badges if b["account"] != account["id"]]
                # Záznam ve výsledcích zůstává, aby se ostatním neposunula místa. Rozehraná hra se teprve zapíše.
                saved = [p for runs in self.results.values() for run in runs for p in run["players"] if p.get("account") == account["id"]]
                playing = [p for g in self.games.values() for p in g.players.values() if p["account"] == account["id"]]
                for p in saved + playing:
                    p.update(name="smazaný účet", account=None)
                if saved:
                    write_json_atomic(self.results_path, self.results)
            else:
                raise ValueError("Neznámá akce.")
            write_json_atomic(self.accounts_path, self.accounts)
            write_json_atomic(self.badges_path, self.badges)
            self._bump(persist=True)

    # --- postup žáka ---

    def _progress_path(self, account_id: str) -> Path:
        return self.progress_dir / f"{account_id}.json"   # id z token_urlsafe: bezpečné jméno souboru

    def progress(self, account_id: str) -> dict:
        with self.cond:
            return read_json_file(self._progress_path(account_id), {"done": [], "code": {}})

    def save_progress(self, account_id: str, task, done, code) -> None:
        if task not in self.task_ids:
            raise KeyError(task)
        if not (done is None or isinstance(done, bool)) or not (code is None or isinstance(code, str)):
            raise ValueError("Neplatná data.")
        if code is not None and len(code) > CODE_MAX:
            raise ValueError(f"Kód je moc dlouhý (nejvýš {CODE_MAX} znaků).")
        with self.cond:
            self._require_account(account_id)
            path = self._progress_path(account_id)
            data = read_json_file(path, {"done": [], "code": {}})
            if done is not None:
                data["done"] = [t for t in data["done"] if t != task] + ([task] if done else [])
            if code is not None:
                data["code"][task] = code
            self.progress_dir.mkdir(exist_ok=True)
            write_json_atomic(path, data)

    # --- docházka ---

    def seen(self, account_id: str) -> None:
        """Žák byl dnes na webu: z toho vzniká návrh „přítomen“, zapíše ho až učitel."""
        day = datetime.now(TZ).date().isoformat()
        with self.cond:
            if day not in self.attendance["dates"]:
                return
            ids = self.attendance["seen"].setdefault(day, [])
            if account_id not in ids:
                ids.append(account_id)
                write_json_atomic(self.attendance_path, self.attendance)

    def _suggest(self, day: str) -> list[str]:
        seen, marks = set(self.attendance["seen"].get(day, [])), self.attendance["marks"].get(day, {})
        return [s["id"] for s in self.attendance["students"] if s["account"] in seen and s["id"] not in marks]

    def attendance_view(self) -> dict:
        with self.cond:
            nicks = {a["id"]: a["nick"] for a in self.accounts.values()}
            att = self.attendance
            linked = {s["account"] for s in att["students"]}
            return {"dates": att["dates"], "marks": att["marks"],
                    "students": [{**{k: s[k] for k in ("id", "name", "email", "born")}, "nick": nicks.get(s["account"])}
                                 for s in att["students"]],
                    "suggest": {d: self._suggest(d) for d in att["dates"]},
                    "accounts": sorted((n for i, n in nicks.items() if i not in linked), key=str.casefold),
                    "today": datetime.now(TZ).date().isoformat()}

    def attendance_admin(self, action: str, data: dict) -> None:
        with self.cond:
            att = self.attendance
            student = next((s for s in att["students"] if s["id"] == data.get("id")), None)
            if action == "add_student":
                att["students"].append({"id": secrets.token_urlsafe(6), **person_fields(data), "account": None})
            elif action in ("add_date", "delete_date"):
                day = valid_date(data.get("date"))
                if action == "add_date":
                    if day in att["dates"]:
                        raise ValueError("Tenhle termín už v docházce je.")
                    att["dates"] = sorted(att["dates"] + [day])
                else:
                    if day not in att["dates"]:
                        raise KeyError(day)
                    att["dates"].remove(day)
                    att["marks"].pop(day, None)
                    att["seen"].pop(day, None)
            elif action == "confirm":
                day = data.get("date")
                if day not in att["dates"]:
                    raise KeyError(day)
                att["marks"].setdefault(day, {}).update({sid: "p" for sid in self._suggest(day)})
            elif student is None:
                raise KeyError(data.get("id"))
            elif action == "edit_student":
                student.update(person_fields(data))
            elif action == "delete_student":
                att["students"].remove(student)
                for day_marks in att["marks"].values():
                    day_marks.pop(student["id"], None)
            elif action == "mark":
                day, state = data.get("date"), data.get("state")
                if day not in att["dates"]:
                    raise KeyError(day)
                if state not in MARKS + (None,):
                    raise ValueError("Neznámý stav docházky.")
                day_marks = att["marks"].setdefault(day, {})
                if state:
                    day_marks[student["id"]] = state
                else:
                    day_marks.pop(student["id"], None)
            elif action == "link":
                account = self.accounts.get(data.get("nick", "").casefold() if isinstance(data.get("nick"), str) else "")
                if account is None:
                    raise ValueError("Takový účet neexistuje.")
                if any(s["account"] == account["id"] for s in att["students"]):
                    raise ValueError("Tenhle účet už patří jinému žákovi.")
                student["account"] = account["id"]
            elif action == "unlink":
                student["account"] = None
            else:
                raise ValueError("Neznámá akce.")
            write_json_atomic(self.attendance_path, att)

    def board(self) -> list[dict]:
        """Žebříček: odznaky z poslední hry každého kvízu + ruční odznaky, body = součet vah."""
        with self.cond:
            rows = {a["id"]: {"nick": a["nick"], "points": 0, "badges": [],
                              "tasks": len(self.task_ids.intersection(read_json_file(self._progress_path(a["id"]), {"done": []})["done"]))}
                    for a in self.accounts.values()}
            found = [dict(b, label=b["note"]) for b in self.badges]
            for qid, runs in self.results.items():
                if not runs or qid not in self.quizzes:
                    continue
                last, title = runs[-1], self.quizzes[qid][1]["title"]
                for place, p in enumerate(last["players"]):
                    if p.get("account"):
                        kind = MEDALS[place] if place < len(MEDALS) and p["score"] > 0 else "done"
                        found.append({"account": p["account"], "kind": kind, "label": title, "at": last["finished"]})
            for b in found:
                row = rows.get(b["account"])
                if row:
                    row["points"] += BADGE_WEIGHTS[b["kind"]]
                    row["badges"].append({k: b[k] for k in ("kind", "label", "at", "id") if k in b})

        def rank(row):
            count = [sum(b["kind"] == m for b in row["badges"]) for m in MEDALS]
            return (-row["points"], *(-c for c in count), row["nick"].casefold())

        return sorted(rows.values(), key=rank)

    def progress_overview(self) -> dict:
        """Postup pro učitele: kolik úkolů má kdo splněných v každé sekci. Kód žáků ven nejde."""
        sections = [(t["id"], t["title"], {x["id"] for x in t["tasks"]}) for t in self.content["topics"] if t.get("tasks")]
        with self.cond:
            rows = [{"nick": a["nick"],
                     "done": [len(ids.intersection(read_json_file(self._progress_path(a["id"]), {"done": []})["done"])) for _, _, ids in sections]}
                    for a in self.accounts.values()]
        return {"sections": [{"id": i, "title": t, "count": len(ids)} for i, t, ids in sections],
                "students": sorted(rows, key=lambda r: r["nick"].casefold())}

    # --- opakování (kvíz) ---

    def _quiz_card(self, q: dict) -> dict:
        runs = self.results.get(q["id"], [])
        last = runs[-1]["players"][0] if runs and runs[-1]["players"] else None
        game = self.games.get(q["id"])
        return {"id": q["id"], "title": q["title"], "summary": q.get("summary", ""),
                "count": len(q["questions"]), "winner": last and {k: last[k] for k in ("name", "score")}, "live": game.phase if game else None}

    def _quiz(self, qid: str) -> tuple[str, dict]:
        if qid not in self.quizzes:
            raise KeyError(qid)
        return self.quizzes[qid]

    def _stop_game(self, qid: str) -> None:
        game = self.games.pop(qid, None)
        if game and game.timer:
            game.timer.cancel()

    def quiz_admin(self, qid: str, action: str, name: str | None = None) -> None:
        topic_id, quiz = self._quiz(qid)
        with self.cond:
            game = self.games.get(qid)
            if action == "open":
                if topic_id not in self.state["unlocked"]:
                    raise ValueError("Nejdřív odemkni sekci žákům.")
                self._stop_game(qid)
                self.games[qid] = Game(quiz)
                return self._bump(persist=True)
            if action == "close":
                self._stop_game(qid)
                return self._bump(persist=True)
            if action == "clear":
                if game and game.phase != "podium":
                    raise ValueError("Nejdřív hru ukonči.")
                self.results.pop(qid, None)
                write_json_atomic(self.results_path, self.results)
                return self._bump(persist=True)
            if game is None:
                raise ValueError("Lobby není otevřené.")
            if action == "kick":
                game.players = {p: v for p, v in game.players.items() if v["name"] != name}
                if game.phase == "question" and game.all_answered():
                    self._reveal(game)
                return self._bump()
            if action == "start":
                if game.phase != "lobby":
                    raise ValueError("Hra už běží.")
                if not game.players:
                    raise ValueError("V lobby zatím nikdo není.")
                self._ask(qid, game, 0)
                return self._bump()
            if action == "next":
                if game.phase == "question":
                    self._reveal(game)
                elif game.phase == "reveal" and game.index + 1 < len(quiz["questions"]):
                    self._ask(qid, game, game.index + 1)
                elif game.phase == "reveal":
                    game.phase = "podium"
                    self.results.setdefault(qid, []).append({
                        "finished": time.strftime("%Y-%m-%d %H:%M"), "players": game.board(accounts=True)})
                    write_json_atomic(self.results_path, self.results)
                    return self._bump(persist=True)
                else:
                    raise ValueError("Teď není co posunout.")
                return self._bump()
            raise ValueError("Neznámá akce.")

    def _ask(self, qid: str, game: "Game", index: int) -> None:
        game.ask(index)
        limit = game.question()["time"]
        game.timer = threading.Timer(limit + ANSWER_GRACE, self._timeout, args=(qid, game, index))
        game.timer.daemon = True
        game.timer.start()

    def _timeout(self, qid: str, game: "Game", index: int) -> None:
        with self.cond:
            if self.games.get(qid) is game and game.phase == "question" and game.index == index:
                self._reveal(game)
                self._bump()

    def _reveal(self, game: "Game") -> None:
        if game.timer:
            game.timer.cancel()
        game.reveal()

    def quiz_join(self, qid: str, student: dict) -> None:
        topic_id, _ = self._quiz(qid)
        name = student["nick"]
        with self.cond:
            self._require_account(student["id"])
            game = self.games.get(qid)
            if topic_id not in self.state["unlocked"] or game is None:
                raise ValueError("Učitel zatím lobby neotevřel.")
            # Hráč = účet. Stejný účet z jiného PC nebo po obnovení stránky má svoje místo dál.
            if student["id"] in game.players:
                return
            if game.phase != "lobby":
                raise ValueError("Hra už začala. Počkej na další.")
            if len(game.players) >= QUIZ_MAX_PLAYERS:
                raise ValueError("Lobby je plné.")
            game.players[student["id"]] = {"name": name, "account": student["id"], "score": 0, "answer": None, "gain": 0, "at": 0.0}
            self._bump()

    def quiz_answer(self, qid: str, account_id: str, choice: int) -> None:
        self._quiz(qid)
        with self.cond:
            game = self.games.get(qid)
            player = game and game.players.get(account_id)
            if not player:
                raise ValueError("Nejsi ve hře.")
            if game.phase != "question" or time.time() > game.deadline + ANSWER_GRACE:
                raise ValueError("Čas na odpověď vypršel.")
            if player["answer"] is not None:
                raise ValueError("Odpověď už máš.")
            if not 0 <= choice < len(game.question()["options"]):
                raise ValueError("Neplatná odpověď.")
            player["answer"], player["at"] = choice, time.time()
            if game.all_answered():
                self._reveal(game)
            self._bump()

    def quiz_state(self, qid: str, account_id: str | None, admin: bool) -> dict:
        topic_id, quiz = self._quiz(qid)
        with self.cond:
            if not admin and topic_id not in self.state["unlocked"]:
                return {"phase": "locked"}
            game = self.games.get(qid)
            if game is None:
                return {"phase": "closed", "title": quiz["title"], "summary": quiz.get("summary", "")}
            return game.view(account_id, admin)


    # --- učitel ---

    def admin_record(self) -> dict | None:
        if not self.admin_path.exists():
            return None
        return json.loads(self.admin_path.read_text(encoding="utf-8"))

    def set_password(self, password: str) -> None:
        write_json_atomic(self.admin_path, hash_password(password))

    def _sign_key(self) -> bytes | None:
        # Klíč závisí i na hashi hesla: `set-password` tím odhlásí všechna zařízení.
        record = self.admin_record()
        return self.secret + record["hash"].encode() if record else None

    def make_token(self, now: float | None = None) -> str:
        exp = str(int((now or time.time()) + TOKEN_TTL))
        sig = hmac.new(self._sign_key() or b"", exp.encode(), hashlib.sha256).hexdigest()
        return f"{exp}.{sig}"

    def token_valid(self, token: str, now: float | None = None) -> bool:
        key = self._sign_key()
        if key is None:
            return False
        try:
            exp, sig = token.split(".", 1)
            good = hmac.new(key, exp.encode(), hashlib.sha256).hexdigest()
            return hmac.compare_digest(sig, good) and int(exp) > (now or time.time())
        except (ValueError, AttributeError):
            return False


def clean_name(name) -> str:
    if not isinstance(name, str):
        raise ValueError("Napiš jméno.")
    name = re.sub(r"\s+", " ", "".join(c for c in name if c.isprintable())).strip()
    if not name:
        raise ValueError("Napiš jméno.")
    if len(name) > NAME_MAX:
        raise ValueError(f"Jméno může mít nejvýš {NAME_MAX} znaků.")
    return name


def valid_date(value) -> str:
    try:
        return date.fromisoformat(value).isoformat()
    except (TypeError, ValueError):
        raise ValueError("Neplatné datum.") from None


def person_fields(data: dict) -> dict:
    """Údaje žáka od učitele. E-mail a datum narození se žákům nikdy neposílají."""
    name, email, born = data.get("name"), data.get("email") or "", data.get("born") or ""
    if not all(isinstance(x, str) for x in (name, email, born)):
        raise ValueError("Neplatná data.")
    name = re.sub(r"\s+", " ", "".join(c for c in name if c.isprintable())).strip()
    if not 2 <= len(name) <= 60:
        raise ValueError("Jméno musí mít 2 až 60 znaků.")
    email = email.strip()
    if email and (len(email) > 100 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email)):
        raise ValueError("E-mail rodiče nevypadá správně.")
    if born:
        born = valid_date(born)
        if not "1990-01-01" < born < datetime.now(TZ).date().isoformat():
            raise ValueError("Datum narození nevypadá správně.")
    return {"name": name, "email": email, "born": born}


class Game:
    """Jedna rozehraná hra. Všechny metody volá Store se zámkem."""

    def __init__(self, quiz: dict):
        self.quiz = quiz
        self.phase = "lobby"   # lobby → question ⇄ reveal → podium
        self.index = -1
        self.deadline = 0.0
        self.timer: threading.Timer | None = None
        self.players: dict[str, dict] = {}

    def question(self) -> dict:
        return self.quiz["questions"][self.index]

    def all_answered(self) -> bool:
        return all(p["answer"] is not None for p in self.players.values())

    def ask(self, index: int) -> None:
        self.phase, self.index = "question", index
        self.deadline = time.time() + self.question()["time"]
        for p in self.players.values():
            p["answer"], p["gain"] = None, 0

    def reveal(self) -> None:
        q = self.question()
        for p in self.players.values():
            if p["answer"] == q["answer"]:
                # Správně 500 až 1000 bodů: čím rychleji, tím víc.
                left = max(0.0, min(1.0, (self.deadline - p["at"]) / q["time"]))
                p["gain"] = round(500 + 500 * left)
                p["score"] += p["gain"]
        self.phase = "reveal"

    def board(self, accounts: bool = False) -> list[dict]:
        ranked = sorted(self.players.values(), key=lambda p: (-p["score"], p["name"].casefold()))
        return [{"name": p["name"], "score": p["score"], "gain": p["gain"]} | ({"account": p["account"]} if accounts else {})
                for p in ranked]

    def view(self, account_id: str | None, admin: bool) -> dict:
        q = self.question() if self.index >= 0 else None
        out = {"phase": self.phase, "title": self.quiz["title"], "index": self.index,
               "total": len(self.quiz["questions"]), "players": len(self.players),
               "answered": sum(p["answer"] is not None for p in self.players.values())}
        if self.phase == "lobby":
            out["names"] = [p["name"] for p in self.players.values()]
        if q and self.phase in ("question", "reveal"):
            out["question"] = {k: q[k] for k in ("q", "options", "time") if k in q} | ({"code": q["code"]} if "code" in q else {})
            out["remaining"] = max(0.0, round(self.deadline - time.time(), 2))
        if q and (self.phase == "reveal" or admin and self.phase == "question"):
            out["answer"] = q["answer"]
        if self.phase == "reveal":
            out["counts"] = [sum(p["answer"] == i for p in self.players.values()) for i in range(len(q["options"]))]
        if self.phase in ("reveal", "podium"):
            out["board"] = self.board()
        me = self.players.get(account_id or "")
        if me:
            out["me"] = {"name": me["name"], "score": me["score"], "answer": me["answer"],
                         "rank": next(i for i, p in enumerate(self.board(), 1) if p["name"] == me["name"])}
            if self.phase == "reveal":
                out["me"]["gain"] = me["gain"]
                out["me"]["correct"] = me["answer"] == q["answer"]
        return out


class LoginLimiter:
    def __init__(self):
        self.fails: dict[str, list[float]] = {}
        self.lock = threading.Lock()

    def blocked(self, ip: str) -> bool:
        now = time.time()
        with self.lock:
            recent = [t for t in self.fails.get(ip, []) if now - t < LOGIN_WINDOW]
            self.fails[ip] = recent
            return len(recent) >= LOGIN_MAX_FAILS

    def fail(self, ip: str) -> None:
        with self.lock:
            self.fails.setdefault(ip, []).append(time.time())

    def reset(self, ip: str) -> None:
        with self.lock:
            self.fails.pop(ip, None)


# ---------- HTTP ----------

def make_handler(store: Store, origins: set[str], dev: bool, web_dir: Path | None):
    limiter = LoginLimiter()
    streams = threading.BoundedSemaphore(MAX_STREAMS)

    class Handler(BaseHTTPRequestHandler):
        server_version = "krouzek"
        sys_version = ""
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt, *args):
            if dev:
                super().log_message(fmt, *args)

        # --- pomocníci ---
        def client_ip(self) -> str:
            # Za nginx je spojení vždy z 127.0.0.1, skutečnou IP posílá X-Real-IP.
            if self.client_address[0] in ("127.0.0.1", "::1"):
                return self.headers.get("X-Real-IP", self.client_address[0])
            return self.client_address[0]

        def is_admin(self) -> bool:
            cookie = SimpleCookie(self.headers.get("Cookie", ""))
            return COOKIE in cookie and store.token_valid(cookie[COOKIE].value)

        def send_json(self, status: int, data, cookie: str | None = None) -> None:
            body = json.dumps(data, ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            if cookie:
                self.send_header("Set-Cookie", cookie)
            if status >= 400:
                self.send_header("Connection", "close")   # nepřečtené tělo by se jinak bralo jako další požadavek
            self.end_headers()
            self.wfile.write(body)

        def error(self, status: int, message: str) -> None:
            self.send_json(status, {"error": message})

        def student(self) -> dict | None:
            cookie = SimpleCookie(self.headers.get("Cookie", ""))
            return store.student_from_token(cookie[STUDENT_COOKIE].value) if STUDENT_COOKIE in cookie else None

        def cookie_header(self, value: str, max_age: int, name: str = COOKIE) -> str:
            parts = [f"{name}={value}", "Path=/api", "HttpOnly", "SameSite=Strict", f"Max-Age={max_age}"]
            if not dev:
                parts.append("Secure")
            return "; ".join(parts)

        def read_json(self, limit: int = MAX_BODY):
            if self.headers.get("Origin") not in origins:
                self.error(HTTPStatus.FORBIDDEN, "Neplatný původ požadavku.")
                return None
            if not self.headers.get("Content-Type", "").startswith("application/json"):
                self.error(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "Očekávám JSON.")
                return None
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                length = -1
            if not 0 < length <= limit:
                self.error(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "Neplatná délka požadavku.")
                return None
            try:
                data = json.loads(self.rfile.read(length))
            except (json.JSONDecodeError, UnicodeDecodeError):
                self.error(HTTPStatus.BAD_REQUEST, "Neplatný JSON.")
                return None
            if not isinstance(data, dict):
                self.error(HTTPStatus.BAD_REQUEST, "Neplatný JSON.")
                return None
            return data

        # --- GET ---
        def do_GET(self):
            path = self.path.split("?", 1)[0]
            if path == "/api/account/me":
                student = self.student()
                return self.send_json(HTTPStatus.OK, {"nick": student["nick"]}
                                      if student else {"nick": None})
            if path == "/api/admin/me":
                return self.send_json(HTTPStatus.OK, {"admin": self.is_admin(), "configured": store.admin_record() is not None})
            if path in ("/api/events", "/api/topics", "/api/board", "/api/quiz", "/api/progress"):
                student = self.student()
                if student is None and not self.is_admin():
                    return self.error(HTTPStatus.UNAUTHORIZED, "Nejdřív se přihlas.")
            if path == "/api/events":
                return self.events()
            if path == "/api/topics":
                if student:
                    store.seen(student["id"])
                return self.send_json(HTTPStatus.OK, store.topics(self.is_admin()))
            if path == "/api/progress":
                return self.send_json(HTTPStatus.OK, store.progress(student["id"]) if student else {"done": [], "code": {}})
            if path == "/api/board":
                return self.send_json(HTTPStatus.OK, {"rows": store.board(), "weights": BADGE_WEIGHTS})
            if path == "/api/quiz":
                query = parse_qs(self.path.split("?", 1)[1] if "?" in self.path else "")
                try:
                    state = store.quiz_state(query.get("id", [""])[0], (student or {}).get("id"), self.is_admin())
                except KeyError:
                    return self.error(HTTPStatus.NOT_FOUND, "Takové opakování neexistuje.")
                return self.send_json(HTTPStatus.OK, state)
            if path == "/api/admin/attendance":
                if not self.is_admin():
                    return self.error(HTTPStatus.UNAUTHORIZED, "Nejsi přihlášený jako učitel.")
                return self.send_json(HTTPStatus.OK, store.attendance_view())
            if path == "/api/admin/progress":
                if not self.is_admin():
                    return self.error(HTTPStatus.UNAUTHORIZED, "Nejsi přihlášený jako učitel.")
                return self.send_json(HTTPStatus.OK, store.progress_overview())
            if dev and web_dir and not path.startswith("/api/"):
                return self.static(path)
            self.error(HTTPStatus.NOT_FOUND, "Nenalezeno.")

        def static(self, path: str) -> None:
            target = (web_dir / (path.lstrip("/") or "index.html")).resolve()
            if target.is_dir():
                target = target / "index.html"
            if web_dir.resolve() not in target.parents or not target.is_file():
                return self.error(HTTPStatus.NOT_FOUND, "Nenalezeno.")
            body = target.read_bytes()
            ctype = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
            if ctype.startswith("text/"):
                ctype += "; charset=utf-8"
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def events(self) -> None:
            if not streams.acquire(blocking=False):
                return self.error(HTTPStatus.SERVICE_UNAVAILABLE, "Příliš mnoho spojení.")
            try:
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Accel-Buffering", "no")
                self.send_header("Connection", "keep-alive")
                self.end_headers()
                seen = store.revs()
                self.wfile.write(f"retry: 3000\nevent: state\ndata: {json.dumps({'version': seen[0]})}\n\n".encode())
                self.wfile.flush()
                while True:
                    now = store.wait_for_change(seen, HEARTBEAT)
                    msg = ""
                    if now[0] != seen[0]:
                        msg += f"event: state\ndata: {json.dumps({'version': now[0]})}\n\n"
                    if now[1] != seen[1]:
                        msg += f"event: quiz\ndata: {json.dumps({'rev': now[1]})}\n\n"
                    seen = now
                    msg = msg or ": ping\n\n"
                    self.wfile.write(msg.encode())
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, TimeoutError):
                pass
            finally:
                streams.release()
                self.close_connection = True

        # --- POST ---
        def do_POST(self):
            path = self.path.split("?", 1)[0]
            if path == "/api/admin/login":
                return self.login()
            if path == "/api/admin/logout":
                if self.read_json() is None:
                    return
                return self.send_json(HTTPStatus.OK, {"admin": False}, cookie=self.cookie_header("", 0))
            if path == "/api/admin/topic":
                return self.toggle()
            if path in ("/api/admin/quiz", "/api/quiz/join", "/api/quiz/answer"):
                return self.quiz(path)
            if path.startswith("/api/account/") or path == "/api/admin/account":
                return self.account(path)
            if path == "/api/progress":
                return self.save_progress()
            if path == "/api/admin/attendance":
                return self.attendance()
            self.error(HTTPStatus.NOT_FOUND, "Nenalezeno.")

        def quiz(self, path: str) -> None:
            if path == "/api/admin/quiz" and not self.is_admin():
                return self.error(HTTPStatus.UNAUTHORIZED, "Nejsi přihlášený jako učitel.")
            data = self.read_json()
            if data is None:
                return
            qid = data.get("id")
            if not isinstance(qid, str):
                return self.error(HTTPStatus.BAD_REQUEST, "Chybí id.")
            student = self.student()
            if path != "/api/admin/quiz" and student is None:
                return self.error(HTTPStatus.UNAUTHORIZED, "Nejdřív se přihlas ke svému účtu.")
            try:
                if path == "/api/quiz/join":
                    store.quiz_join(qid, student)
                if path == "/api/quiz/answer":
                    choice = data.get("choice")
                    if not isinstance(choice, int) or isinstance(choice, bool):
                        return self.error(HTTPStatus.BAD_REQUEST, "Chybí odpověď.")
                    store.quiz_answer(qid, student["id"], choice)
                if path == "/api/admin/quiz":
                    action, name = data.get("action"), data.get("name")
                    if not isinstance(action, str) or not (name is None or isinstance(name, str)):
                        return self.error(HTTPStatus.BAD_REQUEST, "Chybí akce.")
                    store.quiz_admin(qid, action, name)
            except KeyError:
                return self.error(HTTPStatus.NOT_FOUND, "Takové opakování neexistuje.")
            except ValueError as e:
                return self.error(HTTPStatus.CONFLICT, str(e))
            self.send_json(HTTPStatus.OK, {"ok": True})

        def account(self, path: str) -> None:
            if path == "/api/admin/account" and not self.is_admin():
                return self.error(HTTPStatus.UNAUTHORIZED, "Nejsi přihlášený jako učitel.")
            data = self.read_json()
            if data is None:
                return
            try:
                if path == "/api/account/logout":
                    return self.send_json(HTTPStatus.OK, {"nick": None}, cookie=self.cookie_header("", 0, STUDENT_COOKIE))
                if path in ("/api/account/register", "/api/account/login"):
                    token = (store.register(data.get("nick"), data.get("secret"), data.get("code")) if path.endswith("register")
                             else store.login(data.get("nick"), data.get("secret")))
                    student = store.student_from_token(token)
                    return self.send_json(HTTPStatus.OK, {"nick": student["nick"]},
                                          cookie=self.cookie_header(token, STUDENT_TTL, STUDENT_COOKIE))
                if path == "/api/admin/account":
                    action = data.get("action")
                    if not isinstance(action, str):
                        return self.error(HTTPStatus.BAD_REQUEST, "Chybí akce.")
                    store.account_admin(action, data.get("nick"), data)
                    return self.send_json(HTTPStatus.OK, {"ok": True})
            except TooSoon as e:
                return self.error(HTTPStatus.TOO_MANY_REQUESTS, str(e))
            except KeyError:
                return self.error(HTTPStatus.NOT_FOUND, "Takový účet neexistuje.")
            except ValueError as e:
                return self.error(HTTPStatus.CONFLICT, str(e))
            self.error(HTTPStatus.NOT_FOUND, "Nenalezeno.")

        def attendance(self) -> None:
            if not self.is_admin():
                return self.error(HTTPStatus.UNAUTHORIZED, "Nejsi přihlášený jako učitel.")
            data = self.read_json()
            if data is None:
                return
            if not isinstance(data.get("action"), str):
                return self.error(HTTPStatus.BAD_REQUEST, "Chybí akce.")
            try:
                store.attendance_admin(data["action"], data)
            except KeyError:
                return self.error(HTTPStatus.NOT_FOUND, "Takový žák nebo termín v docházce není.")
            except ValueError as e:
                return self.error(HTTPStatus.CONFLICT, str(e))
            self.send_json(HTTPStatus.OK, store.attendance_view())

        def save_progress(self) -> None:
            data = self.read_json(PROGRESS_BODY)
            if data is None:
                return
            student = self.student()
            if student is None:
                return self.error(HTTPStatus.UNAUTHORIZED, "Nejdřív se přihlas ke svému účtu.")
            # Panely sdílí cookie: starý panel by jinak uložil kód jednoho žáka pod účet druhého.
            if data.get("nick", student["nick"]) != student["nick"]:
                return self.error(HTTPStatus.UNAUTHORIZED, "V jiném panelu se přihlásil někdo jiný.")
            try:
                store.save_progress(student["id"], data.get("task"), data.get("done"), data.get("code"))
            except KeyError:
                return self.error(HTTPStatus.NOT_FOUND, "Takový úkol neexistuje.")
            except ValueError as e:
                return self.error(HTTPStatus.BAD_REQUEST, str(e))
            self.send_json(HTTPStatus.OK, {"ok": True})

        def login(self) -> None:
            ip = self.client_ip()
            if limiter.blocked(ip):
                return self.error(HTTPStatus.TOO_MANY_REQUESTS, "Moc pokusů. Zkus to za pár minut.")
            data = self.read_json()
            if data is None:
                return
            record = store.admin_record()
            if record is None:
                return self.error(HTTPStatus.SERVICE_UNAVAILABLE, "Heslo učitele zatím není nastavené.")
            password = data.get("password")
            if not isinstance(password, str) or not check_password(password, record):
                limiter.fail(ip)
                return self.error(HTTPStatus.UNAUTHORIZED, "Špatné heslo.")
            limiter.reset(ip)
            self.send_json(HTTPStatus.OK, {"admin": True}, cookie=self.cookie_header(store.make_token(), TOKEN_TTL))

        def toggle(self) -> None:
            if not self.is_admin():
                return self.error(HTTPStatus.UNAUTHORIZED, "Nejsi přihlášený jako učitel.")
            data = self.read_json()
            if data is None:
                return
            topic, unlocked = data.get("id"), data.get("unlocked")
            if not isinstance(topic, str) or not isinstance(unlocked, bool):
                return self.error(HTTPStatus.BAD_REQUEST, "Chybí id nebo unlocked.")
            try:
                version = store.set_unlocked(topic, unlocked)
            except KeyError:
                return self.error(HTTPStatus.NOT_FOUND, "Taková sekce neexistuje.")
            self.send_json(HTTPStatus.OK, {"version": version})

    return Handler


class Server(ThreadingHTTPServer):
    request_queue_size = 128   # výchozích 5 nestačí, když se připojí celá třída naráz


def build_server(host: str, port: int, store: Store, origins: set[str], dev: bool, web_dir: Path | None):
    server = Server((host, port), make_handler(store, origins, dev, web_dir))
    server.daemon_threads = True
    return server


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Python kroužek – server")
    p.add_argument("command", nargs="?", choices=["serve", "set-password", "set-class-code"], default="serve")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=40140)
    p.add_argument("--dev", action="store_true", help="lokální vývoj: servíruje ../web/dist, data v ./.data")
    p.add_argument("--data-dir", type=Path)
    p.add_argument("--content", type=Path, default=HERE / "content.json")
    p.add_argument("--origin", action="append", default=[], help="povolený Origin pro POST (lze opakovat)")
    args = p.parse_args(argv)

    data_dir = args.data_dir or (HERE / ".data" if args.dev else Path(os.environ.get("STATE_DIRECTORY", "/var/lib/krouzek")))
    store = Store(args.content, data_dir)

    if args.command == "set-password":
        pw = getpass.getpass("Nové heslo učitele: ")
        if len(pw) < 8:
            print("Heslo musí mít aspoň 8 znaků.", file=sys.stderr)
            return 1
        if getpass.getpass("Znovu: ") != pw:
            print("Hesla se neshodují.", file=sys.stderr)
            return 1
        store.set_password(pw)
        print(f"Heslo uloženo do {store.admin_path}")
        return 0

    if args.command == "set-class-code":
        code = getpass.getpass("Kód třídy (žáci ho zadají při zakládání účtu): ").strip()
        if len(code) < 6:
            print("Kód musí mít aspoň 6 znaků.", file=sys.stderr)
            return 1
        store.set_class_code(code)
        print(f"Kód třídy uložen do {store.class_path}")
        return 0

    origins = set(args.origin) or {"https://krouzek.deletesource.cz"}
    if args.dev:
        origins |= {f"http://localhost:{args.port}", f"http://127.0.0.1:{args.port}"}
    web_dir = (HERE.parent / "web" / "dist") if args.dev else None
    server = build_server(args.host, args.port, store, origins, args.dev, web_dir)
    print(f"krouzek: http://{args.host}:{args.port} (data {data_dir})", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
