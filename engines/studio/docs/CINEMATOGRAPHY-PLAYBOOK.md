# Playbook Sinematografi & Alur Kerja (`@ahmadiesamir` → Muse7-Agensi)

Dokumen ini merangkum cara agen dan kreator menerapkan [`assets/cinematography_playbook.json`](../assets/cinematography_playbook.json) di dalam pipeline `Muse7-Agensi` (`frame_sequence_tts`, `S00`, `camera_4axis.json`, onboarding, dan CLI).

## Asal Data & Higienitas Bukti
- Disintesis dari inventaris 244 posting grid `@ahmadiesamir` (237 reels, 7 carousel; 232 caption valid, 12 kosong/404; rentang `2023-02-20..2026-12-24`).
- Seluruh klaim versi model sponsor, harga promo, dan 12 post kosong/404 **tidak** dipakai sebagai fakta teknis default (`unverified_claims_excluded`).
- Hanya pola tata bahasa visual, alur referensi, dan disiplin uji coba 1-variabel yang masuk sebagai aturan produksi.

## 1. Memisahkan Container FPS vs Cadence Pose Cel
Di `frame_sequence_tts`, **FPS output video** dan **ritme ganti pose cel** adalah dua knob terpisah:

| Preset FPS | Tujuan Utama | Catatan GOP (`keyint`) |
|---|---|---|
| `24` (default) | Sinematik, anime, cel flipbook, komik bersuara, remake stylized | `keyint=24` (1 detik) |
| `30` | Talking-head UGC tajam, subtitle Reels/TikTok, promo produk | `keyint=30` (1 detik) |
| `60` (opsional) | Kinetic text atau UI scroll cepat | `keyint=60` (berat di RAM/file; banyak platform kompres ke 30fps) |
| `120` (hindari) | Tidak disarankan untuk `frame_sequence_tts` & sosmed | Memicu `fps_warning`; boros encode tanpa menambah ekspresi pose |

Preset cadence ganti pose (`--cadence`):
- `speech_022` (`0.22s`, default): ±4–5 ganti pose/mulut per detik mengikuti ritme bicara TTS Indonesia.
- `on_3s` (`0.125s`): klasik anime hemat keyframe (8 pose/dtk).
- `on_2s` (`0.083s`): gaya cel/Spider-Verse/Ghibli (12 pose/dtk) untuk beat emosi/aksi puncak.
- `on_1s` (`0.042s`): hanya untuk burst transisi singkat (24 pose/dtk).

Contoh CLI:
```bash
muse7agency studio frame-seq \
  --keyframes p0.png,p1.png,p2.png,p3.png \
  --audio voice.wav --out out.mp4 \
  --fps 24 --cadence on_3s
```

## 2. Fungsi Kamera & Pemetaan `camera_4axis.json`
`camera_functions` memetakan 17 gerakan klasik (dari `push_in`, `pull_out`, `pan`, `tilt`, `dolly_lateral`, `tracking_follow`, `tracking_lead`, `walk_and_talk`, `ots_tracking`, `side_tracking`, `arc_butterfly`, `crane_drift`, `whip_pan`, `dolly_zoom`, `fpv_spinshot`, `handheld`, hingga `hyperlapse`) ke ID nyata di `assets/camera_grammars/camera_4axis.json` beserta tips khusus untuk `frame_sequence_tts`.
Selain itu, `prompt_motion_vocab` menambahkan 6 istilah deskriptif tambahan (`aerial_orbit`, `crash_zoom`, `bullet_time`, `top_down`, `selfie`, `spiral_move`) sebagai kosakata prompt eksternal tanpa menambah entri tak terpetakan di `camera_4axis.json`.

Aturan singkat:
- Gunakan `push_in_subtle` / `pull_out_reveal` untuk membuka dan menutup beat emosi.
- Gunakan `static_lock_off` / `topdown_lock_off` untuk `ots_tracking`, tutorial, dan progres `hyperlapse`.
- Untuk `arc_butterfly` / `slow_orbit`, manfaatkan sudut dari lembar turnaround `S00` alih-alih zoom berlebih.

## 2b. Kompilasi Prompt, Video Anchors & Realisme
`studio/prompt_compiler.py` membaca playbook saat menyusun prompt:
- Lighting 34 setup dipilih per mood/lokasi adegan, atau dikunci lewat `--lighting`.
- Camera function per beat (bukan satu kamera statis untuk seluruh klip).
- Timeline gapless `0.0s–Xs` memuat `[Camera]`, `[Physical Locomotion / Action Delta]`, `[Secondary Physics & Eye Arc]`, `[Audio/Foley]`.
- `--format video-anchors` menulis first-frame + last-frame (kunci identitas/lingkungan) plus prompt gerak kontinu untuk model video. Video AI tetap OFF kecuali user menyalakan.
- Profil `assets/realism_physics_rules.json`: `live_action_real`, `cinematic_film`, `anime_sakuga`.

Default `--process-mode` adalah auto: `compact_process`, atau `full_process` untuk narasi/aksi. `CONT-01..07` menolak teleport, patah rantai state, lompat combat, kamera diam pada aksi, dan narasi kaleng.

## 3. Peran Pencahayaan & Panduan CCT
Pecah arahan cahaya menjadi 4 peran agar hasil konsisten:
1. `key`: sumber utama pembentuk volume.
2. `accent_rim`: pemisah siluet subjek dari latar.
3. `background_glow`: kedalaman warna dan mood latar.
4. `highlight_pop`: kilau kecil pada mata atau tepi produk.

Rentang warna (CCT): `2700K-3200K` (hangat intim), `4200K-4800K` (netral editorial), `5600K-6500K` (bersih/produk/siang). Tersedia 34 setup string polos (10 setup inti + 24 setup sinematik/anime tambahan) disertai alur kerja `lighting_roles.workflow = "relight_lock_subject"` agar relight tetap mengunci subjek dan semua nilai tetap kompatibel dengan `str(setups[key])` di `studio/presets.py`.

## 4. Pipeline Referensi & Disiplin Uji Coba
Ikuti urutan `reference_pipeline` sebelum render panjang:
1. `character_sheet_s00` → kunci identitas karakter.
2. `location_sheet` → kunci latar dan arah cahaya.
3. `prop_product_sheet` → kunci detail produk/objek.
4. `first_frame_lock_plus_one_rule` → kunci frame awal, ubah satu faktor saja.
5. `storyboard_12_shot` & `sketch_to_sheet_valid` → susun alur shot sebelum produksi penuh.
6. `rehearse_small_pilot_5s` → uji ritme 5 detik dulu.
7. `partial_refine_not_regen` → perbaiki beat yang kurang pas, jangan regenerasi seluruh proyek.

Saat membandingkan opsi (`controlled_comparison`), kunci karakter, lokasi, prompt dasar, dan kamera; ubah **tepat satu sumbu** (`camera_move`, `camera_angle`, `lighting`, `composition`, `style_skin`, atau `model_engine`) lalu ukur `motion_quality`, `identity_consistency`, `speed`, dan `cost`.

## 5. Kulit Gaya, Format Iklan & Pelajaran Hook
- `style_skins` (9 preset): dari `mid_century_2d` hingga `graphic_cel_editorial`.
- `product_ad_formats` (12 format): dari `bullet_time` dan `exploded_view` hingga `split_comparison_ab`.
- Pelajaran hook: cheat sheet visual + benchmark 1-variabel + batasan konkret ("1 karakter, 1 lokasi") mengungguli promosi tool murni; tampilkan bukti visual dulu sebelum panduan/prompt.

## Attribution & Licenses
Konsep kontinuitas, tata cahaya, dan kosakata prompt pada `assets/process_grammars.json` serta pembaruan playbook ini mengadaptasi ide struktural (tanpa menyalin prompt verbatim) dari sumber terbuka berikut:

- **apimodels/muse-video-prompts** — [GitHub](https://github.com/apimodels/muse-video-prompts) — Lisensi [CC-BY-4.0](https://creativecommons.org/licenses/by/4.0/). Modifikasi: adaptasi konsep state-triad, wear progression, dan cut markers saja.
- **museaigen/awesome-muse-prompts** — [GitHub](https://github.com/museaigen/awesome-muse-prompts) — Lisensi [MIT](https://opensource.org/licenses/MIT). Modifikasi: adaptasi persentase framing 9:16 dan pola anchor wipe hard-cut.
- **lonely-dance-lab/muse-real-person-skill** — [GitHub](https://github.com/lonely-dance-lab/muse-real-person-skill) — Lisensi [MIT](https://opensource.org/licenses/MIT). Modifikasi: adaptasi konsistensi single-light, closed-mouth silent lock, dan negative tokens frame diam.
- **Linaqruf/kanadeus** — [GitHub](https://github.com/Linaqruf/kanadeus) — Lisensi [Apache-2.0](https://www.apache.org/licenses/LICENSE-2.0). Modifikasi: adaptasi istilah review dual-verdict (likeness vs performance) dan revisi single-wave tertarget.
- **haskaomni/mawari** — [GitHub](https://github.com/haskaomni/mawari) — Lisensi [MIT](https://opensource.org/licenses/MIT). Modifikasi: catatan referensi pose turnaround `#FFFFFF` lengan tidak menempel torso (`statue_lock_turnaround`, tidak aktif saat Video AI OFF).
