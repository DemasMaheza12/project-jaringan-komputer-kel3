"""LAN Quiz player GUI. Requires protocol.py from the CLI project."""
import queue
import socket
import threading
import tkinter as tk
from tkinter import messagebox

import customtkinter as ctk

from protocol import MessageReader, ProtocolError, send_msg

PORT = 5000
LABELS = "ABCD"


class ClientApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("LAN Quiz · Player")
        self.geometry("720x580")
        self.minsize(620, 500)
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
        self.events = queue.Queue()
        self.sock = None
        self.busy = False
        self.score = 0
        self.total = 0
        self.terminal = False
        self.outgoing = queue.Queue()
        self.question_id = None
        self.answer_var = tk.StringVar(value="")
        self._build()
        self.protocol("WM_DELETE_WINDOW", self._close)
        self.after(100, self._poll)

    def _build(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(self, text="LAN QUIZ", font=ctk.CTkFont(size=30, weight="bold")).grid(row=0, column=0, padx=28, pady=(24, 3), sticky="w")
        self.pages = ctk.CTkFrame(self)
        self.pages.grid(row=1, column=0, padx=24, pady=18, sticky="nsew")
        self.pages.grid_columnconfigure(0, weight=1)
        self.join_page = ctk.CTkFrame(self.pages, fg_color="transparent")
        self.join_page.grid(row=0, column=0, sticky="nsew", padx=24, pady=24)
        ctk.CTkLabel(self.join_page, text="Bergabung ke kuis", font=ctk.CTkFont(size=22, weight="bold")).grid(row=0, column=0, sticky="w", pady=(8, 18))
        ctk.CTkLabel(self.join_page, text="Nama pemain").grid(row=1, column=0, sticky="w")
        self.name_entry = ctk.CTkEntry(self.join_page, placeholder_text="Nama (maks. 20 karakter)")
        self.name_entry.grid(row=2, column=0, sticky="ew", pady=(4, 14))
        ctk.CTkLabel(self.join_page, text="IP server").grid(row=3, column=0, sticky="w")
        self.ip_entry = ctk.CTkEntry(self.join_page, placeholder_text="Contoh: 192.168.10.1")
        self.ip_entry.grid(row=4, column=0, sticky="ew", pady=(4, 14))
        self.ip_entry.insert(0, "127.0.0.1")
        self.join_btn = ctk.CTkButton(self.join_page, text="Join Quiz", command=self.join)
        self.join_btn.grid(row=5, column=0, sticky="ew", pady=6)
        self.info = ctk.CTkLabel(self.join_page, text="TCP port 5000", text_color="#9aa4b2")
        self.info.grid(row=6, column=0, sticky="w", pady=12)
        self.quiz_page = ctk.CTkFrame(self.pages, fg_color="transparent")
        self.quiz_page.grid(row=0, column=0, sticky="nsew", padx=24, pady=24)
        self.quiz_page.grid_columnconfigure(0, weight=1)
        self.join_page.grid_columnconfigure(0, weight=1)
        self.progress_label = ctk.CTkLabel(self.quiz_page, text="Menunggu host memulai…", anchor="w")
        self.progress_label.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        self.progress = ctk.CTkProgressBar(self.quiz_page)
        self.progress.set(0)
        self.progress.grid(row=1, column=0, sticky="ew", pady=(0, 22))
        self.question_label = ctk.CTkLabel(self.quiz_page, text="", wraplength=590, justify="left", anchor="w", font=ctk.CTkFont(size=20, weight="bold"))
        self.question_label.grid(row=2, column=0, sticky="ew", pady=10)
        self.options_frame = ctk.CTkFrame(self.quiz_page, fg_color="transparent")
        self.options_frame.grid(row=3, column=0, sticky="ew")
        for i, label in enumerate(LABELS):
            rb = ctk.CTkRadioButton(self.options_frame, text=f"{label}.", variable=self.answer_var, value=label)
            rb.grid(row=i, column=0, sticky="w", padx=6, pady=8)
            setattr(self, f"option_{label}", ctk.CTkLabel(self.options_frame, text="", anchor="w", wraplength=520))
            getattr(self, f"option_{label}").grid(row=i, column=1, sticky="ew", padx=8, pady=8)
        self.options_frame.grid_columnconfigure(1, weight=1)
        self.submit_btn = ctk.CTkButton(self.quiz_page, text="Kirim Jawaban", command=self.submit, state="disabled")
        self.submit_btn.grid(row=4, column=0, sticky="ew", pady=(18, 8))
        self.result_label = ctk.CTkLabel(self.quiz_page, text="", anchor="w", wraplength=590)
        self.result_label.grid(row=5, column=0, sticky="ew", pady=8)
        self.rejoin_btn = ctk.CTkButton(self.quiz_page, text="Kembali ke jalan yang benar", command=self.back_to_join)
        self.rejoin_btn.grid(row=6, column=0, sticky="ew", pady=8)
        self.rejoin_btn.grid_remove()
        self._hide_answers()
        self.quiz_page.grid_remove()

    def _hide_answers(self):
        self.question_id = None
        self.answer_var.set("")
        self.options_frame.grid_remove()
        self.submit_btn.configure(state="disabled")
        self.submit_btn.grid_remove()

    def _close(self):
        if self.sock:
            try:
                self.sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            self.sock.close()
        self.destroy()

    def back_to_join(self):
        if self.busy:
            return
        self.quiz_page.grid_remove()
        self.join_page.grid()
        self.join_btn.configure(state="normal")
        self.info.configure(text="TCP port 5000 · siap bergabung lagi")

    def join(self):
        if self.busy: return
        name, ip = self.name_entry.get().strip(), self.ip_entry.get().strip()
        if not name or len(name) > 20 or not ip:
            messagebox.showwarning("Data belum lengkap", "Isi nama (1–20 karakter) dan IP server.")
            return
        self.busy = True
        self.terminal = False
        self.score = 0
        self.total = 0
        self.outgoing = queue.Queue()
        self._hide_answers()
        self.rejoin_btn.grid_remove()
        self.progress.set(0)
        self.question_label.configure(text="")
        self.result_label.configure(text="")
        self.join_btn.configure(state="disabled")
        self.info.configure(text="Menghubungkan…")
        threading.Thread(target=self._connect, args=(name, ip), daemon=True).start()

    def _connect(self, name, ip):
        sock = None
        try:
            sock = socket.create_connection((ip, PORT), timeout=5)
            sock.settimeout(0.2)
            self.sock = sock
            send_msg(sock, {"type": "JOIN", "name": name})
            self.events.put(("connected", None))
            reader = MessageReader(sock)
            joined = False
            while True:
                try:
                    pending = self.outgoing.get_nowait()
                except queue.Empty:
                    pending = None
                if pending:
                    send_msg(sock, pending)
                try: msg = reader.read()
                except socket.timeout:
                    continue
                except ProtocolError as exc:
                    self.events.put(("error", f"Pesan server tidak valid: {exc}"))
                    continue
                if msg is None:
                    return
                self.events.put(("message", msg))
                if msg["type"] == "JOIN_OK":
                    joined = True
                if msg["type"] == "ERROR" and not joined:
                    return
                if msg["type"] == "END":
                    return
        except (OSError, ConnectionError) as exc:
            self.events.put(("connect_error", str(exc)))
        finally:
            if sock:
                sock.close()
            self.events.put(("closed", None))

    def submit(self):
        answer = self.answer_var.get()
        if not answer or self.question_id is None or self.submit_btn.cget("state") == "disabled":
            return
        self.outgoing.put({"type": "ANSWER", "question_id": self.question_id, "answer": answer})
        self.submit_btn.configure(state="disabled")
        self.result_label.configure(text="Mengirim jawaban · menunggu hasil…")

    def _handle(self, msg):
        kind = msg.get("type")
        if kind == "JOIN_OK":
            self._hide_answers()
            self.join_page.grid_remove(); self.quiz_page.grid()
            self.progress_label.configure(text="Lobby · menunggu host memulai kuis…")
        elif kind == "START_QUIZ":
            self._hide_answers()
            self.total = msg.get("total_questions", 0)
            self.progress_label.configure(text=f"Kuis dimulai · 0/{self.total} soal")
        elif kind == "QUESTION":
            self.options_frame.grid()
            self.submit_btn.grid()
            self.question_id = msg["question_id"]
            self.answer_var.set("")
            self.question_label.configure(text=msg["question"])
            for label, option in zip(LABELS, msg["options"]):
                getattr(self, f"option_{label}").configure(text=option)
            self.progress_label.configure(text=f"Soal {self.question_id}/{self.total} · Skor {getattr(self, 'score', 0)}")
            self.progress.set((self.question_id - 1) / max(self.total, 1))
            self.result_label.configure(text="")
            self.submit_btn.configure(state="normal")
        elif kind == "RESULT":
            self._hide_answers()
            self.score = msg["score"]
            status = "Benar!" if msg["correct"] else f"Belum tepat · jawaban benar {msg['correct_answer']}"
            self.result_label.configure(text=f"{status} · skor {self.score}")
            self.progress.set(msg["question_id"] / max(getattr(self, "total", 1), 1))
        elif kind == "FINAL_SCORE":
            self.terminal = True
            self._hide_answers()
            self.progress_label.configure(text="Kuis selesai")
            rows = "\n".join(f"#{row['rank']}  {row['name']} — {row['score']} poin" for row in msg.get("leaderboard", []))
            self.question_label.configure(text=f"Skor akhir: {msg['score']} poin")
            self.result_label.configure(text=rows)
            self.submit_btn.configure(state="disabled")
        elif kind == "END":
            self._hide_answers()
            if msg.get("status") != "FINISHED":
                self.progress_label.configure(text="Kuis dibatalkan" if msg.get("status") == "ABORTED" else "Server dihentikan")
                self.question_label.configure(text=f"Skor sementara: {self.score} poin")
                self.result_label.configure(text=msg.get("message", "Sesi dihentikan oleh host"))
            elif not self.terminal:
                self.progress_label.configure(text="Kuis selesai")
            self.terminal = True
        elif kind == "ERROR":
            if self.join_page.winfo_ismapped():
                self.info.configure(text=msg.get("message", "Join ditolak"))
                self.info.configure(text=msg.get("message", "Join ditolak") + " · silakan coba lagi")
            else:
                self.result_label.configure(text=msg.get("message", "Terjadi kesalahan"))
                if self.question_id is not None:
                    self.submit_btn.configure(state="normal")

    def _poll(self):
        while True:
            try: kind, data = self.events.get_nowait()
            except queue.Empty: break
            if kind == "connected": self.info.configure(text="Terhubung · menunggu konfirmasi host")
            elif kind == "message": self._handle(data)
            elif kind == "error": self.info.configure(text=data)
            elif kind == "connect_error":
                self.info.configure(text=f"Koneksi bermasalah: {data}")
            elif kind == "closed":
                self.busy = False
                self.sock = None
                self._hide_answers()
                self.join_btn.configure(state="normal")
                if self.quiz_page.winfo_ismapped():
                    self.rejoin_btn.grid()
                    if not self.terminal:
                        self.progress_label.configure(text="Koneksi terputus")
                        self.question_label.configure(text=f"Skor sementara: {self.score} poin")
                        self.result_label.configure(text="Koneksi ke server ditutup. Silakan bergabung lagi.")
                else:
                    self.info.configure(text=self.info.cget("text") + " · koneksi ditutup")
        self.after(100, self._poll)


if __name__ == "__main__":
    ClientApp().mainloop()
