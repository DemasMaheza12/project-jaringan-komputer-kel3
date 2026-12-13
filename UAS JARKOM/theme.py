"""
theme.py - SATU-SATUNYA tempat warna untuk client_tui.py dan server_tui.py.

Untuk mengganti warna, cukup ubah nilai hex di PALETTE di bawah ini
(format #rrggbb), simpan, lalu jalankan ulang programnya.
Jangan tambah atau hapus nama di sebelah kiri (bg, fg, ...), cukup ubah nilainya.
"""

PALETTE = {
    "background": "#000000",   # latar layar
    "teks"          : "#dfdfdf",   # teks utama
    "teksRedup"    : "#7e7e7e",   # teks redup dan garis bingkai
    "garis"         : "#474747",   # garis pemisah dan teks petunjuk di kolom input
    "aksen"         : "#aaaaaa",   # aksen: judul, skor, pilihan jawaban
    "terhubung"     : "#3984ca",   # status terhubung, pesan diterima
    "benar"         : "#86d342",   # jawaban benar, selesai
    "salah"         : "#d34040",   # jawaban salah, gagal
}
