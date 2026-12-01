# project-jaringan-komputer-kel3
# LAN Quiz Application

**Multiplayer Quiz over LAN using TCP Socket Programming**

![Python](https://img.shields.io/badge/Python-3-3776AB?logo=python&logoColor=white)
![Protocol](https://img.shields.io/badge/Protocol-TCP-2563EB)
![Network](https://img.shields.io/badge/Network-Ethernet%20LAN-059669)
![Architecture](https://img.shields.io/badge/Architecture-Client--Server-64748B)

## Overview

LAN Quiz Application merupakan project UAS mata kuliah Jaringan Komputer yang mengadaptasi konsep kuis multiplayer seperti Quizizz ke dalam aplikasi berbasis Python. Aplikasi dirancang dengan arsitektur client-server, sehingga beberapa peserta dapat mengikuti kuis secara bersamaan melalui jaringan lokal (LAN) tanpa membutuhkan koneksi internet.

Server berperan sebagai host yang mengatur jalannya kuis, mengirim pertanyaan, menerima jawaban, dan menghitung skor peserta. Client berperan sebagai peserta yang mengikuti kuis melalui koneksi TCP.

## Features

- Multiplayer quiz melalui jaringan lokal.
- Lobby untuk peserta dan kontrol kuis oleh host.
- Pertanyaan pilihan ganda dan pengiriman jawaban melalui TCP socket.
- Koreksi jawaban dan perhitungan skor di server.
- Final score dan leaderboard peserta.

## Tech Stack

| Teknologi | Kegunaan |
| --- | --- |
| Python 3 | Bahasa pemrograman utama |
| Socket | Komunikasi TCP client-server |
| Threading | Penanganan beberapa client secara bersamaan |
| JSON | Format pertukaran data |
| Ethernet LAN | Media komunikasi antarperangkat |
| Wireshark | Alat bantu analisis komunikasi jaringan |

## Network Architecture

Aplikasi menggunakan arsitektur **single-server, multi-client**. Setiap peserta terhubung ke server melalui koneksi TCP masing-masing. Topologi star menggunakan switch memungkinkan beberapa komputer berkomunikasi melalui kabel Ethernet.

```mermaid
flowchart TD
    S["Server + Host<br/>192.168.10.1:5000"] <-->|Ethernet| SW[LAN Switch]
    SW <-->|Ethernet| C1["Client 1<br/>192.168.10.2"]
    SW <-->|Ethernet| C2["Client 2<br/>192.168.10.3"]
    SW <-->|Ethernet| C3["Client 3<br/>192.168.10.4"]
```

## How It Works

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server / Host
    C->>S: SYN
    S-->>C: SYN-ACK
    C->>S: ACK
    C->>S: JOIN (nama peserta)
    S-->>C: JOIN_OK
    Note over S: Host memulai kuis
    S-->>C: START_QUIZ
    loop Setiap pertanyaan
        S-->>C: QUESTION
        C->>S: ANSWER
        Note over S: Validasi dan koreksi jawaban
        S-->>C: RESULT (koreksi dan skor)
    end
    S-->>C: FINAL_SCORE (leaderboard)
    S-->>C: END
    Note over C,S: Penutupan koneksi TCP
```

TCP three-way handshake berlangsung otomatis ketika client membentuk koneksi ke server. Setelah terhubung, kedua aplikasi bertukar pesan JSON dengan pemisah newline (`\n`). TCP dipilih karena menyediakan pengiriman data yang andal dan berurutan selama koneksi berfungsi.

## Getting Started

### Requirements

- Python 3 pada perangkat server dan client.
- Minimal dua komputer atau laptop dengan koneksi Ethernet.
- Kabel LAN, serta switch atau adaptor Ethernet jika diperlukan.

### Network Configuration

Contoh konfigurasi IPv4 statis untuk jaringan lokal:

| Device | IP Address |
| --- | --- |
| Server | `192.168.10.1` |
| Client 1 | `192.168.10.2` |
| Client 2 | `192.168.10.3` |
| Client 3 | `192.168.10.4` |

Subnet mask: `255.255.255.0`  
Server port: `5000/TCP`

Pastikan perangkat berada pada subnet yang sama dan firewall mengizinkan koneksi ke port TCP server pada jaringan privat. Gunakan kabel Ethernet hasil praktikum untuk demonstrasi UAS.

### Running the Application

Unduh atau clone repository, kemudian buka terminal pada direktori project. Contoh perintah untuk entry point CLI:

**1. Start server**

```bash
python server.py
```

**2. Start client**

Jalankan pada komputer peserta:

```bash
python client.py
```

**3. Join the quiz**

Arahkan client ke alamat IP server dan port yang digunakan. Masukkan nama peserta, tunggu host memulai sesi, jawab pertanyaan, lalu lihat hasil akhir kuis.

> Sesuaikan alamat IP, port, dan perintah di atas dengan konfigurasi serta entry point aplikasi yang digunakan.

## Team

Project ini dikembangkan oleh kelompok yang terdiri dari empat anggota dengan pembagian peran berikut:

| Member | Role |
| --- | --- |
| Anggota 1 | Server & Network Backend |
| Anggota 2 | Client & Protocol |
| Anggota 3 | Quiz Logic & UI |
| Anggota 4 | Network Testing, QA & Documentation |

## About This Project

Project ini berfokus pada penerapan socket programming, komunikasi client-server, TCP/IP, multithreading, serta pertukaran data secara langsung melalui jaringan LAN Ethernet sebagai bagian dari pembelajaran mata kuliah Jaringan Komputer.
