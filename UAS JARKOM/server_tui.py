"""
LAN Quiz - HOST (antarmuka terminal, Textual)

Jalankan : python server_tui.py
Butuh    : pip install textual
           protocol.py, quiz.py, questions.json di folder yang sama

Kelas QuizHost berjalan di thread sendiri (socket TCP, protokol, penilaian lewat
quiz.py) dan hanya melapor ke tampilan lewat `emit`. Setiap pesan yang dikirim
atau diterima ditulis ke panel log dan ke host_log.txt sebagai bukti pengujian.
"""
import json
import socket
import threading
import time
from pathlib import Path

from rich.text import Text
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.widgets import RichLog, Static

from protocol import MessageReader, ProtocolError, send_msg
from quiz import QuizSession, load_questions

HOST = "0.0.0.0"
PORT = 5000
BASE = Path(__file__).resolve().parent
QUESTIONS_FILE = BASE / "questions.json"
LOG_FILE = BASE / "host_log.txt"
TIME_LIMIT = None        # detik per soal; None = tanpa batas waktu
RESULT_PAUSE = 2.5       # jeda setelah RESULT agar peserta sempat membaca

from theme import PALETTE

# Nama konstanta mengikuti kunci di theme.py. Untuk mengganti warna, edit theme.py saja.
# (Kunci "garis" hanya dipakai di blok CSS sebagai $garis, jadi tidak ada konstanta Python-nya.)
BACKGROUND = PALETTE["background"]
TEKS = PALETTE["teks"]
TEKS_REDUP = PALETTE["teksRedup"]
AKSEN = PALETTE["aksen"]
TERHUBUNG = PALETTE["terhubung"]
BENAR = PALETTE["benar"]
SALAH = PALETTE["salah"]


class SessionStopped(Exception):
    """Host menutup sesi; menghentikan thread jaringan."""


def summarize(msg: dict) -> str:
    """Ringkasan satu baris untuk panel log."""
    t = msg.get("type", "?")
    if t == "JOIN":
        return f"JOIN nama={msg.get('name')}"
    if t == "JOIN_OK":
        return f"JOIN_OK id={msg.get('player_id')}"
    if t == "START_QUIZ":
        return f"START_QUIZ total={msg.get('total_questions')}"
    if t == "QUESTION":
        return f"QUESTION no={msg.get('question_id')}"
    if t == "ANSWER":
        return f"ANSWER no={msg.get('question_id')} jawab={msg.get('answer')}"
    if t == "RESULT":
        verdict = "benar" if msg.get("correct") else "salah"
        return f"RESULT no={msg.get('question_id')} {verdict} skor={msg.get('score')}"
    if t == "FINAL_SCORE":
        return f"FINAL_SCORE skor={msg.get('score')}"
    if t == "END":
        return f"END {msg.get('status')}"
    if t == "ERROR":
        return f"ERROR {msg.get('message')}"
    return str(t)


def local_ips() -> list:
    try:
        infos = socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)
        return sorted({i[4][0] for i in infos if not i[4][0].startswith("127.")})
    except OSError:
        return []


class QuizHost:
    """Logika jaringan host untuk satu peserta. Dijalankan di thread terpisah."""

    def __init__(self, questions: list, emit):
        self.questions = questions
        self.emit = emit                      # emit(kind, *data) -> diteruskan ke tampilan
        self.stop = threading.Event()
        self.go = threading.Event()           # diset saat host menekan Enter

    # ---- util
    def _check(self) -> None:
        if self.stop.is_set():
            raise SessionStopped()

    def _send(self, conn, msg: dict) -> None:
        send_msg(conn, msg)
        self.emit("log", ">", msg)

    def _recv(self, reader, conn, deadline=None):
        """Satu pesan valid, atau None bila deadline lewat. ConnectionError bila peserta putus."""
        while True:
            self._check()
            if deadline is not None and time.monotonic() >= deadline:
                return None
            try:
                msg = reader.read()           # timeout 0.2 dtk; buffer parsial tetap tersimpan
            except socket.timeout:
                continue
            except ProtocolError as exc:
                self._send(conn, {"type": "ERROR", "message": str(exc)})
                continue
            if msg is None:
                raise ConnectionError("Peserta memutus koneksi")
            self.emit("log", "<", msg)
            return msg

    def _pause(self, seconds: float) -> None:
        if self.stop.wait(seconds):
            raise SessionStopped()

    # ---- alur
    def run(self) -> None:
        reason = "done"
        try:
            while not self.stop.is_set():
                if self._session() != "retry":
                    break
        except SessionStopped:
            reason = "stopped"
        except OSError as exc:
            self.emit("note", f"Server berhenti: {exc}")
            self.emit("phase", "ERROR")
            reason = "error"
        finally:
            self.emit("ended", reason)

    def _session(self) -> str:
        session = QuizSession(self.questions)

        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)        # TCP
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            srv.bind((HOST, PORT))
        except OSError as exc:
            srv.close()
            raise OSError(f"port {PORT} tidak bisa dipakai ({exc}). Tutup server lain yang masih jalan.")
        srv.listen(1)
        srv.settimeout(0.2)
        self.emit("phase", "WAIT")
        self.emit("note", f"Mendengarkan di port {PORT}")

        conn = addr = None
        try:
            while conn is None:
                self._check()
                try:
                    conn, addr = srv.accept()
                except socket.timeout:
                    continue
        finally:
            srv.close()                       # satu peserta per sesi

        conn.settimeout(0.2)
        self.emit("peer", f"{addr[0]}:{addr[1]}")
        self.emit("note", f"Koneksi masuk dari {addr[0]}:{addr[1]}")
        reader = MessageReader(conn)
        started = False
        try:
            pid = self._lobby(conn, reader, session)
            self.emit("phase", "LOBBY")
            while not self.go.is_set():
                self._check()
                msg = self._recv(reader, conn, time.monotonic() + 0.2)
                if msg is not None:
                    self._send(conn, {"type": "ERROR", "message": "Tunggu host memulai kuis"})
            started = True
            self._play(conn, reader, session, pid)
            return "done"
        except SessionStopped:
            status = "ABORTED" if started else "STOPPED"
            text = "Host membatalkan kuis" if started else "Host menutup server"
            try:
                send_msg(conn, {"type": "END", "status": status, "message": text})
            except OSError:
                pass
            raise
        except ConnectionError as exc:
            self.emit("note", str(exc))
            if started:
                self.emit("phase", "DROPPED")
                return "done"
            self.emit("peer", "")
            self.emit("player", "")
            return "retry"                    # peserta keluar di lobi: terima peserta baru
        finally:
            conn.close()

    def _lobby(self, conn, reader, session) -> int:
        while True:
            msg = self._recv(reader, conn)
            if msg.get("type") != "JOIN":
                self._send(conn, {"type": "ERROR", "message": "Kirim JOIN terlebih dahulu"})
                continue
            try:
                pid = session.add_player(msg.get("name"))
            except ValueError as exc:
                self._send(conn, {"type": "ERROR", "message": str(exc)})
                continue
            self._send(conn, {"type": "JOIN_OK", "player_id": pid, "status": "LOBBY"})
            self.emit("player", session.players[pid]["name"])
            return pid

    def _play(self, conn, reader, session, pid) -> None:
        total = len(session.questions)
        session.start()
        self.emit("phase", "RUNNING")
        self._send(conn, {"type": "START_QUIZ", "total_questions": total})

        for qid in range(1, total + 1):
            self._check()
            self.emit("progress", qid, total)
            session.open_round(qid)
            question = session.question_message(qid)
            if TIME_LIMIT:
                question["time_limit"] = TIME_LIMIT
            self._send(conn, question)

            deadline = time.monotonic() + TIME_LIMIT if TIME_LIMIT else None
            while not session.all_answered():
                msg = self._recv(reader, conn, deadline)
                if msg is None:
                    self.emit("note", "Waktu soal habis")
                    break
                if msg.get("type") != "ANSWER":
                    self._send(conn, {"type": "ERROR",
                                      "message": f"Tipe pesan tidak dikenal: {msg.get('type')}"})
                    continue
                error = session.submit(pid, msg.get("question_id"), msg.get("answer"))
                if error:
                    self._send(conn, {"type": "ERROR", "message": error})

            result = session.close_round()[pid]
            self._send(conn, result)
            self.emit("score", result["score"])
            self._pause(RESULT_PAUSE)

        session.finish()
        self._send(conn, {"type": "FINAL_SCORE", "score": session.players[pid]["score"],
                          "leaderboard": session.leaderboard()})
        self._send(conn, {"type": "END", "status": "FINISHED"})
        self.emit("phase", "DONE")
        self.emit("note", f"Kuis selesai, skor akhir {session.players[pid]['score']}")


class HostApp(App):
    CSS = """
    Screen { background: $background; color: $teks; }

    #panels { height: 1fr; padding: 1 1 0 1; }

    #left {
        width: 34; height: 1fr;
        border: solid $teksRedup; border-title-color: $aksen; border-title-style: bold;
        padding: 1 2;
    }
    #info { height: 1fr; }
    #keys { height: auto; border-top: solid $garis; padding-top: 1; }

    #log {
        width: 1fr; height: 1fr; margin-left: 1;
        border: solid $teksRedup; border-title-color: $aksen; border-title-style: bold;
        background: $background; padding: 0 1;
        scrollbar-size-vertical: 1;
        scrollbar-color: $garis; scrollbar-background: $background;
    }
    """

    BINDINGS = [
        Binding("enter", "start_quiz", "Mulai", show=False),
        Binding("r", "restart", "Ulang", show=False),
        Binding("j", "toggle_raw", "JSON", show=False),
        Binding("q", "quit_app", "Keluar", show=False),
        Binding("ctrl+q", "quit_app", "Keluar", show=False, priority=True),
    ]

    PHASES = {
        "WAIT": ("Menunggu peserta", TEKS_REDUP),
        "LOBBY": ("Peserta siap", TERHUBUNG),
        "RUNNING": ("Kuis berjalan", AKSEN),
        "DONE": ("Selesai", BENAR),
        "DROPPED": ("Peserta terputus", SALAH),
        "ERROR": ("Gagal", SALAH),
    }

    def get_css_variables(self) -> dict:
        """Buat $background, $teks, $teksRedup, $garis, $aksen tersedia di blok CSS dari theme.PALETTE."""
        variables = super().get_css_variables()
        variables.update(PALETTE)
        return variables

    def __init__(self):
        super().__init__()
        self.ips = local_ips()
        self.host = None
        self.alive = False
        self.phase = "WAIT"
        self.peer = ""
        self.player = ""
        self.qid = 0
        self.total = 0
        self.score = None
        self.raw = False
        self.closing = False

    def compose(self) -> ComposeResult:
        with Horizontal(id="panels"):
            with Vertical(id="left"):
                yield Static("", id="info")
                yield Static("", id="keys")
            yield RichLog(id="log", wrap=True, markup=False, highlight=False)

    def on_mount(self) -> None:
        self.query_one("#left").border_title = " Status "
        self.query_one("#log").border_title = " Log protokol "
        try:
            self.questions = load_questions(QUESTIONS_FILE)
        except (OSError, ValueError) as exc:
            self.phase = "ERROR"
            self.write_note(f"Tidak bisa membaca questions.json: {exc}")
            self.render_panels()
            return
        self.write_note(f"{len(self.questions)} soal dimuat dari questions.json")
        self.start_host()

    # ------------------------------------------------------------------ kontrol
    def start_host(self) -> None:
        self.phase, self.peer, self.player = "WAIT", "", ""
        self.qid, self.score = 0, None
        self.total = len(self.questions)
        self.host = QuizHost(self.questions, self._emit)
        self.alive = True
        self.render_panels()
        self.run_worker(self.host.run, thread=True, exit_on_error=False)

    def _emit(self, kind: str, *data) -> None:
        try:
            self.call_from_thread(self.on_host_event, kind, *data)
        except Exception:
            pass                              # aplikasi sedang ditutup

    def action_start_quiz(self) -> None:
        if self.phase == "LOBBY" and self.host:
            self.host.go.set()

    def action_restart(self) -> None:
        if not self.alive and self.phase in ("DONE", "DROPPED", "ERROR") and not self.closing:
            self.write_note("Server dimulai ulang")
            self.start_host()

    def action_toggle_raw(self) -> None:
        self.raw = not self.raw
        self.write_note("Log menampilkan JSON lengkap" if self.raw else "Log menampilkan ringkasan")
        self.render_panels()

    def action_quit_app(self) -> None:
        if self.closing:
            return
        self.closing = True
        if self.host and self.alive:
            self.write_note("Menutup server")
            self.host.stop.set()
            self.set_timer(0.5, self.exit)    # beri waktu thread mengirim END ke peserta
        else:
            self.exit()

    # ------------------------------------------------------------------ event dari thread
    def on_host_event(self, kind: str, *data) -> None:
        if kind == "phase":
            self.phase = data[0]
        elif kind == "peer":
            self.peer = data[0]
        elif kind == "player":
            self.player = data[0]
        elif kind == "progress":
            self.qid, self.total = data
        elif kind == "score":
            self.score = data[0]
        elif kind == "note":
            self.write_note(data[0])
        elif kind == "log":
            self.write_message(*data)
        elif kind == "ended":
            self.alive = False
        self.render_panels()

    # ------------------------------------------------------------------ log
    def _append_file(self, line: str) -> None:
        try:
            with open(LOG_FILE, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except OSError:
            pass

    def write_note(self, text: str) -> None:
        stamp = time.strftime("%H:%M:%S")
        line = Text()
        line.append(stamp + "  ", style=TEKS_REDUP)
        line.append(text, style=TEKS_REDUP)
        self.query_one("#log", RichLog).write(line)
        self._append_file(f"{stamp}  info    {text}")

    def write_message(self, direction: str, msg: dict) -> None:
        stamp = time.strftime("%H:%M:%S")
        sent = direction == ">"
        raw = json.dumps(msg, ensure_ascii=False)
        line = Text()
        line.append(stamp + "  ", style=TEKS_REDUP)
        line.append("kirim  " if sent else "terima ", style=AKSEN if sent else TERHUBUNG)
        line.append(raw if self.raw else summarize(msg), style=TEKS)
        self.query_one("#log", RichLog).write(line)
        self._append_file(f"{stamp}  {'kirim ' if sent else 'terima'}  {raw}")

    # ------------------------------------------------------------------ panel status
    def render_panels(self) -> None:
        label, color = self.PHASES.get(self.phase, (self.phase, TEKS))
        info = Text()

        def row(key: str, value: str, style: str = TEKS) -> None:
            info.append(f"{key:<9}", style=TEKS_REDUP)
            info.append(value + "\n", style=style)

        row("Server", label, f"bold {color}")
        row("Port", str(PORT))
        row("IP host", ", ".join(self.ips[:2]) if self.ips else "tidak terdeteksi")
        info.append("\n")
        row("Peserta", self.player or "belum ada")
        row("Alamat", self.peer or "-")
        if self.qid:
            row("Soal", f"{self.qid} dari {self.total}")
        row("Skor", "-" if self.score is None else str(self.score))
        self.query_one("#info", Static).update(info)

        keys = Text()

        def key(k: str, desc: str, active: bool = True) -> None:
            keys.append(f"{k:<7}", style=f"bold {AKSEN}" if active else TEKS_REDUP)
            keys.append(desc + "\n", style=TEKS if active else TEKS_REDUP)

        key("Enter", "mulai kuis", self.phase == "LOBBY")
        key("r", "mulai ulang", not self.alive and self.phase in ("DONE", "DROPPED", "ERROR"))
        key("j", "log JSON lengkap" if not self.raw else "log ringkas")
        key("q", "batalkan kuis" if self.phase == "RUNNING" else "keluar")
        self.query_one("#keys", Static).update(keys)


if __name__ == "__main__":
    HostApp().run()
