"""
LAN Quiz - CLIENT (antarmuka terminal, Textual)

Jalankan : python client_tui.py [IP_SERVER]
Contoh   : python client_tui.py 192.168.10.1
Butuh    : pip install textual   (protocol.py harus ada di folder yang sama)

Bagian jaringan (thread `_net`) memakai protocol.py yang sama dengan client.py.
Bagian tampilan hanya menerima pesan dari thread itu lewat antrean `pending`.
"""
import socket
import sys
import time
from collections import deque

from rich.text import Text
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.widgets import Input, Static

from protocol import MessageReader, ProtocolError, send_msg

PORT = 5000
LABELS = "ABCD"
RESULT_HOLD = 2.0        # detik hasil soal ditahan di layar sebelum soal berikutnya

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


class QuizClient(App):
    CSS = """
    Screen { background: $background; color: $teks; align: center middle; }

    #frame {
        width: 72; max-width: 100%; height: 22;
        border: solid $teksRedup;
        border-title-color: $aksen; border-title-style: bold;
        border-subtitle-color: $teksRedup; border-subtitle-align: right;
        padding: 0 2;
    }
    #head { height: 1; margin-top: 1; }
    #progress { width: 1fr; }
    #score { width: auto; text-align: right; }

    #join { height: auto; margin-top: 1; }
    #join .lbl { color: $teksRedup; margin-top: 1; }
    Input { background: $background; color: $teks; border: solid $teksRedup; }
    Input:focus { border: solid $aksen; }
    Input > .input--cursor { background: $aksen; color: $background; }
    Input > .input--placeholder { color: $garis; }

    #body { height: 1fr; margin-top: 1; }

    #statusbar { dock: bottom; height: auto; min-height: 2; border-top: solid $garis; }
    #st_left { width: 1fr; }
    #st_right { width: auto; color: $teksRedup; padding-left: 2; }
    """

    BINDINGS = [
        Binding("ctrl+q", "quit_app", "Keluar", priority=True),
        Binding("a", "answer('A')", show=False),
        Binding("b", "answer('B')", show=False),
        Binding("c", "answer('C')", show=False),
        Binding("d", "answer('D')", show=False),
        Binding("r", "again", show=False),
        Binding("q", "quit_key", show=False),
    ]

    def get_css_variables(self) -> dict:
        """Buat $background, $teks, $teksRedup, $garis, $aksen tersedia di blok CSS dari theme.PALETTE."""
        variables = super().get_css_variables()
        variables.update(PALETTE)
        return variables

    def __init__(self, ip: str = "127.0.0.1"):
        super().__init__()
        self.default_ip = ip
        self.sock = None
        self.generation = 0          # naik tiap koneksi baru; pesan thread lama diabaikan
        self.phase = "join"          # join, connecting, lobby, question, waiting, result, final, closed
        self.connected = False
        self.joined = False
        self.player_name = ""
        self.score = 0
        self.total = 0
        self.q = None                # soal aktif
        self.chosen = None
        self.correct = None
        self.pending = deque()       # pesan jaringan yang belum ditampilkan
        self.hold_until = 0.0
        self.drain_timer = None

    # ------------------------------------------------------------------ tampilan
    def compose(self) -> ComposeResult:
        with Vertical(id="frame"):
            with Horizontal(id="head"):
                yield Static("", id="progress")
                yield Static("", id="score")
            with Vertical(id="join"):
                yield Static("Nama pemain", classes="lbl")
                yield Input(placeholder="maksimal 20 karakter", max_length=20, id="name")
                yield Static("Alamat IP server", classes="lbl")
                yield Input(value=self.default_ip, placeholder="contoh 192.168.10.1", id="ip")
            yield Static("", id="body")
            with Horizontal(id="statusbar"):
                yield Static("", id="st_left")
                yield Static("", id="st_right")

    def on_mount(self) -> None:
        frame = self.query_one("#frame")
        frame.border_title = " LAN Quiz "
        frame.border_subtitle = f" TCP {PORT} "
        self.show_join()

    def set_status(self, badge: str, color: str, hint: str = "", right: str = "q keluar") -> None:
        left = Text()
        left.append(f" {badge} ", style=f"bold {BACKGROUND} on {color}")
        if hint:
            left.append("  " + hint, style=TEKS)
        self.query_one("#st_left", Static).update(left)
        self.query_one("#st_right", Static).update(Text(right, style=TEKS_REDUP))

    def set_header(self, left: str = "", show_score: bool = False) -> None:
        self.query_one("#progress", Static).update(Text(left, style=f"bold {TEKS}"))
        score = Text()
        if show_score:
            score.append("Skor ", style=TEKS_REDUP)
            score.append(str(self.score), style=f"bold {AKSEN}")
        self.query_one("#score", Static).update(score)

    def set_body(self, text: Text) -> None:
        self.query_one("#body", Static).update(text)

    def show_join(self, message: tuple = None) -> None:
        """Tampilkan form masuk. message = (badge, warna, teks) bila ada."""
        self.phase = "join"
        self.query_one("#head").display = False
        self.query_one("#body").display = False
        self.query_one("#join").display = True
        for box in self.query(Input):
            box.disabled = False
        self.set_focus(self.query_one("#name", Input))
        if message:
            self.set_status(*message, right="Ctrl+Q keluar")
        else:
            self.set_status("Belum terhubung", TEKS_REDUP, "Isi nama dan IP, lalu Enter", right="Ctrl+Q keluar")

    def show_play(self) -> None:
        self.query_one("#join").display = False
        self.query_one("#head").display = True
        self.query_one("#body").display = True
        self.set_focus(None)

    def question_text(self, reveal: bool = False) -> Text:
        t = Text()
        t.append(self.q["question"], style=f"bold {TEKS}")
        t.append("\n\n")
        for label, option in zip(LABELS, self.q["options"]):
            style, note = TEKS, ""
            if reveal:
                if label == self.correct:
                    style, note = f"bold {BENAR}", "   (benar)"
                elif label == self.chosen:
                    style, note = f"bold {SALAH}", "   (jawabanmu)"
                else:
                    style = TEKS_REDUP
            elif label == self.chosen:
                style = f"bold {BACKGROUND} on {AKSEN}"
            t.append(f"  [{label}] {option}{note}\n", style=style)
        return t

    def final_text(self, board: list) -> Text:
        t = Text()
        t.append("Skor akhir  ", style=TEKS_REDUP)
        t.append(f"{self.score}\n\n", style=f"bold {AKSEN}")
        for row in board:
            mine = str(row.get("name", "")).lower() == self.player_name.lower()
            t.append(f"  #{row.get('rank')}  {str(row.get('name')):<20} {row.get('score'):>5}\n",
                     style=f"bold {BENAR}" if mine else TEKS)
        return t

    # ------------------------------------------------------------------ input pengguna
    def on_input_submitted(self, event: Input.Submitted) -> None:
        ip_box = self.query_one("#ip", Input)
        if event.input.id == "name" and not ip_box.disabled:
            self.set_focus(ip_box)
        else:
            self.join()

    def join(self) -> None:
        name = self.query_one("#name", Input).value.strip()
        ip = self.query_one("#ip", Input).value.strip()
        if not name or not ip:
            self.set_status("Data kurang", SALAH, "Nama dan IP server harus diisi", right="Ctrl+Q keluar")
            return
        self.player_name = name
        self.query_one("#frame").border_subtitle = f" {ip}:{PORT} "

        if self.connected and self.sock:                 # nama ditolak tadi, kirim JOIN lagi
            try:
                send_msg(self.sock, {"type": "JOIN", "name": name})
                self.set_status("Terhubung", TERHUBUNG, "Mengirim nama ke server", right="Ctrl+Q keluar")
            except OSError as exc:
                self.set_status("Putus", SALAH, f"Gagal mengirim: {exc}", right="Ctrl+Q keluar")
            return

        self.phase = "connecting"
        self.generation += 1
        gen = self.generation
        for box in self.query(Input):
            box.disabled = True
        self.set_status("Menghubungkan", TEKS_REDUP, f"Membuka koneksi TCP ke {ip}:{PORT}", right="Ctrl+Q keluar")
        self.run_worker(lambda: self._net(gen, ip, name), thread=True, exit_on_error=False)

    def action_answer(self, letter: str) -> None:
        if self.phase != "question":
            return
        try:
            send_msg(self.sock, {"type": "ANSWER", "question_id": self.q["question_id"], "answer": letter})
        except (OSError, AttributeError) as exc:
            self.set_status("Putus", SALAH, f"Jawaban gagal dikirim: {exc}")
            return
        self.chosen = letter
        self.phase = "waiting"
        self.set_body(self.question_text())
        self.set_status("Terkirim", TERHUBUNG, f"Jawabanmu {letter}. Menunggu hasil dari server")

    def action_again(self) -> None:
        if self.phase not in ("final", "closed"):
            return
        self._drop_connection()
        self.score = 0
        self.show_join()

    def action_quit_key(self) -> None:
        if self.phase != "join":
            self.action_quit_app()

    def action_quit_app(self) -> None:
        self._drop_connection()
        self.exit()

    def _drop_connection(self) -> None:
        self.generation += 1             # pesan dari thread lama tidak dipakai lagi
        self.pending.clear()
        self.connected = False
        self.joined = False
        sock, self.sock = self.sock, None
        if sock:
            for step in (lambda: sock.shutdown(socket.SHUT_RDWR), sock.close):
                try:
                    step()
                except OSError:
                    pass

    # ------------------------------------------------------------------ thread jaringan
    def _post(self, gen: int, msg: dict) -> None:
        try:
            self.call_from_thread(self._on_net, gen, msg)
        except Exception:
            pass                         # aplikasi sedang ditutup

    def _net(self, gen: int, ip: str, name: str) -> None:
        """Berjalan di thread terpisah: connect, kirim JOIN, lalu baca pesan server."""
        sock = None
        reached = False
        try:
            sock = socket.create_connection((ip, PORT), timeout=5)
            sock.settimeout(None)
            self.sock = sock
            reached = True
            self._post(gen, {"type": "_CONNECTED"})
            send_msg(sock, {"type": "JOIN", "name": name})
            reader = MessageReader(sock)
            while True:
                try:
                    msg = reader.read()
                except ProtocolError as exc:
                    self._post(gen, {"type": "_BADMSG", "text": str(exc)})
                    continue
                if msg is None:
                    break
                self._post(gen, msg)
        except (OSError, ConnectionError) as exc:
            if not reached:
                self._post(gen, {"type": "_FAILED", "text": str(exc), "ip": ip})
        finally:
            if sock:
                try:
                    sock.close()
                except OSError:
                    pass
            self._post(gen, {"type": "_CLOSED"})

    # ------------------------------------------------------------------ antrean pesan
    def _on_net(self, gen: int, msg: dict) -> None:
        if gen != self.generation:
            return
        self.pending.append(msg)
        self._drain()

    def _drain(self) -> None:
        """Tampilkan pesan satu per satu; setelah RESULT, tahan sebentar agar hasil terbaca."""
        while self.pending:
            wait = self.hold_until - time.monotonic()
            if wait > 0:
                if self.drain_timer is None:
                    self.drain_timer = self.set_timer(wait, self._release)
                return
            self._handle(self.pending.popleft())

    def _release(self) -> None:
        self.drain_timer = None
        self._drain()

    def _handle(self, msg: dict) -> None:
        kind = msg.get("type")

        if kind == "_CONNECTED":
            self.connected = True
            self.set_status("Terhubung", TERHUBUNG, "Mengirim nama ke server", right="Ctrl+Q keluar")

        elif kind == "_FAILED":
            self.connected = False
            self.show_join(("Gagal", SALAH,
                            f"Tidak bisa terhubung ke {msg.get('ip')}:{PORT}. "
                            "Periksa IP, kabel, dan firewall port 5000."))

        elif kind == "_BADMSG":
            self.set_status("Peringatan", SALAH, f"Pesan server tidak valid: {msg.get('text')}")

        elif kind == "JOIN_OK":
            self.joined = True
            self.phase = "lobby"
            self.show_play()
            self.set_header("Lobi", show_score=False)
            lobby = Text()
            lobby.append(f"Masuk sebagai {self.player_name}.\n\n", style=f"bold {TEKS}")
            lobby.append("Menunggu host memulai kuis.", style=TEKS_REDUP)
            self.set_body(lobby)
            self.set_status("Terhubung", TERHUBUNG, "Di lobi, menunggu host")

        elif kind == "START_QUIZ":
            self.total = int(msg.get("total_questions", 0))
            self.set_header(f"{self.total} soal", show_score=True)
            self.set_body(Text("Kuis dimulai.", style=f"bold {TEKS}"))

        elif kind == "QUESTION":
            self.q = msg
            self.chosen = self.correct = None
            self.phase = "question"
            self.set_header(f"Soal {msg['question_id']} dari {self.total}", show_score=True)
            self.set_body(self.question_text())
            limit = f"  Batas waktu {msg['time_limit']} detik" if "time_limit" in msg else ""
            self.set_status("Jawab", AKSEN, f"Tekan A, B, C, atau D{limit}")

        elif kind == "RESULT":
            gained = msg["score"] - self.score
            self.score = msg["score"]
            self.correct = msg["correct_answer"]
            self.phase = "result"
            self.set_header(f"Soal {msg['question_id']} dari {self.total}", show_score=True)
            if self.q:
                self.set_body(self.question_text(reveal=True))
            if msg["correct"]:
                self.set_status("Benar", BENAR, f"Skor bertambah {gained}")
            elif self.chosen:
                self.set_status("Salah", SALAH, f"Jawaban yang benar {self.correct}")
            else:
                self.set_status("Kosong", SALAH, f"Tidak ada jawaban. Yang benar {self.correct}")
            self.hold_until = time.monotonic() + RESULT_HOLD

        elif kind == "FINAL_SCORE":
            self.phase = "final"
            self.score = msg.get("score", self.score)
            self.set_header("Kuis selesai", show_score=False)
            self.set_body(self.final_text(msg.get("leaderboard", [])))
            self.set_status("Selesai", BENAR, "r untuk main lagi", right="q keluar")

        elif kind == "END":
            if msg.get("status") != "FINISHED":
                self.phase = "closed"
                self.set_header("Kuis dihentikan", show_score=True)
                note = Text(msg.get("message", "Host menghentikan sesi."), style=TEKS)
                note.append(f"\n\nSkor sementara {self.score}.", style=TEKS_REDUP)
                self.set_body(note)
                self.set_status("Dihentikan", SALAH, "r untuk bergabung lagi")

        elif kind == "ERROR":
            text = msg.get("message", "Server menolak pesan")
            if not self.joined:                           # nama ditolak: tetap terhubung, ganti nama
                self.show_join(("Ditolak", SALAH, f"{text}. Ganti nama lalu tekan Enter."))
                self.query_one("#ip", Input).disabled = True
            else:
                self.set_status("Ditolak", SALAH, text)

        elif kind == "_CLOSED":
            if not self.joined:
                if self.phase != "join":
                    self.show_join(("Putus", SALAH, "Server menutup koneksi sebelum kamu masuk."))
                self.connected = False
            elif self.phase not in ("final", "closed"):
                self.phase = "closed"
                self.set_header("Koneksi putus", show_score=True)
                note = Text("Koneksi ke server terputus.", style=TEKS)
                note.append(f"\n\nSkor sementara {self.score}.", style=TEKS_REDUP)
                self.set_body(note)
                self.set_status("Putus", SALAH, "r untuk bergabung lagi")


if __name__ == "__main__":
    QuizClient(sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1").run()
