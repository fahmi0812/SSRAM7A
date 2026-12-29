---
name: muse7_manhwa_comic
description: Komik baca dan komik bersuara vertikal, cast terkunci, gate G1-G6, Full Muse/Mix/Full ElevenLabs.
---

# Muse7 Manhwa Comic

Chat: `/komik setup` sesi baru, `/komik new "Judul"` judul baru, `/komik list`. Terminal: `muse7agency komik setup|new|list`. Untuk manhwa, manga, manhua, webtoon. Onboard Langkah 1: 1. UGC, 2. Komik, 3. Remake Viral, 4. Clipper. Mode 3/4 jangan tanya visual karakter/S00.

Tanya mode dulu. Dua mode setara:
- **Komik baca** (`readable_comic`): halaman, strip, atau gulir vertikal. Balon dan teks di lapisan lettering.
- **Komik bersuara** (`comic_video`): video 9:16, keluaran MP4+SRT.

## Komik baca

1. Naskah: `comic.json` (halaman, panel, dialog, urutan) + `library/characters.json` (id, nama, look, ref). Pustaka tokoh dipakai ulang lintas episode.
2. Prompt: `python3 workers/comic/comic.py prompts --project <dir>`. Generate gambar dengan alat gambar bot; taruh file di folder proyek. Worker tidak memanggil API gambar berbayar. Sisakan ruang teks; jangan bakar balon ke gambar.
3. Gaya per proyek: `color`, `bw_line`, `manga_tone`. Boleh `convert --to` setelah gambar ada.
4. Lettering lapisan sendiri: balon bicara + ekor, balon pikir, caption, SFX, pecah baris, ukuran huruf minimum. Ganti bahasa/typo = edit teks, render ulang, gambar tetap.
5. Ekspor: carousel IG 1080x1350; TikTok 1080x1350 dan 1080x1920; WEBTOON lebar 800; halaman manga B6 baca kanan-ke-kiri; PDF; CBZ. Tiap ekspor dicek spek; yang keluar batas gagal.
6. Font OFL: Comic Neue, Comic Relief, Bangers di `workers/comic/fonts/`.

```bash
python3 workers/comic/comic.py build --project <dir> --style color --json
ssram comic build --project <dir> --style manga_tone --json
```

## Komik bersuara

Jika mode video:
1. **Visual**: `anime` / `photorealistic_fictional` / `self_photo` + S00.
2. **Alat storyboard**: `muse` (gratis), `elevenlabs` (quote dulu), atau `canva` (storyboard, bukan panel final).
3. **Mesin**: `full_muse` / `mix` / `full_elevenlabs` (low/normal/high).

## Aturan keras video

- **Quote sebelum generate berbayar**: cakupan, model, jumlah, kredit, saldo. Tunggu setuju.
- **Panel full-bleed 9:16** (720x1280) satu per satu. ElevenLabs wajib `aspect_ratio: "9:16"`.
- **Render default `frame_sequence_tts` + `tts`**. Dilarang Ken Burns. **Video AI default OFF**.
- **SFX menyatu di artwork**; tokoh diam bersih. Mode video: **bukan overlay/balon kata**. Mode baca: balon di lapisan lettering.
- **Subtitle**: lower-middle, putih outline hitam, maks 2 baris, tanpa bar hitam.
- **Dilarang teleportasi**: transisi lokasi dan anticipation → proses → puncak → reaksi.
- **Multi-Wave Cel Frames**: `<= 4` panggilan gambar per wave. Dialog tanpa shake.
- **Pagar IP**: gaya saja; dilarang salin tokoh, kostum, logo, komposisi.

## Cast, gate, QC

Cast inti 5 + sheet 6 ekspresi + suara terkunci. Season mikro 12 episode. G1 brief · G2 naskah/quote · G3 sheet · G4 suara · G5 panel · G6 terbit (user). Auto-approve hanya G5. Publish selalu user. Chat ke user: jangan tulis token internal (`cel_frames`, `S00`, `HOST_SYSCALL`, `CAM-01`).

## Plan studio (studio/comic_plan.py)

Menu: Lanjutkan / Buat baru. Alur video: fondasi -> judul -> grafis -> dunia (bernomor) -> story bible -> karakter SATU PER SATU -> storyboard 12 hal -> season + SFX -> pilot 3 hal -> produksi (24 hal, 90 dtk) -> rilis (MP4+SRT). Mode baca memakai `workers/comic/` dan tidak mengganti jalur video.
