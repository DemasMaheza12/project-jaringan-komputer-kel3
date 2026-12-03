"""LAN Quiz host GUI. Requires server.py, protocol.py, quiz.py and questions.json."""
import queue
import socket
import threading
import time
from pathlib import Path
from tkinter import messagebox

import customtkinter as ctk

from protocol import MessageReader, ProtocolError, send_msg
from quiz import QuizSession, load_questions

HOST, PORT = "0.0.0.0", 5000


class SessionStopped(Exception):
    """Interrupt the network worker without blocking the Tk event loop."""


class HostApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("LAN Quiz · Host")
        self.geometry("900x650")
        self.minsize(760, 560)
        self.events = queue.Queue()
        self.started = threading.Event()
        self.stopped = threading.Event()
        self.quiz_running = False
        self.stop_reason = "STOPPED"
        self.running = False
        self.server_socket = None
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
        self._build()
        self.protocol("WM_DELETE_WINDOW", self._close)
        self.after(100, self._poll)

    def _build(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)
        ctk.CTkLabel(self, text="LAN QUIZ", font=ctk.CTkFont(size=30, weight="bold")).grid(row=0, column=0, padx=24, pady=(20, 2), sticky="w")
        ctk.CTkLabel(self, text="HOST DASHBOARD  ·  TCP JSON newline  ·  single player", text_color="#9aa4b2").grid(row=1, column=0, padx=26, pady=(0, 16), sticky="w")
        cards = ctk.CTkFrame(self, fg_color="transparent")
        cards.grid(row=2, column=0, sticky="nsew", padx=20, pady=4)
        cards.grid_columnconfigure((0, 1), weight=1)
        self.status = ctk.CTkLabel(cards, text="Server belum berjalan", anchor="w", font=ctk.CTkFont(size=17, weight="bold"))
        self.status.grid(row=0, column=0, columnspan=2, sticky="ew", padx=8, pady=8)
        self.start_server_btn = ctk.CTkButton(cards, text="Start Server", command=self.toggle_server)
        self.start_server_btn.grid(row=1, column=0, sticky="ew", padx=8, pady=8)
        self.start_quiz_btn = ctk.CTkButton(cards, text="Start Quiz", state="disabled", command=self.toggle_quiz)
        self.start_quiz_btn.grid(row=1, column=1, sticky="ew", padx=8, pady=8)
        self.player = ctk.CTkLabel(cards, text="Lobby: menunggu peserta", anchor="w")
        self.player.grid(row=2, column=0, columnspan=2, sticky="ew", padx=8, pady=8)
        self.score = ctk.CTkLabel(cards, text="Hasil: —", anchor="w")
        self.score.grid(row=3, column=0, columnspan=2, sticky="ew", padx=8, pady=8)
        ctk.CTkLabel(cards, text="Activity log", anchor="w", font=ctk.CTkFont(size=16, weight="bold")).grid(row=4, column=0, columnspan=2, sticky="ew", padx=8, pady=(18, 5))
        self.log_box = ctk.CTkTextbox(cards, height=260, wrap="word")
        self.log_box.grid(row=5, column=0, columnspan=2, sticky="nsew", padx=8, pady=5)
        cards.grid_rowconfigure(5, weight=1)

    def log(self, text):
        self.log_box.insert("end", f"[{time.strftime('%H:%M:%S')}] {text}\n")
        self.log_box.see("end")

    def start_server(self):
        if self.running:
            return
        try:
            questions = load_questions(Path(__file__).with_name("questions.json"))
        except Exception as exc:
            messagebox.showerror("Bank soal", f"Tidak bisa membaca questions.json: {exc}")
            return
        self.running = True
        self.started.clear()
        self.stopped.clear()
        self.quiz_running = False
        self.stop_reason = "STOPPED"
        self.start_server_btn.configure(text="Stop Server", state="normal")
        self.start_quiz_btn.configure(text="Start Quiz", state="disabled")
        self.player.configure(text="Lobby: menunggu peserta")
        self.score.configure(text="Hasil: —")
        self.status.configure(text="Memulai server…")
        self.log(f"Memulai server TCP pada port {PORT}")
        threading.Thread(target=self._serve, args=(questions,), daemon=True).start()

    def start_quiz(self):
        if not self.running or self.stopped.is_set() or self.quiz_running:
            return
        self.quiz_running = True
        self.started.set()
        self.start_quiz_btn.configure(text="Stop Quiz", state="normal")
        self.status.configure(text="Kuis sedang berjalan")
        self.log("Host memulai kuis")

    def toggle_server(self):
        if self.running:
            self.stop_server()
        else:
            self.start_server()

    def toggle_quiz(self):
        if self.quiz_running:
            self.stop_server("ABORTED")
        else:
            self.start_quiz()

    def stop_server(self, reason="STOPPED"):
        if not self.running or self.stopped.is_set():
            return
        self.stop_reason = reason
        self.stopped.set()
        self.status.configure(text="Membatalkan kuis…" if reason == "ABORTED" else "Menghentikan server…")
        self.start_server_btn.configure(state="disabled")
        self.start_quiz_btn.configure(state="disabled")

    def _close(self):
        self.stopped.set()
        self.destroy()

    def _check_stop(self):
        if self.stopped.is_set():
            raise SessionStopped()

    def _receive(self, reader, conn):
        # MessageReader preserves partial JSON lines across socket timeouts.
        while True:
            self._check_stop()
            try:
                msg = reader.read()
            except socket.timeout:
                continue
            except ProtocolError as exc:
                send_msg(conn, {"type": "ERROR", "message": str(exc)})
                continue
            self._check_stop()
            if msg is None:
                raise ConnectionError("Client memutus koneksi")
            return msg

    def _serve(self, questions):
        conn = None
        srv = None
        outcome = "Server berhenti"
        try:
            session = QuizSession(questions)
            srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.server_socket = srv
            srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            srv.bind((HOST, PORT))
            srv.listen(1)
            srv.settimeout(0.2)
            self.events.put(("listening", len(questions)))
            while conn is None:
                self._check_stop()
                try:
                    conn, addr = srv.accept()
                except socket.timeout:
                    continue
            srv.close()  # Only one client is admitted per session.
            conn.settimeout(0.2)
            self._check_stop()
            self.events.put(("log", f"Client terhubung dari {addr[0]}:{addr[1]}"))
            reader = MessageReader(conn)
            pid = None
            while pid is None:
                msg = self._receive(reader, conn)
                if msg.get("type") != "JOIN":
                    send_msg(conn, {"type": "ERROR", "message": "Kirim JOIN terlebih dahulu"})
                    continue
                try:
                    pid = session.add_player(msg.get("name"))
                except ValueError as exc:
                    send_msg(conn, {"type": "ERROR", "message": str(exc)})
                    continue
                send_msg(conn, {"type": "JOIN_OK", "player_id": pid, "status": "LOBBY"})
                self.events.put(("player", session.players[pid]["name"]))
            self.events.put(("ready", None))
            while not self.started.is_set():
                self._check_stop()
                # Monitor disconnects even while the host has not started.
                try:
                    msg = reader.read()
                except socket.timeout:
                    continue
                except ProtocolError as exc:
                    send_msg(conn, {"type": "ERROR", "message": str(exc)})
                    continue
                if msg is None:
                    raise ConnectionError("Client memutus koneksi di lobby")
                send_msg(conn, {"type": "ERROR", "message": "Tunggu host memulai kuis"})
            self._check_stop()
            session.start()
            send_msg(conn, {"type": "START_QUIZ", "total_questions": len(questions)})
            for qid in range(1, len(questions) + 1):
                self._check_stop()
                session.open_round(qid)
                send_msg(conn, session.question_message(qid))
                while not session.all_answered():
                    msg = self._receive(reader, conn)
                    if msg.get("type") != "ANSWER":
                        send_msg(conn, {"type": "ERROR", "message": "Tipe pesan tidak dikenal"})
                        continue
                    error = session.submit(pid, msg.get("question_id"), msg.get("answer"))
                    if error:
                        send_msg(conn, {"type": "ERROR", "message": error})
                result = session.close_round()[pid]
                send_msg(conn, result)
                self.events.put(("log", f"Soal {qid}: {'benar' if result['correct'] else 'salah'} · skor {result['score']}"))
                if self.stopped.wait(0.25):
                    raise SessionStopped()
            self._check_stop()
            session.finish()
            board = session.leaderboard()
            send_msg(conn, {"type": "FINAL_SCORE", "score": session.players[pid]["score"], "leaderboard": board})
            send_msg(conn, {"type": "END", "status": "FINISHED"})
            self.events.put(("score", f"{session.players[pid]['name']}: {session.players[pid]['score']} poin"))
            self.events.put(("log", "Kuis selesai"))
            outcome = "Kuis selesai · server berhenti"
        except SessionStopped:
            outcome = "Kuis dibatalkan oleh host" if self.stop_reason == "ABORTED" else "Server dihentikan oleh host"
            if conn:
                try:
                    send_msg(conn, {"type": "END", "status": self.stop_reason, "message": outcome})
                except OSError:
                    pass
            self.events.put(("log", outcome))
        except Exception as exc:
            outcome = f"Server berhenti: {exc}"
            self.events.put(("log", f"Server berhenti: {exc}"))
        finally:
            if conn:
                try: conn.close()
                except OSError: pass
            if srv:
                try: srv.close()
                except OSError: pass
            self.server_socket = None
            self.events.put(("finished", outcome))

    def _poll(self):
        while True:
            try: kind, data = self.events.get_nowait()
            except queue.Empty: break
            if kind == "log": self.log(data)
            elif kind == "player": self.player.configure(text=f"Lobby: {data} · terhubung")
            elif kind == "listening" and not self.stopped.is_set():
                self.status.configure(text=f"Menunggu client · TCP {PORT} · {data} soal")
            elif kind == "ready" and not self.stopped.is_set():
                self.start_quiz_btn.configure(state="normal")
                self.status.configure(text="Lobby siap · klik Start Quiz")
            elif kind == "score": self.score.configure(text=f"Hasil: {data}")
            elif kind == "finished":
                self.running = False
                self.quiz_running = False
                self.status.configure(text=data)
                self.player.configure(text="Lobby: tidak ada peserta terhubung")
                self.start_server_btn.configure(text="Start Server", state="normal")
                self.start_quiz_btn.configure(text="Start Quiz", state="disabled")
        self.after(100, self._poll)


if __name__ == "__main__":
    HostApp().mainloop()
