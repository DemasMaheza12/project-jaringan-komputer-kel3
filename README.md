# project-jaringan-komputer-kel3
# LAN Quiz Application

**Client-Server Quiz over LAN using TCP Socket Programming**

![Python](https://img.shields.io/badge/Python-3-3776AB?logo=python&logoColor=white)
![Protocol](https://img.shields.io/badge/Protocol-TCP-2563EB)
![Network](https://img.shields.io/badge/Network-Ethernet%20LAN-059669)
![Architecture](https://img.shields.io/badge/Architecture-Client--Server-64748B)

## Overview

LAN Quiz Application merupakan project UAS mata kuliah Jaringan Komputer yang mengadaptasi konsep kuis digital seperti Quizizz ke dalam aplikasi berbasis Python. Aplikasi menerapkan arsitektur client-server agar peserta dapat mengikuti kuis melalui jaringan lokal (LAN) tanpa membutuhkan koneksi internet.

Server berperan sebagai host yang memuat pertanyaan, menerima koneksi client, mengatur jalannya kuis, memeriksa jawaban, dan menghitung skor. Client berperan sebagai peserta yang terhubung ke server melalui TCP Socket untuk menerima pertanyaan dan mengirimkan jawaban. Pada implementasi repository saat ini, satu client dilayani dalam satu sesi kuis; dukungan beberapa client secara bersamaan belum diterapkan.

## Features

- Koneksi client-server melalui jaringan lokal menggunakan TCP Socket.
- Lobby untuk proses pendaftaran peserta dan kontrol mulai kuis oleh host.
- Pertanyaan pilihan ganda yang dimuat dari `questions.json`.
- Pengiriman pertanyaan dan jawaban menggunakan format JSON.
- Validasi jawaban, koreksi, dan perhitungan skor di sisi server.
- Tampilan hasil akhir dan leaderboard berdasarkan skor sesi.

## Tech Stack

| Teknologi | Kegunaan |
| --- | --- |
| Python 3 | Bahasa pemrograman utama |
| Socket | Komunikasi client-server menggunakan TCP |
| Threading | Menjalankan proses jaringan secara terpisah dari antarmuka TUI |
| JSON | Format pertukaran data terstruktur dengan newline delimiter (`\n`) |
| Textual | Pustaka untuk membangun Terminal User Interface (TUI) |
| Rich | Pemformatan teks dan tampilan pada terminal |
| Ethernet LAN | Media komunikasi antarperangkat |
| Wireshark | Alat bantu untuk mengamati dan menganalisis paket jaringan saat pengujian |

## Network Architecture

Aplikasi menggunakan arsitektur **client-server**. Pada pengujian jaringan, satu laptop berperan sebagai server/host dan satu laptop lainnya sebagai client. Kedua perangkat dihubungkan secara langsung menggunakan kabel Ethernet tanpa switch, sehingga membentuk koneksi *point-to-point*. Implementasi server pada repository saat ini melayani satu client dalam satu sesi kuis.

```mermaid
flowchart LR
    A["Laptop A<br/>SERVER / HOST<br/>192.168.10.1<br/>Port 5000"]
    B["Laptop B<br/>CLIENT / PESERTA<br/>192.168.10.2"]
    A <-->|"Kabel Ethernet langsung<br/>TCP Socket"| B
```

## How It Works

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant S as Server / Host

    Note over C,S: TCP Three-Way Handshake
    C->>S: SYN
    S-->>C: SYN-ACK
    C->>S: ACK

    C->>S: JOIN (nama peserta)
    S-->>C: JOIN_OK

    Note over S: Host memulai kuis
    S-->>C: START_QUIZ

    loop Untuk setiap pertanyaan
        S-->>C: QUESTION
        C->>S: ANSWER
        Note over S: Validasi dan koreksi jawaban
        S-->>C: RESULT (koreksi dan skor)
    end

    S-->>C: FINAL_SCORE (skor dan leaderboard)
    S-->>C: END

    Note over C,S: Penutupan koneksi TCP
```

TCP three-way handshake berlangsung otomatis ketika client membentuk koneksi ke server. Setelah koneksi terbentuk, server dan client bertukar pesan JSON yang diakhiri dengan newline (`\n`). Mekanisme newline delimiter digunakan untuk menandai batas setiap pesan karena TCP merupakan aliran byte (*byte stream*). TCP dipilih karena menyediakan pengiriman data yang andal dan menjaga urutan byte selama koneksi berlangsung.

## Getting Started

### Requirements

- Python 3 pada perangkat server dan client.
- Dua komputer atau laptop dengan antarmuka Ethernet.
- Kabel Ethernet untuk menghubungkan kedua perangkat secara langsung.
- Alamat IPv4 kedua perangkat berada dalam subnet yang sama.
- Akses TCP port `5000` diizinkan pada firewall perangkat server.
- Untuk menjalankan versi TUI, instal pustaka `textual` dan `rich` pada perangkat yang menjalankan aplikasi TUI.

### Network Configuration

Konfigurasi IPv4 statis yang digunakan pada pengujian dua perangkat:

| Device | Role | IP Address |
| --- | --- | --- |
| Laptop A | Server / Host | `192.168.10.1` |
| Laptop B | Client | `192.168.10.2` |

Subnet mask: `255.255.255.0`  
Server port: `5000/TCP`  
Connection: Kabel Ethernet langsung antar-laptop (tanpa switch).

Pastikan alamat IP server dan client berada pada subnet yang sama. Firewall pada laptop server juga harus mengizinkan koneksi masuk melalui TCP port `5000`. Gunakan kabel Ethernet hasil praktikum untuk pengujian dan demonstrasi project.

### Running the Application

Clone repository, kemudian buka terminal pada folder project:

```bash
git clone https://github.com/DemasMaheza12/project-jaringan-komputer-kel3.git
cd project-jaringan-komputer-kel3
cd "UAS JARKOM"
```

Aplikasi menyediakan dua pilihan antarmuka, yaitu CLI dan TUI.

**A. Menjalankan versi CLI**

1. Jalankan server pada laptop yang berperan sebagai host:

   ```bash
   python server.py
   ```

2. Jalankan client pada laptop peserta dengan memasukkan IP server:

   ```bash
   python client.py 192.168.10.1
   ```

3. Masukkan nama peserta pada client. Setelah peserta berhasil bergabung, host menekan `Enter` pada terminal server untuk memulai kuis.

**B. Menjalankan versi TUI**

1. Instal dependensi TUI pada perangkat server dan client:

   ```bash
   python -m pip install textual rich
   ```

2. Jalankan server TUI pada laptop host:

   ```bash
   python server_tui.py
   ```

3. Jalankan client TUI pada laptop peserta dengan memasukkan IP server sebagai argumen:

   ```bash
   python client_tui.py 192.168.10.1
   ```

4. Masukkan nama peserta dan alamat IP server pada tampilan client. Setelah peserta berhasil bergabung, host menekan `Enter` pada aplikasi server TUI untuk memulai kuis.

Pastikan server dijalankan terlebih dahulu sebelum client melakukan koneksi. Sesuaikan alamat IP dengan konfigurasi jaringan yang digunakan. Untuk versi TUI, pustaka `textual` dan `rich` harus tersedia pada perangkat yang menjalankan aplikasi tersebut.

## Team

Project ini dikembangkan oleh kelompok yang terdiri dari empat anggota dengan pembagian peran berikut:

| Member | Role |
| --- | --- |
| Anggota 1 | Server & Network Backend |
| Anggota 2 | Client & Protocol |
| Anggota 3 | Quiz Logic & UI |
| Anggota 4 | Network Testing, QA & Documentation |

## About This Project

Project ini berfokus pada penerapan socket programming, komunikasi client-server menggunakan TCP/IP, pertukaran pesan JSON dengan newline delimiter, serta penggunaan jaringan LAN Ethernet sebagai media komunikasi antarkomputer. Aplikasi dikembangkan sebagai bagian dari pembelajaran mata kuliah Jaringan Komputer.
