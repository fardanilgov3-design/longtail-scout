# Longtail Scout — build plan (8–14 Dec 2026, WIB)

Deadline submit: 15 Des 2026 23:59 UTC = 16 Des 06:59 WIB. Target submit: 14 Des.

## Milestones
- [x] 8 Des pagi — listing dibaca penuh; syarat submit, kriteria juri, form API dipetakan.
- [ ] 8 Des — klaim akses API Analyst gratis (form Tally) — BUTUH BROWSER + profil Superteam Earn (diserahkan ke ION).
- [x] 8 Des — riset endpoint keyless vs Analyst (pekerja riset jalan) + arsitektur data final.
- [x] 8 Des — core agent: scan + enrich + score + memo + watchlist (Python, keyless dulu). **SELESAI LEBIH AWAL 8 Des pagi** (jadwal 9 Des): `scout/score.py`, `scout/memo.py`, `scout/run.py`, `scout/geckoterminal.py` + perbaikan `scout/config.py`/`coingecko.py`/`solana.py` (retry-on-network-error). Live scan pertama 8 Des 01:35 UTC: 10 pool → 6 ranked (top SANTAHAT 71.4 WATCH) + 4 rejected (veto pool <1h tanpa lock). Bukti: `docs/SCAN-20261208.md`, `out/watchlist.md` + `out/watchlist.json` + 10 memo. **Sisa dari milestone ini:** verifikasi mint/freeze authority top-5 via Solana RPC — TERBLOKIR di sesi ini (egress policy menolak semua POST RPC); harus diulang dari main chat. Skor holder tetap "unavailable — not scored" sampai Analyst key diklaim.
- [ ] 10 Des — Solana RPC verify (mint/freeze authority) + wallet watch + uji end-to-end live. **SEBAGIAN SELESAI MALAM 8 Des (lebih awal):** scan 21:30 WIB berhasil verifikasi mint/freeze authority semua 5 token ranked (semuanya revoked, Security 100.0) — blokir egress RPC yang menghantui seharian ternyata terangkat di sesi malam ini. Bukti: `docs/SCAN-20261208-NIGHT.md`. **Sisa:** wallet watch `--watch` belum diuji live (butuh alamat wallet; RPC-nya kini jalan, jadi bisa diuji kapan saja).
- [ ] 11 Des — polish: README final, screenshots/GIF, security-audit skill, demo script. **SEBAGIAN SELESAI MALAM 8 Des:** README diperbarui (hasil scan malam + verifikasi RPC + seksi Security), security-audit selesai — awalnya FAIL bersyarat (2 Medium), sudah diperbaiki + 6/6 regression test lolos → **PASS** (`SECURITY-AUDIT-20261208.md` + `tests/test_security_fixes.py`). Screenshots + video demo sedang dikerjakan subagent malam ini.
- [ ] 12 Des — rekam demo video ≤3 menit; draf postingan X build-in-public. **Demo sedang dikerjakan malam 8 Des (lebih awal)**; draf X sudah siap (`docs/x-drafts.md`, dikoreksi angka 20→10 pool).
- [ ] 13 Des — uji ulang penuh dari README (judge can run it); perbaiki.
- [ ] 14 Des — SUBMIT via Superteam Earn (butuh browser — ION) + posting X.

## Hard constraints
- Tanpa fee, tanpa belanja uang pribadi.
- KYC: bila diminta di titik mana pun → BERHENTI, laporkan ke ION. Jangan jalani.
- Jangan commit API key. Jangan kirim ulang repo make.fun — ini repo baru & orisinal.
- Posting X: draf disiapkan; pengiriman via browser oleh ION (twclaw tidak terpasang, tidak ada bearer token di VM).

## Blocker / butuh ION (parent)
1. Form klaim API (https://tally.so/r/4arjxO) butuh: email penerima key, nama, link profil Superteam Earn (WAAJIB — berarti akun/profil Superteam Earn harus dibuat dulu), negara. Deadline klaim 12 Des 23:59 UTC.
2. Repo GitHub publik: gh CLI belum login di VM — pembuatan repo + push butuh ION (login GitHub fardanilgov3-design tersimpan di Secure Vault).
3. Submit di superteam.fun/earn — butuh browser + akun Superteam Earn.
4. Posting X @Danil_4268 — butuh browser (atau kredensial API X, tidak ada di VM).
5. Upload demo video (YouTube/Loom/X) — butuh browser.
6. **BARU 8 Des pagi — Python 3.12 hilang dari VM setelah scan selesai** (`python3: command not found`, `/usr/lib/python3.12` lenyap, apt tanpa kandidat install; akar: dpkg `tzdata`/`libpython3.12-stdlib` rusak sejak percobaan `apt-get install python3.12-venv`). Kode + output scan utuh, tapi agent tidak bisa dijalankan ulang sampai Python dipulihkan. Juga: quick start README `python3 -m venv .venv` gagal di VM ini (ensurepip hilang) — workaround terverifikasi: `python3 -m venv --without-pip .venv` + `get-pip.py`.
7. **BARU 8 Des pagi — Solana RPC terblokir di sesi proactivity** (egress policy menolak POST ke `api.mainnet-beta.solana.com`, `solana.publicnode.com`, `rpc.ankr.com`). Scan 8 Des mencatat semua authority sebagai UNVERIFIED; ulang `python3 -m scout.run --scan` dari main chat untuk verifikasi mint/freeze top-5.
8. **UPDATE 8 Des malam (21:30 WIB) — RPC BERHASIL.** Scan malam dari sesi ini berhasil memanggil Solana RPC: semua 5 token ranked terverifikasi mint+freeze revoked (Security 100.0), tanpa satu pun issue. Blokir egress seharian tampaknya terangkat di sesi malam ini. Bukti: `docs/SCAN-20261208-NIGHT.md`. Tetap verifikasi ulang saat retest 13 Des — jangan asumsikan RPC selalu terbuka.
9. **BARU 8 Des malam — security-audit FAIL bersyarat → PASS setelah remediasi.** Audit read-only menemukan 2 Medium (path traversal nama file memo; NaN/inf mem-bypass veto) + 4 Low + 3 Info. Keduanya diperbaiki malam itu juga (validasi mint base58, penolakan non-finite, escaping markdown, guard tipe JSON, batas batch `--watch`, `.env.*` di gitignore, pin `requests>=2.32,<3`) + regression test `tests/test_security_fixes.py` **6/6 PASS** + verifikasi live `--token` SANTAHAT 93.4 identik. Detail: `SECURITY-AUDIT-20261208.md` (termasuk seksi Remediasi).
10. **BARU 8 Des malam — git init kena execution-risk flag.** `git init` berhasil, tapi langkah `git commit` ditahan oleh flag sistem (potensi hook git mengeksekusi kode) — commit HARUS dijalankan/diselesaikan dari main chat (ION) atau setelah persetujuan eksplisit. `gh` CLI terpasang tapi BELUM login (`gh auth status`: not logged into any GitHub hosts) — push butuh login GitHub `fardanilgov3-design` via browser (tersimpan di Secure Vault).
