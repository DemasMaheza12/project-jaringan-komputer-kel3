"""
protocol.py - Framing pesan JSON newline-delimited di atas TCP.

TCP adalah byte stream: satu recv() bisa berisi sebagian pesan atau beberapa
pesan sekaligus. Karena itu setiap pesan diakhiri "\n", dan penerima menyimpan
buffer sampai satu baris lengkap diterima.
"""
import json

MAX_LINE = 64 * 1024        # batas ukuran satu pesan (byte)


class ProtocolError(Exception):
    """Pesan diterima utuh, tetapi isinya tidak valid (JSON rusak, tanpa 'type')."""


def encode(msg: dict) -> bytes:
    return (json.dumps(msg, ensure_ascii=False) + "\n").encode("utf-8")


def decode(line: bytes) -> dict:
    try:
        msg = json.loads(line.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise ProtocolError("Pesan bukan JSON yang valid")
    if not isinstance(msg, dict) or not isinstance(msg.get("type"), str):
        raise ProtocolError("Pesan harus berupa objek JSON dengan field 'type'")
    return msg


def send_msg(sock, msg: dict) -> None:
    """Kirim satu pesan. sendall() memastikan seluruh byte terkirim."""
    sock.sendall(encode(msg))


class MessageReader:
    """Membaca pesan lengkap dari socket, menyimpan sisa byte di buffer."""

    def __init__(self, sock):
        self.sock = sock
        self.buf = b""

    def read(self):
        """
        Mengembalikan satu pesan (dict), atau None jika koneksi ditutup.
        Dapat melempar socket.timeout (bila socket punya timeout) dan
        ProtocolError (pesan tidak valid; pesan berikutnya tetap bisa dibaca).
        """
        while True:
            if b"\n" in self.buf:
                line, self.buf = self.buf.split(b"\n", 1)
                if not line.strip():
                    continue                      # abaikan baris kosong
                return decode(line)
            if len(self.buf) > MAX_LINE:
                raise ConnectionError("Pesan terlalu besar")
            chunk = self.sock.recv(4096)
            if not chunk:
                return None                       # koneksi ditutup lawan
            self.buf += chunk
