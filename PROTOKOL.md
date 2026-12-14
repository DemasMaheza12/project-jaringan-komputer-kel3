# Format Pesan Protokol LAN Quiz

Server dan client berkomunikasi lewat TCP port `5000`. Setiap pesan berupa satu objek JSON (UTF-8) yang diakhiri karakter newline (`\n`). Field `type` menentukan jenis pesan. Ukuran maksimal satu pesan 64 KB (`MAX_LINE` di `protocol.py`).

## Client → Server

| type | Field | Contoh |
| --- | --- | --- |
| `JOIN` | `name` | `{"type": "JOIN", "name": "Mell"}` |
| `ANSWER` | `question_id`, `answer` (A/B/C/D) | `{"type": "ANSWER", "question_id": 1, "answer": "B"}` |

## Server → Client

| type | Field | Contoh |
| --- | --- | --- |
| `JOIN_OK` | `player_id`, `status` | `{"type": "JOIN_OK", "player_id": 1, "status": "LOBBY"}` |
| `START_QUIZ` | `total_questions` | `{"type": "START_QUIZ", "total_questions": 5}` |
| `QUESTION` | `question_id`, `question`, `options` | `{"type": "QUESTION", "question_id": 1, "question": "...", "options": ["TCP", "UDP", "ARP", "ICMP"]}` |
| `RESULT` | `question_id`, `correct`, `correct_answer`, `score` | `{"type": "RESULT", "question_id": 1, "correct": true, "correct_answer": "B", "score": 100}` |
| `FINAL_SCORE` | `score`, `leaderboard` | `{"type": "FINAL_SCORE", "score": 400, "leaderboard": [...]}` |
| `END` | `status`, `message` (opsional) | `{"type": "END", "status": "FINISHED"}` |
| `ERROR` | `message` | `{"type": "ERROR", "message": "Kirim JOIN terlebih dahulu"}` |

## Urutan Pesan

1. Client terhubung ke `IP_SERVER:5000` (TCP three-way handshake).
2. Client → `JOIN`, server membalas `JOIN_OK` (status `LOBBY`).
3. Host menekan Enter, server mengirim `START_QUIZ`.
4. Untuk setiap soal: server → `QUESTION`, client → `ANSWER`, server → `RESULT`.
5. Setelah soal terakhir: server → `FINAL_SCORE`, lalu `END`, kemudian koneksi ditutup.

## Validasi di Sisi Server

| Kondisi | Balasan `ERROR` |
| --- | --- |
| Pesan pertama bukan `JOIN` | `Kirim JOIN terlebih dahulu` |
| Nama kosong atau lebih dari 20 karakter | `Nama harus 1-20 karakter` |
| Nama sudah dipakai | `Nama sudah dipakai` |
| Mengirim pesan sebelum host memulai kuis | `Tunggu host memulai kuis` |
| `question_id` tidak sama dengan soal aktif | `question_id tidak sesuai dengan soal aktif` |
| Menjawab dua kali untuk soal yang sama | `Jawaban untuk soal ini sudah dikirim` |
| Jawaban bukan A, B, C, atau D | `Jawaban harus salah satu dari A, B, C, D` |
| Pesan bukan JSON valid atau tanpa field `type` | `ProtocolError` dari `protocol.py` |

Setiap jawaban benar menambah skor 100 poin.
