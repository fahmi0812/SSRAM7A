<p align="center">
  <img src="logo/logorawmuse7agency.png" alt="Muse7-Agency" width="460" />
</p>

<h1 align="center">Muse7-Agency</h1>

<p align="center">
  Asisten kreator dan mesin produksi lokal untuk UGC, komik bersuara, remake viral, clipper, dan draft sosial. `/sosmed` tanpa project memakai `DEFAULT_PLATFORMS` (7 platform). `ALL_PLATFORMS` menambah SeleVerse bila project menyimpannya di `targets`.
</p>

Berjalan di Linux dengan Python 3.12+, SQLite (`v3`), FFmpeg, dan Bash (CPU-only). Dilengkapi 26 skill di `custom-skills/` yang otomatis disalin ke `~/workspace/custom-skills/`, sementara hasil produksi masuk ke `~/workspace/your_files/`.

---

## Install

### Lewat Chat Muse AI (Salin & Tempel)

```text
Pasang Muse7-Agency dari https://github.com/fahmi0812/Muse7-Agensi.git:

1. Siapkan env & pasang:
   unset MUSE7_HOME
   export MUSE7_DATA_DIR="$HOME/.muse7" TMPDIR="$HOME/.muse7/tmp" PATH="$HOME/.local/bin:$PATH"
   mkdir -p "$TMPDIR"
   git clone https://github.com/fahmi0812/Muse7-Agensi.git "$HOME/Muse7-Agency"
   bash "$HOME/Muse7-Agency/scripts/deploy_to_muse.sh" --wire-home
2. Verifikasi sistem & tes:
   muse7agency doctor --fix --json
   python3 -W error::ResourceWarning -m unittest discover -s "$HOME/Muse7-Agency/tests"
3. Jalankan onboarding:
   muse7agency onboard --check --json
   Jika status NEW atau LEGACY_DETECTED, mulai 3 langkah cabang sesuai mode (1. UGC, 2. Komik Bersuara, 3. Remake Viral, 4. Clipper & Distro Sosmed):
   - Mode 1 UGC: pilih host AI (Anime, Photorealistic, Self-photo) + S00, atau `Real-footage produk tanpa host AI`.
   - Mode 2 Komik Bersuara: pilih visual karakter + S00, genre, gaya suara, dan mesin (`full_muse` / `mix` / `full_elevenlabs`).
   - Mode 3 Remake Viral: gunakan `real_footage_remix` untuk footage dunia nyata (JANGAN tanya visual karakter atau S00); konsep stylized/anime memakai `frame_sequence_tts`.
   - Mode 4 Clipper & Distro Sosmed: JANGAN tanya visual karakter atau S00; fokus ke sumber video panjang, durasi klip, dan platform draft.
```

### Lewat Terminal

```bash
git clone https://github.com/fahmi0812/Muse7-Agensi.git ~/Muse7-Agency
bash ~/Muse7-Agency/scripts/deploy_to_muse.sh --wire-home
muse7agency doctor --fix --json
```

---

## Update

### Lewat Chat Muse AI (Salin & Tempel)

```text
Perbarui Muse7-Agency di mesin ini:
1. export MUSE7_DATA_DIR="$HOME/.muse7" TMPDIR="$HOME/.muse7/tmp" PATH="$HOME/.local/bin:$PATH"
2. muse7update --check --json && muse7update --json
3. muse7agency doctor --fix --json
4. Laporkan commit terbaru, status doctor, dan hasil muse7agency onboard --check --json.
```

### Lewat Terminal

```bash
muse7update --check --json
muse7update --json
```

> Jika perlu kembali ke versi sebelumnya: `muse7update --rollback --json`

---

## Cara Pakai Skill

Ketik langsung perintah berikut di chat Muse AI:

| Skill | Subperintah Utama | Kegunaan |
| :--- | :--- | :--- |
| **`/ugc`** | `setup`, `wild`, `adjustview`, `backup` | Buat video UGC dengan karakter AI atau produk, atur sudut referensi (`starter` 12 / `all108`), dan acak konsep. |
| **`/komik`** | `setup`, `new "Judul"`, `list` | Produksi komik/anime bersuara 9:16 lengkap dengan gaya 17 studio, karakter, storyboard 12 halaman, dan dubbing. |
| **`/remake`** | `search`, `dissect`, `plan`, `produce` | Bedah video viral, kunci elemen inti (`preserve_core`), susun sudut V2, lalu produksi ulang. |
| **`/clip`** | `/clip <sumber>` | Potong video panjang/podcast jadi Shorts dengan skor EDL, hook 0–3 detik, dan catatan Stage C. |
| **`/sosmed`** | `distro`, `brief`, `radar`, `queue`, `desk`, `track`, `export` | Ubah 1 ide jadi draft native. Tanpa project, jalurnya `DEFAULT_PLATFORMS`: 7 platform (IG, TikTok, YouTube, X, Threads, LinkedIn, Facebook). Project dengan `targets` bisa menambah SeleVerse (`ALL_PLATFORMS`, 8). Antrean & ekspor CSV. |
| **`/auditsosmed`** | `/auditsosmed [platform]` | Audit profil, konten, dan performa akun (kosongkan platform untuk audit semua sosmed). |

> **Catatan:** Semua output sosial media bersifat **draft-only**. Tidak ada auto-post; manusia selalu meninjau dan mengirim sendiri.

### Contoh Prompt di Chat

- `/ugc buat video review kopi susu 20 detik, gaya santai di kafe, format 9:16`
- `/komik new "Penjaga Warung Tengah Malam"`
- `/remake dissect https://youtu.be/xxxxx lalu siapkan 3 sudut V2`
- `/sosmed distro "3 kesalahan hook di 3 detik pertama" untuk semua platform`

---

## Backup & Pindah Akun

```bash
# Export backup (.tar.gz + .sha256) ke ~/workspace/your_files/
muse7agency capsule export --json

# Cek isi & restore di akun/mesin baru (--mode dry-run | merge | replace)
muse7agency capsule inspect ~/workspace/your_files/muse7_capsule_YYYYMMDD_HHMMSS.tar.gz --json
muse7agency capsule import ~/workspace/your_files/muse7_capsule_YYYYMMDD_HHMMSS.tar.gz --mode replace --json
```

---

## Dokumentasi

- [Arsitektur, FFmpeg, SQLite & Pemulihan](docs/ARCHITECTURE.md)
- [Playbook Sinematografi, Pencahayaan & Cadence Cel](docs/CINEMATOGRAPHY-PLAYBOOK.md)
- [Daftar Sumber Rujukan](docs/REFERENCE-LEDGER.md)

Copyright (c) 2026 fahmi0812.
