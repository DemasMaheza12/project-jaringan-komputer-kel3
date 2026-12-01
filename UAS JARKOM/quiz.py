"""
quiz.py - Logika kuis (tanpa kode jaringan).

State sesi : LOBBY -> RUNNING -> FINISHED
State ronde: OPEN -> CLOSED
Kunci jawaban dan skor hanya ada di server; client tidak menentukan skor.
"""
import json

POINTS_PER_CORRECT = 100
VALID_ANSWERS = ("A", "B", "C", "D")
MAX_NAME_LEN = 20


def load_questions(path: str) -> list:
    with open(path, encoding="utf-8") as f:
        questions = json.load(f)
    if not questions:
        raise ValueError("Bank soal kosong")
    for i, q in enumerate(questions, 1):
        if len(q.get("options", [])) != 4 or q.get("answer") not in VALID_ANSWERS:
            raise ValueError(f"Soal nomor {i} tidak valid (harus 4 opsi dan answer A-D)")
    return questions


class QuizSession:
    def __init__(self, questions: list):
        self.questions = questions
        self.state = "LOBBY"
        self.players = {}          # player_id -> {"name": str, "score": int}
        self._next_id = 1
        self.current = None        # question_id aktif (mulai dari 1)
        self.round_state = "CLOSED"
        self.answered = {}         # player_id -> jawaban pada ronde aktif

    # ---------- lobby ----------
    def add_player(self, name) -> int:
        if self.state != "LOBBY":
            raise ValueError("Kuis sudah dimulai, tidak bisa bergabung")
        if not isinstance(name, str) or not (1 <= len(name.strip()) <= MAX_NAME_LEN):
            raise ValueError(f"Nama harus 1-{MAX_NAME_LEN} karakter")
        name = name.strip()
        if any(p["name"].lower() == name.lower() for p in self.players.values()):
            raise ValueError("Nama sudah dipakai")
        pid = self._next_id
        self._next_id += 1
        self.players[pid] = {"name": name, "score": 0}
        return pid

    def remove_player(self, pid: int) -> None:
        self.players.pop(pid, None)
        self.answered.pop(pid, None)

    def start(self) -> None:
        if not self.players:
            raise ValueError("Belum ada peserta")
        self.state = "RUNNING"

    def finish(self) -> None:
        self.state = "FINISHED"

    # ---------- ronde ----------
    def question_message(self, qid: int) -> dict:
        """Pesan QUESTION untuk client (TANPA kunci jawaban)."""
        q = self.questions[qid - 1]
        return {"type": "QUESTION", "question_id": qid,
                "question": q["question"], "options": q["options"]}

    def open_round(self, qid: int) -> None:
        self.current = qid
        self.round_state = "OPEN"
        self.answered = {}

    def submit(self, pid: int, qid, answer):
        """Validasi jawaban. Mengembalikan None bila diterima, atau teks error."""
        if self.round_state != "OPEN":
            return "Ronde sudah ditutup"
        if qid != self.current:
            return "question_id tidak sesuai dengan soal aktif"
        if pid in self.answered:
            return "Jawaban untuk soal ini sudah dikirim"
        answer = str(answer).strip().upper()
        if answer not in VALID_ANSWERS:
            return "Jawaban harus salah satu dari A, B, C, D"
        self.answered[pid] = answer
        return None

    def all_answered(self) -> bool:
        return all(pid in self.answered for pid in self.players)

    def close_round(self) -> dict:
        """Tutup ronde, koreksi, update skor. Return {player_id: pesan RESULT}."""
        self.round_state = "CLOSED"
        correct_answer = self.questions[self.current - 1]["answer"]
        results = {}
        for pid, p in self.players.items():
            correct = self.answered.get(pid) == correct_answer
            if correct:
                p["score"] += POINTS_PER_CORRECT
            results[pid] = {"type": "RESULT", "question_id": self.current,
                            "correct": correct, "correct_answer": correct_answer,
                            "score": p["score"]}
        return results

    # ---------- hasil ----------
    def leaderboard(self) -> list:
        """Urut skor tertinggi; skor sama berbagi peringkat."""
        rows = sorted(((p["name"], p["score"]) for p in self.players.values()),
                      key=lambda r: -r[1])
        board = []
        for i, (name, score) in enumerate(rows):
            rank = board[-1]["rank"] if board and board[-1]["score"] == score else i + 1
            board.append({"rank": rank, "name": name, "score": score})
        return board
