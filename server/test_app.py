import contextlib
import http.client
import io
import json
import random
import re
import tempfile
import threading
import time
import unittest
from unittest import mock
from pathlib import Path

import app

ORIGIN = "https://krouzek.deletesource.cz"


class ServerBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        content = {"topics": [
            {"id": "a", "title": "A", "default_unlocked": True, "atoms": [{"id": "a1"}], "combos": []},
            {"id": "b", "title": "B", "atoms": [{"id": "tajne"}], "combos": [{"id": "c1"}],
             "tasks": [{"id": "t1", "text": "ukol", "solution": "RESENI"}], "notes": {"points": ["POZNAMKA"]}},
        ]}
        cpath = Path(self.tmp.name) / "content.json"
        cpath.write_text(json.dumps(content))
        self.store = app.Store(cpath, Path(self.tmp.name) / "data")
        self.store.set_password("spravneheslo")
        self.store.set_class_code("kod-tridy")
        self.server = app.build_server("127.0.0.1", 0, self.store, {ORIGIN}, False, None)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.tmp.cleanup()

    def req(self, method, path, body=None, cookie=None, origin=ORIGIN):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        headers = {}
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        if origin:
            headers["Origin"] = origin
        if cookie:
            headers["Cookie"] = cookie
        c.request(method, path, body=data, headers=headers)
        r = c.getresponse()
        out = (r.status, json.loads(r.read() or b"null"), r.getheader("Set-Cookie"))
        c.close()
        return out

    def student(self, nick="Žák"):
        """Cookie přihlášeného žáka (účet založený rovnou ve Store)."""
        return f"{app.STUDENT_COOKIE}={self.store.register(nick, '1234', 'kod-tridy')}"

    def login(self):
        status, _, cookie = self.req("POST", "/api/admin/login", {"password": "spravneheslo"})
        self.assertEqual(status, 200)
        self.assertIn("HttpOnly", cookie)
        self.assertIn("Secure", cookie)
        return cookie.split(";", 1)[0]


class ServerTest(ServerBase):
    def test_accept_queue_fits_whole_class(self):
        self.assertEqual(self.server.request_queue_size, 128)

    def test_rejected_post_does_not_break_next_request(self):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        headers = {"Content-Type": "application/json", "Origin": ORIGIN}
        c.request("POST", "/api/admin/attendance", body=b'{"action": "mark"}', headers=headers)
        r = c.getresponse()
        r.read()
        self.assertEqual(r.status, 401)
        c.request("GET", "/api/account/me")
        self.assertEqual(c.getresponse().status, 200)
        c.close()

    def test_content_needs_login(self):
        for path in ("/api/topics", "/api/board", "/api/progress", "/api/events"):
            self.assertEqual(self.req("GET", path)[0], 401, path)
        self.assertEqual(self.req("GET", "/api/topics", cookie=self.login())[0], 200)

    def test_locked_content_hidden_from_students(self):
        status, data, _ = self.req("GET", "/api/topics", cookie=self.student())
        self.assertEqual(status, 200)
        b = next(t for t in data["topics"] if t["id"] == "b")
        self.assertFalse(b["unlocked"])
        self.assertNotIn("atoms", b)
        self.assertNotIn("tajne", json.dumps(data))
        a = next(t for t in data["topics"] if t["id"] == "a")
        self.assertEqual(a["atoms"], [{"id": "a1"}])

    def test_admin_sees_everything_and_unlocks(self):
        cookie = self.login()
        kid = self.student()   # založení účtu zvedá verzi, proto předem
        _, data, _ = self.req("GET", "/api/topics", cookie=cookie)
        self.assertTrue(data["admin"])
        self.assertIn("tajne", json.dumps(data))
        v0 = data["version"]
        status, res, _ = self.req("POST", "/api/admin/topic", {"id": "b", "unlocked": True}, cookie=cookie)
        self.assertEqual((status, res["version"]), (200, v0 + 1))
        _, data, _ = self.req("GET", "/api/topics", cookie=kid)
        self.assertIn("tajne", json.dumps(data))
        # Same value again does not bump the version.
        _, res, _ = self.req("POST", "/api/admin/topic", {"id": "b", "unlocked": True}, cookie=cookie)
        self.assertEqual(res["version"], v0 + 1)
        _, data, _ = self.req("GET", "/api/topics", cookie=kid)
        # State survives a restart.
        b = next(t for t in data["topics"] if t["id"] == "b")
        self.assertEqual(b["tasks"], [{"id": "t1", "text": "ukol"}])
        self.assertNotIn("RESENI", json.dumps(data))
        self.assertNotIn("POZNAMKA", json.dumps(data))
        _, data, _ = self.req("GET", "/api/topics", cookie=cookie)
        self.assertIn("RESENI", json.dumps(data))
        self.assertIn("POZNAMKA", json.dumps(data))
        self.assertIn("b", app.Store(Path(self.tmp.name) / "content.json", self.store.data_dir).state["unlocked"])

    def test_toggle_requires_admin_and_origin(self):
        status, _, _ = self.req("POST", "/api/admin/topic", {"id": "b", "unlocked": True})
        self.assertEqual(status, 401)
        cookie = self.login()
        status, _, _ = self.req("POST", "/api/admin/topic", {"id": "b", "unlocked": True}, cookie=cookie, origin="https://zly.example")
        self.assertEqual(status, 403)
        status, _, _ = self.req("POST", "/api/admin/topic", {"id": "neni", "unlocked": True}, cookie=cookie)
        self.assertEqual(status, 404)
        status, _, _ = self.req("POST", "/api/admin/topic", {"id": "b", "unlocked": "ano"}, cookie=cookie)
        self.assertEqual(status, 400)

    def test_forged_and_expired_tokens_rejected(self):
        self.assertFalse(self.store.token_valid("9999999999.deadbeef"))
        self.assertFalse(self.store.token_valid("nesmysl"))
        old = self.store.make_token(now=time.time() - app.TOKEN_TTL - 10)
        self.assertFalse(self.store.token_valid(old))
        self.assertTrue(self.store.token_valid(self.store.make_token()))

    def test_new_password_logs_out_everywhere(self):
        cookie = self.login()
        _, data, _ = self.req("GET", "/api/topics", cookie=cookie)
        self.assertTrue(data["admin"])
        self.store.set_password("uplnenoveheslo")
        self.assertEqual(self.req("GET", "/api/topics", cookie=cookie)[0], 401)
        status, _, _ = self.req("POST", "/api/admin/topic", {"id": "b", "unlocked": True}, cookie=cookie)
        self.assertEqual(status, 401)

    def test_login_rate_limit(self):
        for _ in range(app.LOGIN_MAX_FAILS):
            status, _, _ = self.req("POST", "/api/admin/login", {"password": "spatne"})
            self.assertEqual(status, 401)
        status, _, _ = self.req("POST", "/api/admin/login", {"password": "spravneheslo"})
        self.assertEqual(status, 429)

    def test_sse_pushes_new_version(self):
        kid = self.student()
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        c.request("GET", "/api/events", headers={"Cookie": kid})
        r = c.getresponse()
        self.assertEqual(r.getheader("Content-Type"), "text/event-stream; charset=utf-8")

        def read_event():
            lines = []
            while True:
                line = r.fp.readline().decode().strip()
                if line == "" and lines:
                    return lines
                if line:
                    lines.append(line)

        first = read_event()
        v0 = json.loads(first[-1][len("data: "):])["version"]
        self.store.set_unlocked("b", True)
        second = read_event()
        self.assertEqual(json.loads(second[-1][len("data: "):])["version"], v0 + 1)
        c.close()


class QuizBase(ServerBase):
    def setUp(self):
        super().setUp()
        quiz = {"id": "q1", "title": "Q", "questions": [
            {"q": "1?", "options": ["a", "b"], "answer": 1, "time": 20},
            {"q": "2?", "options": ["a", "b"], "answer": 0, "time": 20},
        ]}
        self.store.content["topics"].append({"id": "op", "title": "Opakování", "quizzes": [quiz]})
        self.store.topic_ids.append("op")
        self.store.quizzes["q1"] = ("op", quiz)
        self.teacher = self.login()

    def state(self, cookie=None):
        return self.req("GET", "/api/quiz?id=q1", cookie=cookie or self.teacher)[1]

    def answer(self, student, choice):
        return self.req("POST", "/api/quiz/answer", {"id": "q1", "choice": choice}, cookie=student)[0]

    def register(self, nick, secret="1234"):
        status, body, cookie = self.req("POST", "/api/account/register", {"nick": nick, "secret": secret, "code": "kod-tridy"})
        self.assertEqual(status, 200, body)
        self.assertIn("HttpOnly", cookie)
        return cookie.split(";", 1)[0]

    def join(self, student):
        status, body, _ = self.req("POST", "/api/quiz/join", {"id": "q1"}, cookie=student)
        self.assertEqual(status, 200, body)

    def admin(self, action, cookie, **extra):
        return self.req("POST", "/api/admin/quiz", {"id": "q1", "action": action, **extra}, cookie=cookie)[0]

    def play(self, admin, players, answers):
        """Odehraje celou hru: players = [cookie], answers[i] = volby hráčů v i-té otázce (None = nic)."""
        self.assertEqual(self.admin("open", admin), 200)
        for p in players:
            self.join(p)
        self.admin("start", admin)
        for choices in answers:
            for player, choice in zip(players, choices):
                if choice is not None:
                    self.answer(player, choice)
            if self.state()["phase"] == "question":
                self.admin("next", admin)
            self.admin("next", admin)
        self.assertEqual(self.state()["phase"], "podium")

    def board(self):
        return self.req("GET", "/api/board", cookie=self.teacher)[1]["rows"]


class QuizTest(QuizBase):
    """Celá hra: lobby → otázky → pódium, tajná odpověď, zápis výsledků."""

    def test_full_game(self):
        admin = self.login()
        eva_c, adam_c, late_c = self.register("Eva"), self.register("Adam"), self.register("Pozdě")
        self.assertEqual(self.req("POST", "/api/quiz/join", {"id": "q1"}, cookie=eva_c)[0], 409)  # zamčeno
        self.store.set_unlocked("op", True)
        self.assertEqual(self.admin("open", None), 401)
        self.assertEqual(self.admin("open", admin), 200)
        self.assertEqual(self.req("POST", "/api/quiz/join", {"id": "q1"})[0], 401)  # bez účtu
        self.join(eva_c)
        self.join(eva_c)                                      # druhé PC nebo obnovení: pořád jeden hráč
        self.join(adam_c)
        self.assertEqual(self.state(eva_c)["names"], ["Eva", "Adam"])

        self.admin("start", admin)
        st = self.state(eva_c)
        self.assertEqual(st["phase"], "question")
        self.assertNotIn("answer", st)                       # žák správnou odpověď nevidí
        self.assertEqual(self.state(cookie=admin)["answer"], 1)
        self.assertEqual(self.req("POST", "/api/quiz/join", {"id": "q1"}, cookie=late_c)[0], 409)  # hra běží
        self.join(eva_c)                                      # svůj účet pustí zpátky i za běhu
        self.assertEqual(self.answer(None, 1), 401)            # bez účtu nejde odpovídat
        self.assertEqual(self.answer(late_c, 1), 409)          # kdo není ve hře, neodpovídá
        self.answer(eva_c, 1)
        self.assertEqual(self.answer(eva_c, 0), 409)
        self.answer(adam_c, 0)
        st = self.state(eva_c)                               # všichni odpověděli → vyhodnocení
        self.assertEqual(st["phase"], "reveal")
        self.assertTrue(st["me"]["correct"])
        self.assertGreaterEqual(st["me"]["gain"], 500)
        self.assertEqual(st["counts"], [1, 1])
        self.assertEqual([p["name"] for p in st["board"]], ["Eva", "Adam"])
        self.assertNotIn("account", st["board"][0])           # id účtů se neposílají

        self.admin("next", admin)
        self.admin("next", admin)  # nikdo neodpověděl
        self.admin("next", admin)
        self.assertEqual(self.state(adam_c)["phase"], "podium")
        self.assertEqual(self.state(adam_c)["me"]["rank"], 2)

        saved = json.loads((Path(self.tmp.name) / "data" / "results.json").read_text())
        self.assertEqual([p["name"] for p in saved["q1"][0]["players"]], ["Eva", "Adam"])
        topics = self.req("GET", "/api/topics", cookie=eva_c)[1]["topics"]
        card = next(t for t in topics if t["id"] == "op")["quizzes"][0]
        self.assertEqual(card["winner"]["name"], "Eva")
        self.assertNotIn("questions", card)

        # Hrát znovu z pódia, smazat výsledky jde jen bez rozehrané hry.
        self.assertEqual(self.admin("open", admin), 200)
        self.assertEqual(self.state(eva_c)["phase"], "lobby")
        self.assertNotIn("me", self.state(eva_c))
        self.join(eva_c)
        self.admin("start", admin)
        self.assertEqual(self.admin("clear", admin), 409)
        self.admin("close", admin)
        self.assertEqual(self.admin("clear", None), 401)
        self.assertEqual(self.admin("clear", admin), 200)
        topics = self.req("GET", "/api/topics", cookie=eva_c)[1]["topics"]
        self.assertIsNone(next(t for t in topics if t["id"] == "op")["quizzes"][0]["winner"])
        self.assertEqual(json.loads((Path(self.tmp.name) / "data" / "results.json").read_text()), {})

    def test_timeout_reveals_and_lock_ends_game(self):
        admin = self.login()
        eva_c = self.register("Eva")
        self.store.set_unlocked("op", True)
        self.store.quizzes["q1"][1]["questions"][0]["time"] = 0.1
        self.admin("open", admin)
        self.join(eva_c)
        self.admin("start", admin)
        time.sleep(0.1 + app.ANSWER_GRACE + 0.3)
        self.assertEqual(self.state(eva_c)["phase"], "reveal")
        self.store.set_unlocked("op", False)
        self.assertEqual(self.state(eva_c)["phase"], "locked")
        self.assertEqual(self.state(cookie=admin)["phase"], "closed")


class AccountTest(QuizBase):
    """Účty žáků (PIN nebo heslo), zpomalení po špatném pokusu, odznaky a žebříček."""

    def me(self, cookie):
        return self.req("GET", "/api/account/me", cookie=cookie)[1]["nick"]

    def test_register_and_login(self):
        reg = lambda nick, secret, code="kod-tridy": self.req("POST", "/api/account/register", {"nick": nick, "secret": secret, "code": code})[0]
        self.assertEqual(reg("Eva", "1234", None), 409)        # bez kódu třídy
        self.assertEqual(reg("Eva", "1234", "spatny"), 409)    # špatný kód třídy
        self.assertEqual(reg("Eva", "123"), 409)               # PIN musí mít 4 číslice
        self.assertEqual(reg("Eva", "kratke"), 409)            # heslo aspoň 8 znaků
        self.assertEqual(reg("Ev", "1234"), 409)               # přezdívka aspoň 3 znaky
        eva = self.register("Eva", "1234")
        self.register("Adam", "dlouhe heslo")
        self.assertEqual(reg("EVA", "5678"), 409)              # přezdívka je obsazená
        self.assertEqual(self.me(eva), "Eva")
        self.assertIsNone(self.me(None))
        self.assertNotIn("1234", (Path(self.tmp.name) / "data" / "accounts.json").read_text())

        login = lambda nick, secret: self.req("POST", "/api/account/login", {"nick": nick, "secret": secret})
        self.assertEqual(login("adam", "dlouhe heslo")[0], 200)
        self.assertEqual(login("Eva", "0000")[0], 409)
        self.assertEqual(login("Eva", "1234")[0], 429)          # hned po chybě musí chvíli počkat
        time.sleep(1.1)
        status, body, cookie = login("eva", "1234")              # účet se nezamkl
        self.assertEqual(status, 200)
        self.assertEqual(body["nick"], "Eva")
        self.assertEqual(self.me(cookie.split(";", 1)[0]), "Eva")
        self.register("Eva  Nová", "5678")                       # mezery se při registraci slijí
        self.assertEqual(login("eva  nová", "5678")[0], 200)     # a stejně i při přihlášení

    def test_parallel_guesses_count_one_by_one(self):
        self.register("Eva", "1234")
        barrier, results = threading.Barrier(20), []

        def slow_check(password, record):
            time.sleep(0.1)          # ať se pokusy opravdu potkají
            return False

        def guess(i):
            barrier.wait()
            try:
                self.store.login("Eva", f"{i:04}")
            except ValueError as e:
                results.append(type(e))

        with mock.patch("app.check_password", slow_check):
            threads = [threading.Thread(target=guess, args=(i,)) for i in range(20)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
        self.assertEqual(results.count(ValueError), 1)          # ověřil se jediný pokus
        self.assertEqual(results.count(app.TooSoon), 19)
        self.assertEqual(self.store.backoff["eva"][0], 1)

    def test_reset_or_delete_during_login_wins(self):
        self.register("Eva", "1234")
        for action, data in (("reset", {"secret": "5678"}), ("delete", {})):
            old = "1234" if action == "reset" else "5678"

            def check(password, record):
                self.store.account_admin(action, "Eva", data)    # učitel zasáhne uprostřed ověřování
                return password == old

            with self.subTest(action), mock.patch("app.check_password", check), self.assertRaises(ValueError):
                self.store.login("Eva", old)
            self.store.backoff.clear()

    def test_deleted_account_writes_nothing(self):
        self.store.set_unlocked("op", True)
        self.register("Eva")
        student = {"id": self.store.accounts["eva"]["id"], "nick": "Eva"}
        self.admin("open", self.teacher)
        self.store.account_admin("delete", "Eva", {})
        with self.assertRaises(ValueError):
            self.store.quiz_join("q1", student)
        with self.assertRaises(ValueError):
            self.store.save_progress(student["id"], next(iter(self.store.task_ids)), True, None)
        self.assertFalse(self.store._progress_path(student["id"]).exists())

    def test_backoff_grows_and_success_clears_it(self):
        self.register("Eva", "1234")
        now = time.time()
        with mock.patch("app.time.time", lambda: now):
            for wait in (1, 2, 4, 8, 16, 32, 60, 60):
                with self.assertRaises(ValueError) as e:
                    self.store.login("Eva", "0000")
                self.assertNotIsInstance(e.exception, app.TooSoon)
                self.assertEqual(self.store.backoff["eva"][1], now + wait)
                with self.assertRaises(app.TooSoon):
                    self.store.login("Eva", "1234")
                now += wait
            self.store.login("Eva", "1234")
        self.assertNotIn("eva", self.store.backoff)

    def test_forged_token_and_reset(self):
        admin = self.login()
        eva = self.register("Eva")
        account_id, exp, sig = eva.split("=", 1)[1].split(".")
        self.assertIsNone(self.me(f"{app.STUDENT_COOKIE}={account_id}.{int(exp) + 999}.{sig}"))
        self.assertEqual(self.req("POST", "/api/admin/account", {"action": "reset", "nick": "Eva", "secret": "9999"})[0], 401)
        self.assertEqual(self.req("POST", "/api/admin/account", {"action": "reset", "nick": "Eva", "secret": "12"}, cookie=admin)[0], 409)
        self.assertEqual(self.req("POST", "/api/admin/account", {"action": "reset", "nick": "Eva", "secret": "9999"}, cookie=admin)[0], 200)
        self.assertIsNone(self.me(eva))                          # nový PIN odhlásí všechna zařízení
        self.assertEqual(self.req("POST", "/api/account/login", {"nick": "Eva", "secret": "9999"})[0], 200)

    def test_badges_and_board(self):
        admin = self.login()
        self.store.set_unlocked("op", True)
        eva, adam, bara, cyril = (self.register(n) for n in ("Eva", "Adam", "Bára", "Cyril"))
        # Eva 2× správně, Adam 1×, Bára 1× (pomaleji nehraje roli: pořadí podle bodů a jména), Cyril nic
        self.play(admin, [eva, adam, bara, cyril], [[1, 1, 0, None], [0, 1, 0, None]])
        rows = {r["nick"]: r for r in self.board()}
        self.assertEqual([b["kind"] for b in rows["Eva"]["badges"]], ["gold"])
        self.assertEqual(rows["Eva"]["points"], 4)
        self.assertEqual(rows["Cyril"]["badges"][0]["kind"], "done")
        self.assertEqual(sorted(r["points"] for r in rows.values()), [1, 2, 3, 4])

        # Hrát znovu nahradí starou hru, body se nesčítají.
        self.admin("close", admin)
        self.play(admin, [cyril, eva], [[1, 0], [0, 0]])
        rows = {r["nick"]: r for r in self.board()}
        self.assertEqual(rows["Cyril"]["points"], 4)
        self.assertEqual(rows["Adam"]["points"], 0)

        # Ruční odznak za aktivitu jen od učitele.
        award = {"action": "award", "nick": "Adam", "note": "Pomohl spolužákovi s cyklem while"}
        self.assertEqual(self.req("POST", "/api/admin/account", award, cookie=adam)[0], 401)
        self.assertEqual(self.req("POST", "/api/admin/account", award, cookie=admin)[0], 200)
        self.req("POST", "/api/admin/account", dict(award, nick="Bára"), cookie=admin)
        rows = self.board()
        # Adam i Bára mají 2 body (aktivita), Eva 3 (stříbro); shoda se řadí podle medailí a pak abecedně
        self.assertEqual([r["nick"] for r in rows], ["Cyril", "Eva", "Adam", "Bára"])
        badge = rows[2]["badges"][0]
        self.assertEqual((badge["kind"], badge["label"]), ("aktivita", award["note"]))
        self.assertEqual(self.req("POST", "/api/admin/account", {"action": "unaward", "nick": "Adam", "badge": badge["id"]}, cookie=admin)[0], 200)

        # Smazat výsledky kvízu odebere jeho medaile; smazaný účet zmizí ze žebříčku.
        self.admin("close", admin)
        self.admin("clear", admin)
        self.assertEqual({r["nick"]: r["points"] for r in self.board()}, {"Bára": 2, "Adam": 0, "Cyril": 0, "Eva": 0})
        self.assertEqual(self.req("POST", "/api/admin/account", {"action": "delete", "nick": "Bára"}, cookie=admin)[0], 200)
        self.assertNotIn("Bára", [r["nick"] for r in self.board()])
        self.assertNotIn("secret", json.dumps(self.board()))

    def test_no_medal_for_zero_points(self):
        self.store.set_unlocked("op", True)
        eva, adam = self.register("Eva"), self.register("Adam")
        self.play(self.teacher, [eva, adam], [[1, 0], [0, 1]])
        rows = {r["nick"]: r for r in self.board()}
        self.assertEqual([b["kind"] for b in rows["Eva"]["badges"]], ["gold"])
        self.assertEqual([b["kind"] for b in rows["Adam"]["badges"]], ["done"])

    def test_deleted_account_is_anonymised_in_results(self):
        self.store.set_unlocked("op", True)
        eva, adam = self.register("Eva"), self.register("Adam")
        path = self.store.results_path
        self.play(self.teacher, [eva, adam], [[1, 1], [0, 1]])
        card = next(t for t in self.req("GET", "/api/topics", cookie=adam)[1]["topics"] if t["id"] == "op")["quizzes"][0]
        self.assertEqual(set(card["winner"]), {"name", "score"})     # id účtu žákům nepatří

        # Účet smazaný uprostřed další hry se nesmí zapsat ani do jejích výsledků.
        self.admin("open", self.teacher)
        self.join(eva)
        self.join(adam)
        self.admin("start", self.teacher)
        delete = lambda nick: self.req("POST", "/api/admin/account", {"action": "delete", "nick": nick}, cookie=self.teacher)[0]
        before = json.loads(path.read_text())["q1"][0]["players"]
        self.assertEqual(delete("Eva"), 200)
        after = json.loads(path.read_text())["q1"][0]["players"]
        self.assertEqual(after, [before[0] | {"name": "smazaný účet", "account": None}, before[1]])   # místa zůstala
        self.assertEqual([b["kind"] for b in self.board()[0]["badges"]], ["silver"])
        for _ in range(4):
            self.admin("next", self.teacher)
        self.assertEqual(self.state()["phase"], "podium")
        self.assertNotIn("Eva", path.read_text())

        self.register("Bára")                                        # nikdy nehrála: výsledky se nepřepisují
        with mock.patch("app.write_json_atomic", wraps=app.write_json_atomic) as write:
            self.assertEqual(delete("Bára"), 200)
        self.assertNotIn(path, [c.args[0] for c in write.call_args_list])

    def test_progress(self):
        admin = self.login()
        eva, adam = self.register("Eva"), self.register("Adam")
        save = lambda cookie, **body: self.req("POST", "/api/progress", body, cookie=cookie)[0]
        get = lambda cookie: self.req("GET", "/api/progress", cookie=cookie)[1]
        self.assertEqual(save(None, task="t1", done=True), 401)
        self.assertEqual(save(eva, task="neni", done=True), 404)
        self.assertEqual(save(eva, task="t1", code="x" * (app.CODE_MAX + 1)), 400)
        self.assertEqual(save(eva, task="t1", done="ano"), 400)
        self.assertEqual(save(eva, task="t1", code='print("Ahoj, světe")\n' * 500), 200)  # velký kód s diakritikou projde
        self.assertEqual(save(eva, task="t1", done=True), 200)
        self.assertEqual(get(eva)["done"], ["t1"])
        self.assertTrue(get(eva)["code"]["t1"].startswith('print("Ahoj'))
        self.assertEqual(get(adam), {"done": [], "code": {}})      # cizí postup nevidí
        rows = self.req("GET", "/api/board", cookie=admin)[1]["rows"]
        self.assertEqual({r["nick"]: r["tasks"] for r in rows}, {"Eva": 1, "Adam": 0})   # jen počet, ne kód
        self.assertNotIn("Ahoj", json.dumps(rows))
        self.assertEqual(self.req("GET", "/api/admin/progress", cookie=eva)[0], 401)
        view = self.req("GET", "/api/admin/progress", cookie=admin)[1]
        self.assertEqual(view["sections"], [{"id": "b", "title": "B", "count": 1}])   # jen sekce s úkoly
        self.assertEqual(view["students"], [{"nick": "Adam", "done": [0]}, {"nick": "Eva", "done": [1]}])
        self.assertNotIn("Ahoj", json.dumps(view))
        self.assertEqual(save(adam, nick="Eva", task="t1", code="kód Evy"), 401)   # starý panel jiného žáka
        self.assertEqual(get(adam)["code"], {})
        self.assertEqual(save(eva, nick="Eva", task="t1", done=False), 200)
        self.assertEqual(get(eva)["done"], [])
        self.req("POST", "/api/admin/account", {"action": "delete", "nick": "Eva"}, cookie=admin)
        self.assertEqual(list((Path(self.tmp.name) / "data" / "progress").iterdir()), [])


    def test_attendance(self):
        admin = self.login()
        eva = self.register("Eva")
        att = lambda **body: self.req("POST", "/api/admin/attendance", body, cookie=admin)
        self.assertEqual(self.req("GET", "/api/admin/attendance", cookie=eva)[0], 401)
        self.assertEqual(self.req("POST", "/api/admin/attendance", {"action": "add_date", "date": "2027-03-04"}, cookie=eva)[0], 401)
        today = app.datetime.now(app.TZ).date().isoformat()
        view = self.req("GET", "/api/admin/attendance", cookie=admin)[1]
        if today not in view["dates"]:
            self.assertEqual(att(action="add_date", date=today)[0], 200)
        self.assertEqual(att(action="add_student", name="Antonín Navrátil", email="rodic@example.cz", born="2014-05-01")[0], 200)
        self.assertEqual(att(action="add_student", name="Kateryna Kondrat", email="spatny-mail")[0], 409)
        status, view, _ = att(action="add_student", name="Kateryna Kondrat", born="2013-02-03")
        tonda, katka = [s["id"] for s in view["students"]]

        self.assertEqual(self.req("POST", "/api/account/link", {"name": "Antonín Navrátil"}, cookie=eva)[0], 404)  # propojuje jen učitel
        self.assertEqual(att(action="link", id=tonda, nick="Nikdo")[0], 409)
        self.assertEqual(att(action="link", id=tonda, nick="eva")[0], 200)
        self.assertEqual(att(action="link", id=katka, nick="Eva")[0], 409)        # jeden účet = jeden žák
        me = json.dumps(self.req("GET", "/api/account/me", cookie=eva)[1]) + json.dumps(self.req("GET", "/api/topics", cookie=eva)[1])
        for private in ("rodic@example.cz", "2014-05-01", "Kondrat"):
            self.assertNotIn(private, me)                                 # žák nevidí osobní údaje ani cizí jména

        view = self.req("GET", "/api/admin/attendance", cookie=admin)[1]  # /api/topics výše = žák byl dnes vidět
        self.assertEqual(view["suggest"][today], [tonda])
        self.assertEqual(att(action="mark", id=katka, date=today, state="o")[0], 200)
        self.assertEqual(att(action="mark", id=katka, date=today, state="x")[0], 409)
        view = att(action="confirm", date=today)[1]
        self.assertEqual(view["marks"][today], {tonda: "p", katka: "o"})
        self.assertEqual(view["suggest"][today], [])
        self.assertEqual(att(action="delete_date", date="2030-01-01")[0], 404)

        self.assertEqual(self.req("POST", "/api/admin/account", {"action": "delete", "nick": "Eva"}, cookie=admin)[0], 200)
        view = self.req("GET", "/api/admin/attendance", cookie=admin)[1]
        self.assertIsNone(view["students"][0]["nick"])                    # smazaný účet = zrušené propojení
        view = att(action="delete_student", id=tonda)[1]
        self.assertNotIn(tonda, view["marks"][today])


def run_task(src, inputs):
    """Spustí program s danými vstupy a vrátí jen to, co vypsal print (jako tlačítko Ověřit)."""
    feed = iter(inputs)

    def fake_input(prompt=""):
        try:
            return next(feed)
        except StopIteration:
            raise RuntimeError("Program se ptal na víc vstupů, než test čekal.")

    out = io.StringIO()
    with contextlib.redirect_stdout(out), mock.patch("builtins.input", fake_input):
        exec(src, {"__name__": "__main__"})
    return out.getvalue()


KEYWORDS = {"for", "if", "elif", "while", "break", "return"}


def check_problem(src, check):
    """Stejná pravidla jako verify() ve web/src/lib/play.svelte.js; vrací None, když program projde."""
    bare = re.sub(r"#.*$", "", src, flags=re.M)
    for part in check.get("code", []):
        # Klíčové slovo musí být celé slovo: „for“ je i ve „forward“.
        if not (re.search(rf"\b{part}\b", bare) if part in KEYWORDS else part in bare):
            return f"chybí v kódu {part}"
    if check.get("run") is False:   # želva se nespouští, ale kód musí jít aspoň přeložit
        try:
            compile(src, "<program>", "exec")
        except SyntaxError as e:
            return f"chyba {e!r}"
        return None
    for case in check["cases"]:
        try:
            text = run_task(src, case["in"]).lower()
        except Exception as e:  # noqa: BLE001 – chyba žákova programu je výsledek testu
            return f"chyba {e!r}"
        for h in case.get("has", []):
            if h.lower() not in text:
                return f"chybí ve výstupu {h}"
        for n in case.get("not", []):
            if n.lower() in text:
                return f"nemá být ve výstupu {n}"
        if len([l for l in text.splitlines() if l.strip()]) < case.get("minLines", 0):
            return "málo řádků"
    return None


class ContentTest(unittest.TestCase):
    """Řešení každého úkolu musí projít jeho vlastním testem, prázdná šablona ne."""

    content = json.loads((Path(app.HERE) / "content.json").read_text(encoding="utf-8"))

    def test_solutions_pass_their_checks(self):
        for topic in self.content["topics"]:
            for task in topic.get("tasks", []):
                if "check" not in task:
                    continue
                for seed in range(5):  # úkoly s náhodou zkusit víckrát
                    random.seed(seed)
                    with self.subTest(task=task["id"], seed=seed):
                        self.assertIsNone(check_problem(task["solution"], task["check"]))

    def test_keyword_is_whole_word_and_turtle_code_compiles(self):
        check = next(x for t in self.content["topics"] for x in t.get("tasks", []) if x["id"] == "ctverec")["check"]
        self.assertEqual(check_problem("import turtle\nturtle.forward(100)", check), "chybí v kódu for")
        self.assertIsNotNone(check_problem("turtle forward (((", check))
        self.assertIn("SyntaxError", check_problem("import turtle\nfor i in range(4) turtle.forward(", {"run": False, "code": ["for"]}) or "")
        self.assertIsNone(check_problem("turtle.pencolor('red')", {"run": False, "code": ["color"]}))   # ostatní části stačí jako kus textu

    def test_task_template_alone_fails(self):
        for topic in self.content["topics"]:
            for task in topic.get("tasks", []):
                if "check" not in task:
                    continue
                template = task.get("starter") or f"# {task['title']}\n# {task['text'].replace('`', '')}\n"
                with self.subTest(task=task["id"]):
                    self.assertIsNotNone(check_problem(template, task["check"]))

    def test_quiz_code_answers_match_python(self):
        for topic in self.content["topics"]:
            for quiz in topic.get("quizzes", []):
                for q in quiz["questions"]:
                    self.assertIn(q["answer"], range(len(q["options"])), q["q"])
                    if q["q"] == "Co program vypíše?" or q["q"].startswith("Co vypíše"):
                        self.assertEqual(run_task(q["code"], []).strip(), q["options"][q["answer"]], q["code"])

    def test_ids_unique_and_uses_exist(self):
        topics = self.content["topics"]
        atom_ids = {a["id"] for t in topics for a in t.get("atoms", [])}
        # Druhy mají v HTML vlastní předponu (a-, c-, u-), jedinečnost stačí v rámci druhu.
        for key in ("atoms", "combos", "tasks"):
            ids = [x["id"] for t in topics for x in t.get(key, [])]
            self.assertEqual(len(ids), len(set(ids)), key)
        for t in topics:
            for c in t.get("combos", []):
                self.assertLessEqual(set(c["uses"]), atom_ids, c["id"])


if __name__ == "__main__":
    unittest.main()
