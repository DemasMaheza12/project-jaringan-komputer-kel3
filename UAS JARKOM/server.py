"""
LAN Quiz - SERVER (versi single user)
Jalankan : python server.py
Alur     : bind/listen/accept -> JOIN -> host tekan ENTER -> soal-jawaban-hasil
           -> FINAL_SCORE + END -> koneksi ditutup.
"""
import json
import socket
import time

from protocol import MessageReader, ProtocolError, send_msg
from quiz import QuizSession, load_questions

HOST = "0.0.0.0"            # semua interface (atau isi IP server, mis. 192.168.10.1)
PORT = 5000
QUESTIONS_FILE = "questions.json"
TIME_LIMIT = None           # detik per soal; None = tanpa batas waktu


def log(text: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {text}", flush=True)


def send(conn, msg: dict) -> None:
    send_msg(conn, msg)
    log(f"KIRIM  {json.dumps(msg, ensure_ascii=False)}")


def receive(reader, conn, deadline=None):
    """
    Baca satu pesan valid dari client.
    Return None jika deadline terlewati. Lempar ConnectionError bila client putus.
    Pesan rusak dibalas ERROR lalu server menunggu pesan berikutnya.
    """
    while True:
        if deadline is None:
            conn.settimeout(None)
        else:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return None
            conn.settimeout(remaining)
        try:
            msg = reader.read()
        except socket.timeout:
            return None
        except ProtocolError as e:
            send(conn, {"type": "ERROR", "message": str(e)})
            continue
        if msg is None:
            raise ConnectionError("Client memutus koneksi")
        log(f"TERIMA {json.dumps(msg, ensure_ascii=False)}")
        return msg


def lobby(conn, reader, session) -> int:
    """Tunggu JOIN yang valid, kembalikan player_id."""
    while True:
        msg = receive(reader, conn)
        if msg["type"] != "JOIN":
            send(conn, {"type": "ERROR", "message": "Kirim JOIN terlebih dahulu"})
            continue
        try:
            pid = session.add_player(msg.get("name"))
        except ValueError as e:
            send(conn, {"type": "ERROR", "message": str(e)})
            continue
        send(conn, {"type": "JOIN_OK", "player_id": pid, "status": "LOBBY"})
        return pid


def play(conn, reader, session, pid) -> None:
    total = len(session.questions)
    send(conn, {"type": "START_QUIZ", "total_questions": total})

    for qid in range(1, total + 1):
        session.open_round(qid)
        question = session.question_message(qid)
        if TIME_LIMIT:
            question["time_limit"] = TIME_LIMIT
        send(conn, question)

        deadline = time.monotonic() + TIME_LIMIT if TIME_LIMIT else None
        while not session.all_answered():
            msg = receive(reader, conn, deadline)
            if msg is None:
                log("Waktu ronde habis")
                break
            if msg["type"] != "ANSWER":
                send(conn, {"type": "ERROR",
                            "message": f"Tipe pesan tidak dikenal: {msg['type']}"})
                continue
            error = session.submit(pid, msg.get("question_id"), msg.get("answer"))
            if error:
                send(conn, {"type": "ERROR", "message": error})

        results = session.close_round()
        send(conn, results[pid])            # kunci jawaban baru dikirim di sini
        time.sleep(0.5)

    session.finish()
    board = session.leaderboard()
    send(conn, {"type": "FINAL_SCORE", "score": session.players[pid]["score"],
                "leaderboard": board})
    send(conn, {"type": "END", "status": "FINISHED"})


def main() -> None:
    session = QuizSession(load_questions(QUESTIONS_FILE))

    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)      # TCP
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((HOST, PORT))
    srv.listen(1)
    log(f"Server mendengarkan di {HOST}:{PORT}. Menunggu client...")

    conn, addr = srv.accept()
    log(f"Client terhubung dari {addr[0]}:{addr[1]}")
    reader = MessageReader(conn)

    try:
        pid = lobby(conn, reader, session)
        name = session.players[pid]["name"]
        log(f"Peserta '{name}' bergabung (player_id={pid})")
        input("\nTekan ENTER untuk memulai kuis...\n")
        session.start()
        play(conn, reader, session, pid)
        log("Kuis selesai.")
    except (ConnectionError, OSError) as e:
        log(f"Koneksi bermasalah: {e}")
    except KeyboardInterrupt:
        log("Dihentikan host.")
    finally:
        conn.close()
        srv.close()


if __name__ == "__main__":
    main()
