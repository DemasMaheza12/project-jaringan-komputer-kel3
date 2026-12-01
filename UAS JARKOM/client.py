"""
LAN Quiz - CLIENT (terminal)
Jalankan : python client.py <IP_SERVER>
Contoh   : python client.py 192.168.10.1
"""
import socket
import sys

from protocol import MessageReader, ProtocolError, send_msg

PORT = 5000
LABELS = "ABCD"


def ask_answer() -> str:
    while True:
        answer = input("Jawabanmu (A/B/C/D): ").strip().upper()
        if answer in tuple(LABELS):
            return answer
        print("Masukkan salah satu dari A, B, C, atau D.")


def show_question(msg: dict) -> None:
    print(f"\n--- Soal {msg['question_id']} ---")
    print(msg["question"])
    for label, option in zip(LABELS, msg["options"]):
        print(f"  {label}. {option}")
    if "time_limit" in msg:
        print(f"(Batas waktu: {msg['time_limit']} detik)")


def main() -> None:
    ip = sys.argv[1] if len(sys.argv) > 1 else input("IP server: ").strip()
    name = input("Nama pemain: ").strip()

    try:
        sock = socket.create_connection((ip, PORT), timeout=5)     # TCP connect
    except OSError as e:
        print(f"Gagal terhubung ke {ip}:{PORT} ({e}).")
        print("Cek: server sudah jalan? IP benar? kabel/ping OK? port 5000 diizinkan firewall?")
        return
    sock.settimeout(None)
    print(f"Terhubung ke {ip}:{PORT}")

    reader = MessageReader(sock)
    joined = False
    try:
        send_msg(sock, {"type": "JOIN", "name": name})
        while True:
            try:
                msg = reader.read()
            except ProtocolError as e:
                print(f"[Pesan tidak valid dari server: {e}]")
                continue
            if msg is None:
                print("Server menutup koneksi.")
                break

            t = msg["type"]
            if t == "JOIN_OK":
                joined = True
                print(f"Berhasil bergabung (player_id={msg['player_id']}). "
                      f"Menunggu host memulai kuis...")
            elif t == "START_QUIZ":
                print(f"\nKuis dimulai! Total {msg['total_questions']} soal.")
            elif t == "QUESTION":
                show_question(msg)
                send_msg(sock, {"type": "ANSWER", "question_id": msg["question_id"],
                                "answer": ask_answer()})
                print("Jawaban terkirim, menunggu hasil...")
            elif t == "RESULT":
                status = "BENAR" if msg["correct"] else "SALAH / tidak menjawab"
                print(f"Hasil soal {msg['question_id']}: {status}. "
                      f"Jawaban benar: {msg['correct_answer']}. Skor: {msg['score']}")
            elif t == "FINAL_SCORE":
                print(f"\n===== SKOR AKHIR: {msg['score']} =====")
                for row in msg["leaderboard"]:
                    print(f"  #{row['rank']}  {row['name']}  {row['score']}")
            elif t == "END":
                print("\nKuis selesai. Terima kasih!")
                break
            elif t == "ERROR":
                print(f"[ERROR dari server] {msg.get('message')}")
                if not joined:                       # JOIN ditolak: coba nama lain
                    name = input("Nama pemain: ").strip()
                    send_msg(sock, {"type": "JOIN", "name": name})
            else:
                print(f"[Pesan tidak dikenal: {t}]")
    except (ConnectionError, OSError) as e:
        print(f"Koneksi terputus: {e}")
    except KeyboardInterrupt:
        print("\nKeluar.")
    finally:
        sock.close()


if __name__ == "__main__":
    main()
