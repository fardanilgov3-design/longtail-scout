# Milestone 1 — 8 Des 2026 (selesai)

## Yang sudah dipahami dari listing resmi
- Track: AI Agents with CoinGecko Data. Deadline submit **15 Des 2026 23:59 UTC** (16 Des 06:59 WIB). Hasil 22 Des.
- Hadiah USDC: 1st $3.000 / 2nd $2.000 / 3rd $1.250 (+ paket API 1 thn, bukan uang).
- Submit butuh: repo GitHub publik + demo video ≤3 mnt (YouTube/Loom/X) + README (setup, .env.example, "How CoinGecko API is used", "How Solana is used", 2–4 screenshot/GIF) + nama tim di X + build-in-public di X (tag @coingecko_api dan @superteam).
- Juri: Usefulness, CoinGecko data at work, Execution (judge bisa jalan dari README), Solana integration, Design & demo. Lens track: bertindak otonom & jawaban grounded di data.
- Syarat Solana: data onchain Solana, atau wallet connect / sign / bayar / program Solana.
- Larangan: jangan commit API key; jangan kirim ulang resep Builder Kit dengan skin baru; proyek lama hanya boleh bila ada fitur baru yang jelas dari 1 Des.
- Satu proyek, satu track.

## Form klaim API Analyst gratis — BUTUH BROWSER (diserahkan ke ION)
- URL: https://tally.so/r/4arjxO — deadline klaim **12 Des 23:59 UTC**.
- Field: email (key dikirim ke sini), nama, X handle (opsional), **link profil Superteam Earn (wajib — dipakai mencocokkan registrasi)**, GitHub URL (opsional), negara tempat tinggal (wajib, untuk eligibility).
- TIDAK ada KYC di form ini — hanya email/nama/profil/negara.
- Konsekuensi: profil Superteam Earn harus dibuat dulu sebelum form bisa diisi. Pembuatan akun/profil Superteam Earn = langkah browser (ION).
- Data yang dibutuhkan dari Mr Danil/ION: email penerima key + nama + negara (Indonesia) + link profil Superteam Earn setelah dibuat.

## Yang sudah dibangun hari ini (repo lokal)
- Repo: ~/workspace/web3-bounties/long-tail-ai-agent/ — README, PLAN.md, .env.example, .gitignore, requirements.txt (requests saja), scout/config.py, scout/coingecko.py, scout/solana.py, docs/x-drafts.md.
- Desain agen "Longtail Scout": SCAN → ENRICH → SCORE (0–100 transparan, 5 sub-skor + red-flag veto) → MEMO (setiap angka tertaut ke sumber) → WATCHLIST harian + alerts. Orisinal, baru, bukan kirim ulang Token Radar.
- Uji live TANPA key (8 Des ~07.20 WIB, bukti di bawah): CoinGecko ping OK, trending_pools Solana 20 item (contoh: Blip/WBTC, likuiditas $51.194), Solana RPC baca mint authority USDC (mint + freeze authority asli) & SOL (None/None). Satu kegagalan awal hanya karena alamat mint BONK yang saya ketik salah (43 karakter) — RPC menolak "WrongSize"; sudah ditambah validasi alamat di kode.
- Riset endpoint (keyless vs Analyst) SELESAI 8 Des ~07:15 WIB — laporan disalin ke `docs/endpoint-research-20261208.md` (192 baris, aslinya di /tmp). Temuan kunci:
  * **Jalan tanpa key (CoinGecko):** ping, simple/price, coins/markets (termasuk category=solana-ecosystem & ai-agents), coins/{id}, market_chart, search/trending, categories/list, onchain trending_pools & new_pools Solana (pool baru terdeteksi ±1 mnt setelah dibuat). ~30 panggilan/6 mnt tanpa 429.
  * **Butuh key (CoinGecko):** hampir semua /onchain/* lain (token, token/info, pool per alamat, OHLCV, token_price, search pools, networks, dexes) → 401; megafilter (pro-api) → 401, butuh Analyst+; top_gainers_losers → Pro-only.
  * **Jalan tanpa key (GeckoTerminal):** trending/new pools, tokens/{address}, tokens/multi, tokens/info, tokens/pools, pools/{address} (termasuk locked_liquidity_percentage), pool OHLCV/hour, trades, search/pools, networks. Rate limit 30/mnt terdokumentasi; teramati 1× 429 setelah ~10 panggilan cepat → throttle sendiri ≤20/mnt, jeda ≥3 dtk. TIDAK ADA endpoint holder (top_holders → 404); token OHLCV → 401 (pakai pool OHLCV).
  * **Solana RPC publik:** getAccountInfo+jsonParsed bisa baca mint/freeze authority (BONK: keduanya null; USDC: keduanya aktif). getTokenLargestAccounts → 429 persisten — holder tidak bisa diandalkan dari RPC publik.
  * **Arsitektur data final:** scan via GT new/trending_pools; komparasi via CG coins/markets?category=; due-diligence via GT tokens/multi, /info, /pools, pool OHLCV, trades; keamanan via RPC getAccountInfo; **holder = celah** — tanpa Analyst key ditandai "tidak tersedia" secara transparan + bobot didistribusi ulang (sudah ditulis di README), atau pakai CG top_holders bila key diklaim.
  * **Diferensiasi:** 2 dari 5 ide starter resmi dekat dengan konsep kami (ide #1 due-diligence bermemo; ide #4 new-pool scout) dan resep Builder Kit bernama "24/7 market agent" (detail tidak bisa diekstrak via fetch teks). Pembeda kami: skor 0–100 transparan berbobot + red-flag veto, red-flag engine RPC mandiri, komparasi kategori sistematis, arsitektur keyless-first. Sudah ditulis di README.

## X posting — TIDAK BISA dari VM (diserahkan ke ION)
- twclaw tidak terpasang, TWITTER_BEARER_TOKEN tidak ada. Skill x-twitter butuh bearer token + API key/secret untuk write.
- 4 draf postingan build-in-public siap di docs/x-drafts.md (kickoff, scan pertama, demo/hasil, submit). Posting via browser oleh ION.

## GitHub — BUTUH ION
- gh CLI terpasang tapi belum login di VM. Pembuatan repo publik + push butuh login GitHub fardanilgov3-design (tersimpan di Secure Vault, via browser).

## Berikutnya
- 9 Des: core agent (scan + enrich + score + memo + watchlist) setelah riset endpoint kembali.
- 10 Des: verifikasi Solana RPC + wallet watch + uji end-to-end live.
- 11–12 Des: polish, screenshots, security-audit, rekam demo ≤3 mnt, draf X final.
- 13 Des: uji ulang penuh dari README. 14 Des: SUBMIT (browser, ION).
