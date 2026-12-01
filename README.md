# project-jaringan-komputer-kel3
# LAN Quiz Application

**Multiplayer Quiz over LAN using TCP Socket Programming**

Project UAS mata kuliah Jaringan Komputer yang mengadaptasi konsep kuis interaktif seperti Quizizz ke dalam aplikasi client-server berbasis Python. Aplikasi dirancang agar beberapa peserta dapat mengikuti kuis melalui jaringan lokal (LAN) Ethernet tanpa memerlukan koneksi internet.

> **Project status:** Planning / Pre-implementation. Fitur, struktur kode, konfigurasi, dan prosedur penggunaan di bawah merupakan rancangan pengembangan, bukan hasil implementasi yang sudah teruji.

## Tujuan Project

- Menerapkan socket programming dengan protokol TCP secara langsung.
- Memahami komunikasi client-server, TCP three-way handshake, IP address, dan port.
- Mengelola beberapa koneksi client secara bersamaan menggunakan multithreading.
- Mengimplementasikan pertukaran soal, jawaban, dan skor melalui LAN.
- Membuktikan komunikasi antarperangkat menggunakan kabel Ethernet hasil praktikum.

## Fitur Aplikasi

### Minimum Viable Product (MVP)

- [ ] Server TCP dan client berbasis terminal (CLI).
- [ ] Multi-client, registrasi nama peserta, dan lobby.
- [ ] Kontrol host untuk memulai kuis dan menutup ronde.
- [ ] Pengiriman soal pilihan ganda ke seluruh peserta.
- [ ] Pengiriman dan validasi jawaban peserta.
- [ ] Koreksi otomatis, skor sementara, dan leaderboard akhir.
- [ ] Penanganan jawaban duplikat dan koneksi terputus.

### Pengembangan Tambahan

- [ ] GUI host dan client menggunakan Tkinter.
- [ ] Timer setiap pertanyaan.
- [ ] Pengaturan bank soal dan riwayat hasil kuis.
- [ ] Dukungan beberapa sesi kuis.

## Tech Stack

| Teknologi | Kegunaan |
| --- | --- |
| Python 3 | Bahasa pemrograman utama |
| `socket` | Komunikasi client-server melalui TCP |
| `threading` | Penanganan beberapa client dan sinkronisasi state |
| `json` | Pertukaran data dan penyimpanan bank soal |
| `time` | Timer kuis (opsional) |
| Tkinter | Antarmuka desktop (opsional) |
| Wireshark | Analisis paket jaringan (opsional, direkomendasikan) |
| Git & GitHub | Kolaborasi dan version control |

MVP menggunakan library standar Python tanpa REST API, framework web, database, atau layanan cloud.

## Arsitektur dan Topologi Jaringan

Aplikasi menggunakan arsitektur **single-server, multi-client**. Server juga berfungsi sebagai host yang mengendalikan sesi kuis, menyimpan kunci jawaban, dan menghitung skor. Client hanya menampilkan soal, mengirim jawaban, dan menerima hasil dari server.

Topologi target adalah **star topology** melalui Ethernet switch. Pengujian minimum menggunakan dua laptop, baik melalui switch maupun koneksi Ethernet langsung jika perangkat mendukungnya.

```mermaid
flowchart TD
    S["Server + Host<br/>192.168.10.1:5000"] <-->|Ethernet| SW[LAN Switch]
    SW <-->|Ethernet| C1["Client 1<br/>192.168.10.2"]
    SW <-->|Ethernet| C2["Client 2<br/>192.168.10.3"]
    SW <-->|Ethernet| C3["Client 3<br/>192.168.10.4"]
```

### Contoh Konfigurasi Jaringan

| Perangkat | IPv4 | Port |
| --- | --- | --- |
| Server / Host | `192.168.10.1/24` | `5000/TCP` (listen) |
| Client 1 | `192.168.10.2/24` | Port sumber otomatis |
| Client 2 | `192.168.10.3/24` | Port sumber otomatis |
| Client 3 | `192.168.10.4/24` | Port sumber otomatis |

- Subnet mask: `255.255.255.0`.
- Server tujuan: `192.168.10.1:5000`.
- Gateway dan DNS tidak diperlukan pada LAN terisolasi.
- Gunakan kabel LAN hasil praktikum; siapkan switch atau adaptor USB–Ethernet jika diperlukan.
- Izinkan koneksi TCP port 5000 pada firewall jaringan privat tanpa menonaktifkan firewall secara keseluruhan.

Alamat IP dan port tersebut merupakan usulan konfigurasi, bukan konfigurasi yang sudah diuji. Wi-Fi dan localhost tidak menggantikan pengujian wajib melalui kabel Ethernet pada minimal dua perangkat.

## Alur Komunikasi Client-Server

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server / Host
    C->>S: SYN
    S-->>C: SYN-ACK
    C->>S: ACK
    C->>S: JOIN (nama peserta)
    S-->>C: JOIN_OK (player_id, status)
    Note over C,S: Menunggu di lobby
    Note over S: Host memulai kuis
    S-->>C: START_QUIZ
    loop Setiap pertanyaan
        S-->>C: QUESTION
        C->>S: ANSWER
        Note over S: Validasi jawaban dan tutup ronde
        S-->>C: RESULT (koreksi dan skor)
    end
    S-->>C: FINAL_SCORE (leaderboard)
    S-->>C: END
    Note over C,S: Penutupan koneksi TCP secara tertib
```

TCP three-way handshake terjadi secara otomatis melalui sistem operasi ketika client memanggil `connect()`. Server menggunakan `bind()`, `listen()`, dan `accept()` untuk menerima koneksi. Pesan yang ditujukan kepada seluruh peserta dikirim melalui masing-masing socket TCP, bukan menggunakan IP broadcast.

Server mengelola state sesi (`LOBBY → RUNNING → FINISHED`), menolak join baru saat kuis berjalan, dan memastikan peserta tidak menjawab soal yang sama lebih dari satu kali. Koreksi dibagikan setelah ronde ditutup. Jika timer belum tersedia, host dapat menutup ronde agar sesi tidak macet.

## Application Protocol

Data dirancang menggunakan JSON ber-encoding UTF-8 dengan delimiter newline (`\n`). Setiap baris merupakan satu pesan JSON. Karena TCP adalah byte stream, penerima harus menggunakan buffer untuk memisahkan pesan lengkap; satu `recv()` tidak selalu berisi tepat satu pesan.

| Message type | Arah | Fungsi |
| --- | --- | --- |
| `JOIN` | Client → Server | Mengirim nama peserta |
| `JOIN_OK` | Server → Client | Konfirmasi join dan ID peserta |
| `START_QUIZ` | Server → Client | Memulai sesi kuis |
| `QUESTION` | Server → Client | Mengirim soal dan pilihan jawaban |
| `ANSWER` | Client → Server | Mengirim ID soal dan pilihan jawaban |
| `RESULT` | Server → Client | Mengirim koreksi dan skor sementara |
| `FINAL_SCORE` | Server → Client | Mengirim skor akhir dan leaderboard |
| `ERROR` | Server → Client | Menginformasikan kesalahan |
| `END` | Server → Client | Mengakhiri sesi |

Contoh pertukaran pesan:

```json
{"type":"JOIN","name":"Andi"}
```

```json
{"type":"QUESTION","question_id":1,"question":"Protokol andal?","options":["TCP","UDP","ARP","ICMP"]}
```

```json
{"type":"ANSWER","question_id":1,"answer":"A"}
```

```json
{"type":"RESULT","question_id":1,"correct":true,"correct_answer":"A","score":100}
```

Usulan aturan kuis: satu sesi berisi 5–10 soal, empat opsi A–D, jawaban benar bernilai 100 poin, dan jawaban salah bernilai 0. Skor dihitung oleh server; kunci jawaban tidak dikirim sebelum ronde ditutup. Aturan final disepakati oleh tim.

## Struktur Repository (Rencana)

```text
LAN-Quiz-Application/
├── server.py          # TCP server, lobby, dan kontrol host
├── client.py          # TCP client dan interaksi peserta
├── protocol.py        # Framing JSON dan validasi dasar
├── quiz.py            # State kuis, scoring, dan leaderboard
├── questions.json     # Bank soal dan kunci jawaban (server saja)
├── gui_server.py      # GUI host (opsional)
├── gui_client.py      # GUI peserta (opsional)
├── tests/             # Pengujian protokol dan logika
├── captures/          # Bukti analisis jaringan
└── README.md          # Dokumentasi project
```

## Cara Menjalankan (Rencana)

Panduan berikut merupakan target penggunaan setelah modul CLI tersedia. Perintah belum diuji dan akan diperbarui mengikuti implementasi aktual.

**Persiapan:** Python 3 pada server dan client, minimal dua laptop, kabel Ethernet hasil praktikum, serta switch/adaptor apabila dibutuhkan. Konfigurasikan IPv4 sesuai topologi di atas dan pastikan port server dapat diakses melalui Ethernet.

1. Clone repository melalui menu **Code** di GitHub, atau unduh source code, kemudian buka terminal di folder project.
2. Pada laptop server, pastikan `questions.json` tersedia dan jalankan:

   ```bash
   python server.py
   ```

3. Pada laptop peserta, jalankan:

   ```bash
   python client.py
   ```

4. Atur client agar terhubung ke IP server `192.168.10.1` dan port `5000` menggunakan konfigurasi yang disediakan oleh implementasi nantinya, lalu masukkan nama peserta.
5. Tunggu di lobby. Host memulai kuis, peserta menjawab soal, dan server menampilkan hasil akhir.

Pengujian awal boleh dilakukan melalui localhost (`127.0.0.1`), tetapi demonstrasi UAS wajib menggunakan perangkat fisik yang berbeda dan terhubung melalui Ethernet.

## Team Members & Responsibilities

| Anggota | Role | Tanggung jawab | Modul utama |
| --- | --- | --- | --- |
| Anggota 1 — isi nama | Server & Network Backend | Socket server, threading, lobby, kontrol host, integrasi logika kuis | `server.py` |
| Anggota 2 — isi nama | Client & Protocol | Koneksi client, input jawaban, penerimaan soal, framing dan validasi JSON | `client.py`, `protocol.py` |
| Anggota 3 — isi nama | Quiz Logic & UI | Bank soal, state ronde, koreksi, scoring, leaderboard, GUI opsional | `quiz.py`, `questions.json`, `gui_server.py`, `gui_client.py` |
| Anggota 4 — isi nama | Network Testing, QA & Documentation | Ethernet, konfigurasi IP, pengujian, analisis paket, koordinasi laporan dan video | `tests/`, `captures/`, `README.md` |

Seluruh anggota bertanggung jawab memahami alur komunikasi TCP, melakukan integrasi, review kode, pengujian, dan berkontribusi terhadap dokumentasi akhir.

## Development Roadmap

| Tahap | Target | PIC |
| --- | --- | --- |
| 1. Planning | Sepakati fitur, kontrak pesan dan struktur repository | Semua |
| 2. Basic TCP | Komunikasi server-client melalui terminal | Anggota 1–2 |
| 3. Physical LAN | Uji minimal dua laptop melalui kabel Ethernet | Anggota 4 + 1–2 |
| 4. Multi-client | Threading, join, lobby, dan start quiz | Anggota 1–2 |
| 5. Quiz Logic | Soal, validasi, koreksi, skor dan leaderboard | Anggota 3 + 1–2 |
| 6. GUI (opsional) | Antarmuka host dan peserta, timer jika diperlukan | Anggota 3 + 2 |
| 7. Testing | Uji fungsi aplikasi dan karakteristik TCP | Semua, dikoordinasikan anggota 4 |
| 8. Finalization | README, laporan PDF, video dan pengumpulan LMS | Semua |

### Collaboration Workflow

Gunakan branch per fitur, commit perubahan secara teratur, lalu lakukan pull request dan review sebelum merge ke `main`. Contoh nama branch: `feature/server`, `feature/client-protocol`, `feature/quiz-logic`, dan `test/network`. Anggota 1 dan 2 menyepakati kontrak pesan bersama sebelum integrasi. Anggota 3 mengintegrasikan logika kuis dengan server, sementara anggota 4 menyiapkan pengujian sejak awal.

## Testing & Network Analysis

| Skenario pengujian | Hasil yang diharapkan | Status |
| --- | --- | --- |
| Koneksi dua laptop melalui Ethernet | Client dapat terhubung dan masuk lobby | Belum diuji |
| Multi-client | Semua peserta menerima soal | Belum diuji |
| Jawaban benar dan salah | Skor dihitung sesuai aturan | Belum diuji |
| Jawaban duplikat atau ID soal salah | Ditolak tanpa penambahan skor | Belum diuji |
| Client disconnect | Server tetap berjalan dan ronde tidak macet | Belum diuji |
| Framing TCP | Pesan terpotong atau tergabung tetap diproses dengan benar | Belum diuji |
| Final score | Leaderboard sesuai skor peserta | Belum diuji |
| Karakteristik TCP | Urutan data dan pertukaran pesan dapat diamati | Belum diuji |

### Wireshark (Opsional)

Lakukan capture pada interface Ethernet server sebelum client terhubung. Gunakan display filter:

```text
tcp.port == 5000
```

Amati SYN, SYN-ACK, ACK, pertukaran pesan dengan Follow TCP Stream, dan penutupan koneksi normal (FIN/ACK). Simpan log, screenshot, dan capture yang relevan setelah pengujian. Karena rancangan tidak menggunakan TLS, gunakan data peserta uji yang tidak sensitif.

## Dokumentasi dan Demonstrasi UAS

- [ ] Source code tersedia di repository dan dapat diakses dosen.
- [ ] Pengujian pada minimal dua laptop menggunakan Ethernet hasil praktikum.
- [ ] Bukti dan analisis pengujian komunikasi jaringan.
- [ ] Video demonstrasi YouTube maksimal 10 menit.
- [ ] Laporan akhir PDF berisi tautan source code dan video, dikumpulkan melalui LMS.

Video akan mencakup ide aplikasi, arsitektur dan topologi, implementasi socket programming, demonstrasi LAN, serta hasil pengujian. Wireshark merupakan alat bantu opsional, bukan syarat wajib.

**Demo video:** belum tersedia.  
**Laporan akhir:** belum tersedia.

---

Dikembangkan sebagai project kelompok UAS Jaringan Komputer dengan fokus pada implementasi TCP socket dan komunikasi melalui jaringan LAN Ethernet.
