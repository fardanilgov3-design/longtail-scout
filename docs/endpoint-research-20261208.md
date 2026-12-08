# Longtail Scout — Riset Endpoint (read-only, tanpa key)
**Tanggal uji:** 8 Des 2026, ~00:09–00:15 UTC (07:09–07:15 WIB) · **Metode:** `python3` stdlib (`urllib`) + `browser.search`/`browser.open` · **Tanpa akun, tanpa form, tanpa API key siapa pun, tanpa paket berbayar.**
**Konteks:** Hackathon Superteam Earn — Long Tail, track AI Agents with CoinGecko Data. Deadline submit **15 Des 2026 23:59 UTC**. Agen "Longtail Scout": scan token long-tail Solana → due-diligence (likuiditas, holder, keamanan, harga, komparasi kategori) → skor transparan 0–100 + red flag → watchlist harian + memo per token dengan setiap angka tertaut ke sumbernya.

> **Temuan kunci (1 kalimat):** Semua data yang dibutuhkan Longtail Scout — kecuali **holder concentration** — bisa didapat **tanpa key** lewat kombinasi **CoinGecko keyless (data CEX/coin) + GeckoTerminal keyless (data on-chain) + Solana RPC publik (mint/freeze authority)**. Holder adalah satu-satunya celah: endpoint holder CoinGecko butuh key, GeckoTerminal tidak punya endpoint holder, dan `getTokenLargestAccounts` di RPC publik di-throttle 429 secara persisten.

---

## 1. CoinGecko API publik TANPA key — `https://api.coingecko.com/api/v3`

### 1a. Tabel hasil uji langsung

| Endpoint (tanpa key) | Status | Keterangan |
|---|---|---|
| `GET /ping` | ✅ 200 | `{"gecko_says":"(V3) To the Moon!"}` |
| `GET /coins/markets?vs_currency=usd&category=solana-ecosystem` | ✅ 200 | 3 item pertama: USDT, USDC, SOL ($59,05, mcap $35,04 Miliar, rank 7). Field lengkap: `current_price, market_cap, fully_diluted_valuation, total_volume, price_change_percentage_24h, circulating_supply, total_supply, ath/atl`. |
| `GET /coins/markets?vs_currency=usd` (tanpa category) | ✅ 200 | BTC $47.469, ETH $1.443,79. `order=volume_desc` juga jalan. |
| `GET /coins/markets?vs_currency=usd&category=ai-agents` | ✅ 200 | Item pertama VVV $23,84 (rank 57). Kategori `ai-agents` dan `solana-ecosystem` keduanya valid. |
| `GET /search/trending` | ✅ 200 | Koin #1 saat uji: Official Trump (TRUMP, rank 130, $0,7505, +2,27% 24j). Ada juga `nfts` + `categories` di respons. |
| `GET /coins/{id}` (solana, bonk) | ✅ 200 | BONK: `platforms.solana = DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263`, `detail_platforms.solana.geckoterminal_url` ikut terlampir — jembatan coin-ID ↔ mint address. |
| `GET /coins/{id}/market_chart?vs_currency=usd&days=7` | ✅ 200 | `prices: [[1796086800000, 72.15], …]` (SOL sempat $72–73 seminggu lalu vs $59,05 kini). |
| `GET /simple/price?ids=solana&vs_currencies=usd&include_24hr_change=true` | ✅ 200 | `{"solana":{"usd":59.06,"usd_24h_change":-3.5779}}` |
| `GET /coins/categories/list` | ✅ 200 | Termasuk `ai-agents`, `ai-agent-launchpad`, `ai-meme-coins`, `solana-ecosystem` (asumsi — `solana-ecosystem` terkonfirmasi lewat `/coins/markets?category=`). |
| `GET /onchain/networks/solana/trending_pools` | ✅ 200 | **Pengecualian penting:** endpoint on-chain ini jalan keyless. Pool #1: Blip/WBTC `2SsqUyn6b56CVFYPuntD7Yjz9XMZVVjEq6CFySjof46c`, fdv $280.692, reserve $51.194, vol 24j $867.740, h24 −39,29%. |
| `GET /onchain/networks/solana/new_pools` | ✅ 200 | **Jalan keyless.** Pool terbaru saat uji: DREAM/SOL `FjMYCR7eaZfSEeGhTj71HxDXFgi1EKPAUbg16Z7EruSD`, dibuat 2026-12-08T00:09:02Z (±1 menit sebelum uji), fdv $1.947, reserve $1.737, 4 buys/0 sells. |
| `GET /onchain/networks/solana/tokens/{address}` | ❌ 401 | `error_code 401: "Requests without API key are not allowed for this endpoint."` (diuji dg SOL `So111…11112`). |
| `GET /onchain/networks/solana/tokens/{address}/info` | ❌ 401 | Sama, 401 tanpa key. |
| `GET /onchain/networks/solana/pools/{address}` | ❌ 401 | Sama, 401 (pool `2SsqUyn6…`). |
| `GET /onchain/networks/solana/pools/{address}/top_holders` | ❌ 401 | Sama, 401. (Catatan: path kanonis holder adalah `/tokens/{address}/top_holders` — lihat baris berikut; keduanya 401.) |
| `GET /onchain/networks/solana/tokens/{address}/top_holders` | ❌ 401 | Sama, 401. |
| `GET /onchain/networks/solana/pools/multi/{addresses}` | ❌ 401 | Sama, 401. |
| `GET /onchain/networks/solana/tokens/{address}/pools` | ❌ 401 | Sama, 401 (BONK). |
| `GET /onchain/networks/solana/pools` (top pools) | ❌ 401 | Sama, 401. |
| `GET /onchain/networks/solana/pools/{address}/info` | ❌ 401 | Sama, 401. |
| `GET /onchain/networks/solana/pools/{address}/ohlcv/hour` | ❌ 401 | Sama, 401. |
| `GET /onchain/simple/networks/solana/token_price/{address}` | ❌ 401 | Sama, 401 (BONK) — harga token on-chain per alamat **butuh key di CoinGecko**, padahal di GeckoTerminal gratis (lihat §2). |
| `GET /onchain/search/pools?query=BONK&network=solana` | ❌ 401 | Sama, 401. |
| `GET /onchain/networks` | ❌ 401 | Sama, 401. |
| `GET /onchain/networks/solana/dexes` | ❌ 401 | Sama, 401. |
| `GET /onchain/networks/trending_pools` (tanpa network) | ❌ 401 | Sama, 401 — **versi global butuh key, versi per-network (`/networks/solana/…`) keyless.** Asimetri yang sama berlaku untuk `new_pools` (versi global tidak diuji; asumsikan sama — verifikasi ulang saat build). |
| `GET /onchain/pools/megafilter?page=1&networks=solana` | ❌ 401 | Sama, 401 tanpa key. Host kanonis Pro: `https://pro-api.coingecko.com/api/v3/onchain/pools/megafilter`. |
| `GET /coins/top_gainers_losers?vs_currency=usd&duration=24h` | ❌ 401 | Beda pesan: `error_code 10005: "This request is limited to PRO API subscribers."` — Pro-only, bukan sekadar butuh key Demo. |

### 1b. Contoh respons ringkas (yang jalan)

- **trending_pools (Blip/WBTC):** `fdv_usd "280691.70"`, `market_cap_usd "296599.81"`, `reserve_in_usd "51194.43"`, `price_change_percentage {m5:"6.993", h1:"0.248", h24:"-39.291"}`, `transactions.h24 {buys:8220, sells:6276, unique_traders:3989}`, `volume_usd.h24 "867739.52"`, `pool_created_at "2026-12-06T12:26:44Z"`, `dex: pumpswap`.
- **new_pools (DREAM/SOL):** `fdv_usd "1947.23"`, `market_cap_usd null` (umum untuk pool baru — jangan pakai `market_cap_usd` sebagai filter utama; pakai `fdv_usd` + `reserve_in_usd`), `dex: pump-fun`.

### 1c. Rate limit CoinGecko keyless — yang teramati

- **Tidak ada header rate-limit** di respons (`x-ratelimit-*` tidak dikembalikan; hanya `x-request-id`, `x-runtime`).
- **Burst 12× `/ping` berurutan: 12/12 HTTP 200**, tanpa 429. Jadi batas keyless di atas 12/menit untuk endpoint ringan — tapi jangan jadikan patokan: dokumentasi/skill resmi CoinGecko menyebut Demo ~30/menit dan keyless publik ~10/menit (shared, per IP). Selama riset ini total ~30 panggilan CoinGecko dalam ±6 menit dengan jeda 1–1,5 dtk **tidak pernah 429**.
- **Praktik aman untuk agen:** throttle sendiri ≤ 1 req/2 dtk ke CoinGecko keyless (≈30/menit), cache `coins/markets` + `categories/list`, dan backoff eksponensial saat 429. Semua angka di memo harus dicap waktu pengambilan.

---

## 2. GeckoTerminal API publik TANPA key — `https://api.geckoterminal.com/api/v2`

### 2a. Tabel hasil uji langsung

| Endpoint (tanpa key) | Status | Keterangan |
|---|---|---|
| `GET /networks/solana/trending_pools` | ✅ 200 | Identik isinya dengan CoinGecko on-chain (sumber data sama). Pool #1 Blip/WBTC sama persis. |
| `GET /networks/solana/new_pools` | ✅ 200 | Pool terbaru: `test / xSOL` `758zRis2FYTAD3jwYXXxfaoorgatuz6pHDY61VQJFzm1`, dibuat 00:09:47Z, fdv $1.675, dex `raydium-launchlab`. |
| `GET /networks/solana/tokens/{address}` (SOL) | ✅ 200 | Wrapped SOL: `price_usd "59.088"`, `fdv_usd "813386540"`, `market_cap_usd "812974435"`, `volume_usd.h24 "2202461857"`, `total_supply`, `decimals: 9`, `coingecko_coin_id: "wrapped-solana"`, `relationships.top_pools` (3 pool). |
| `GET /networks/solana/tokens/multi/{addresses}` (BONK) | ✅ 200 | Bonk: `price_usd "0.0000019273"`, `fdv_usd "169596600"`, `market_cap_usd "169596600"`, `volume_usd.h24 "1095586"`, `decimals: 5`. **Batching token bekerja — hemat kuota.** |
| `GET /networks/solana/tokens/{address}/info` (BONK) | ✅ 200* | `websites, discord_url, twitter_handle "bonk_inu", description, image.{thumb,small,large}, banner_image_url, coingecko_coin_id "bonk"`. *Sempat 429 sekali saat burst, lalu **200 setelah jeda ~45 dtk** → 429 itu rate-limit, bukan key-gating. |
| `GET /networks/solana/tokens/{address}/pools` (BONK) | ✅ 200 | Pool utama Bonk/SOL `5zpyutJu9ee6jFymDGoK7F6S5Kczqtc9FomP3ueKuyA9`, fdv $169,67 jt, vol 24j $450.813. |
| `GET /networks/solana/pools/{address}` | ✅ 200 | Sama seperti trending + field ekstra **`locked_liquidity_percentage: "100.0"`** dan `pool_fee_percentage` — berguna untuk red flag likuiditas. |
| `GET /networks/solana/pools/{address}/ohlcv/hour?limit=3` | ✅ 200 | `ohlcv_list: [[timestamp, open, high, low, close, volume], …]` + `meta.base/quote` (nama, simbol, alamat, `coingecko_coin_id`). |
| `GET /networks/solana/pools/{address}/trades` | ✅ 200 | Trade terakhir BONK/SOL: `kind "sell"`, `volume_in_usd "0.425"`, `tx_hash`, `tx_from_address`, `block_number 478785157`, `is_anomalous: false`. |
| `GET /search/pools?query=BONK&network=solana` | ✅ 200 | Alternatif keyless untuk pencarian pool (di CoinGecko butuh key). |
| `GET /networks` | ✅ 200 | Daftar network (eth, bsc, polygon_pos, …). |
| `GET /networks/solana/pools/{address}/top_holders` | ❌ 404 | `{"status":404,"error":"Not Found"}` — **endpoint ini tidak ada di GeckoTerminal.** |
| `GET /networks/solana/tokens/{address}/ohlcv/day?limit=3` | ❌ 401 | `{"errors":[{"status":"401","title":"Unauthorized"}]}` — **OHLCV per token butuh key** (berbeda dengan OHLCV per pool yang gratis). Pakai **pool OHLCV** sebagai pengganti. |

### 2b. Field penting (pool & token)

- **Pool:** `address, name ("Blip / WBTC"), pool_created_at, fdv_usd, market_cap_usd (bisa null di pool baru), reserve_in_usd, base_token_price_usd, price_change_percentage {m5,m15,m30,h1,h6,h24}, transactions {buys,sells,buyers,sellers,unique_traders} per window, volume_usd per window, locked_liquidity_percentage, dex.id, relationships.base_token/quote_token`.
- **Token:** `address, name, symbol, decimals, image_url, coingecko_coin_id, total_supply, normalized_total_supply, price_usd, fdv_usd, market_cap_usd, volume_usd.h24, total_reserve_in_usd, top_pools`.
- **Yang TIDAK ada di GeckoTerminal:** holder count, top holders, distribusi holder, mint/freeze authority, audit/honeypot flag. Itu harus datang dari Solana RPC (§3) atau dari CoinGecko ber-key.

### 2c. Rate limit GeckoTerminal — yang teramati

- **Tidak ada header rate-limit** di respons.
- **Terdokumentasi (dukungan resmi CoinGecko + banyak sumber): 30 calls/menit, tanpa key, API masih Beta.** Satu sumber (Codex) menyebut keyless publik ~10/menit shared — angka pastinya tidak bisa dipastikan dari header; yang teramati: **satu 429 muncul setelah ~10 panggilan GT dalam ±60 dtk** (pada `/tokens/{address}/info`), dan panggilan yang sama berhasil setelah jeda 45 dtk. Ini konsisten dengan 30/menit (atau lebih ketat per IP bersama).
- **Praktik aman:** throttle sendiri **≤ 20 panggilan/menit** (jeda ≥3 dtk), pakai endpoint `multi` untuk batching token/pool, cache `trending/new_pools` 60 dtk, backoff eksponensial + `Retry-After` saat 429. Jangan polling tiap detik — desain agen ini **harian + on-demand per token**, bukan real-time tick.

---

## 3. Solana RPC publik TANPA key — `https://api.mainnet-beta.solana.com`

### 3a. Tabel hasil uji langsung

| Metode | Status | Keterangan |
|---|---|---|
| `getAccountInfo` USDC (`EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v`, `jsonParsed`) | ✅ 200 | `program "spl-token"`, `space 82`, `owner TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA`. `info: {decimals:6, supply:"8399835569450775", mintAuthority:"BJE5MMbqXjVwjAF7oxwPYXnTXDyspzZyt4vwenNw5ruG", freezeAuthority:"7dGbd2QZcCKcTndnHcTL8q7SMVXAkp688NTQYwrRCrar", isInitialized:true}`. Slot 478784687, apiVersion `4.5.0-rc.1`. |
| `getAccountInfo` BONK (`DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263`, `jsonParsed`) | ✅ 200 | `info: {decimals:5, supply:"8799426219203666111", mintAuthority:null, freezeAuthority:null, isInitialized:true}` — **contoh ideal "aman" untuk skor keamanan: mint & freeze authority sudah dicabut.** |
| `getTokenSupply` USDC | ✅ 200 | `uiAmount 8399835569.450775, decimals 6`. |
| `getSlot` | ✅ 200 | Slot 478784718 — RPC sehat. |
| `getTokenLargestAccounts` BONK | ❌ 429 persisten | `{"code":429,"message":"Too many requests for a specific RPC call"}` — **gagal 2×, termasuk setelah jeda ±60 dtk** (dan USDC juga 429). Bukan sekali-sekali: metode ini di-throttle per-metode di RPC publik bersama. |

### 3b. Kesimpulan keamanan on-chain

- ✅ **Mint authority / freeze authority BISA dibaca tanpa key** dari `getAccountInfo` + `encoding: "jsonParsed"`: field `data.parsed.info.mintAuthority` dan `freezeAuthority` (`null` = sudah dicabut = bagus; alamat aktif = red flag). Juga `decimals`, `supply`, `isInitialized`.
- ⚠️ **Holder concentration TIDAK bisa diandalkan dari RPC publik**: `getTokenLargestAccounts` 429 persisten. Jangan jadikan itu jalur utama. Opsi: (a) tandai skor holder sebagai "data tidak tersedia" secara transparan di memo (jujur > mengarang); (b) pakai proxy yang tersedia keyless — `unique_traders` per window dari GeckoTerminal + jumlah trade buys/sells — sebagai sinyal distribusi kasar; (c) **bila nanti memakai Analyst key hadiah (form akses s.d. 12 Des, lihat §4)**, pakai `GET /onchain/networks/solana/tokens/{address}/top_holders` CoinGecko sebagai sumber holder resmi.
- Catatan: `getTokenSupply` jalan, tapi `total_supply` GeckoTerminal sudah memberi angka yang sama — RPC hanya perlu untuk otoritas mint/freeze.

---

## 4. Long Tail Builder Kit — `https://faint-thicket-5vqq.here.now`

- **Yang berhasil dibaca (8 Des 2026 00:12 UTC, 80 baris teks):** halaman landing kit. Isi: hackathon 1–15 Des 2026; "Free Analyst access, one-line AI setup and four working reference builds, one per track"; klaim cakupan API: 52M+ token, 360+ network, 2.000+ exchange, 13+ tahun data historis; **setiap resep berjalan di browser, menampilkan endpoint CoinGecko di balik setiap bagian layar ("Show the API"), dan source-nya ada di GitHub untuk dijalankan dengan key sendiri**; aturan: "A recipe with a new skin won't be considered for prizes" (resep yang hanya ganti kulit tidak dihitung), "Never commit API keys" (`.env` + `env.example`), wajib atribusi "Data by CoinGecko API".
- **Contoh request yang ditampilkan di landing:** `GET https://pro-api.coingecko.com/api/v3/onchain/simple/networks/solana/token_price/So111…11112?include_24hr_price_change=true` + header `x-cg-pro-api-key` — yaitu **harga on-chain live SOL dari pool** ("Live SOL price and 24h change from onchain pools. Swap in any Solana token address.").
- **Keterbatasan pembacaan:** resep per track adalah aplikasi interaktif di browser (toggle "Show the API" + tur); fetch teks tidak mengekspos isi resep AI Agents ("24/7 market agent") secara utuh. Yang terverifikasi dari listing track AI Agents di Superteam Earn (`https://superteam.fun/earn/listing/long-tail-ai-agents-with-coingecko-data/`):
  - Resep contoh track ini bernama **"24/7 market agent"**.
  - **Lima ide starter resmi track (sangat relevan — dua di antaranya hampir sama dengan Longtail Scout):**
    1. **Token due-diligence agent** — input ticker/alamat token → kumpulkan price history, liquidity, holder concentration, security flags, same-category comparables → tulis memo singkat yang setiap angkanya tertaut ke datanya. Data: CoinGecko MCP, categories, Token Info, top holders, pools.
    2. (ide 2 tidak terbaca lengkap di ringkasan — tidak dikarang di sini)
    3. **Treasury agent untuk Squads multisig** — pantau runway stablecoin / eksposur token tunggal, draft proposal rebalance.
    4. **New-pool scout** — saring pool Solana baru dengan aturan sendiri, buang risiko jelas (mint authority masih live, likuiditas tipis), posting brief harian singkat + alasan ke Telegram/Discord. Data: megafilter, Token Info, recent trades.
    5. **Price check untuk agent trades** — plugin Solana Agent Kit / MCP yang membandingkan quote swap vs harga pasar CoinGecko, blokir bila gap terlalu lebar.
  - **Analyst gratis:** klaim via form akses **s.d. 12 Des 2026 23:59 UTC** (butuh profil Earn — ini pendaftaran hackathon, bukan bagian riset ini dan TIDAK dilakukan di sini); key Analyst: 500k calls, 500 RPM, gratis s.d. 31 Des; endpoint eksklusif: **onchain megafilter** + WebSocket streaming.
- **Implikasi anti-duplikasi untuk Longtail Scout:**
  - **Jangan** membangun "24/7 market agent" generik, "new-pool scout" ala ide #4, atau "token due-diligence agent" ala ide #1 **dengan fitur yang sama persis**. Diferensiasi yang direncanakan dan harus dipertahankan: (a) **skor 0–100 transparan dengan bobot + rumus yang dipublikasikan di memo** (bukan sekadar memo naratif); (b) **red-flag engine berbasis bukti on-chain mandiri** (mint/freeze authority dari RPC publik — bukan dari field CoinGecko); (c) **komparasi kategori sistematis** (`ai-agents` vs `solana-ecosystem` via `/coins/markets?category=` + `/coins/categories`) — resep kit tidak menonjolkan ini; (d) **watchlist harian yang dipublikasikan sebagai artefak** dengan tautan sumber per angka; (e) **arsitektur keyless-first** (semua fitur inti jalan tanpa key — resep kit justru mengasumsikan Pro API key).
  - Resep lain yang disebut di liputan (bukan resep AI Agents, tapi tetap jangan diduplikasi): screener tokenized stocks + komparasi issuer saham tokenisasi yang sama (track Trading), dan "Screener with a decision log" (track Trading). Longtail Scout tetap di token long-tail Solana, bukan saham tokenisasi.

---

## 5. Klasifikasi endpoint: Demo/Public vs Analyst/Pro

Sumber: `https://docs.coingecko.com/reference/endpoint-overview` (Pro, update 2026-12-01) vs `https://docs.coingecko.com/demo/reference/endpoint-overview` (Demo/Keyless, update 2026-11-23) + uji langsung §1–2.

| Kelas | Arti | Contoh relevan |
|---|---|---|
| **Keyless (tanpa key sama sekali)** — subset kecil dari Demo | Jalan di `api.coingecko.com/api/v3` tanpa header key. | `/ping`, `/simple/price`, `/coins/markets`, `/coins/{id}`, `/coins/{id}/market_chart`, `/search/trending`, `/coins/categories/list`, `/onchain/networks/solana/trending_pools`, `/onchain/networks/solana/new_pools` (dua terakhir ini pengecualian on-chain). |
| **Demo (butuh free Demo API key, `x-cg-demo-api-key`)** | Terdaftar di Demo overview, tapi **401 tanpa key**. Uji langsung membuktikan: daftar Demo ≠ keyless. | Hampir semua `/onchain/*` lain: `/onchain/networks/{network}/tokens/{address}`, `/tokens/{address}/info`, `/pools/{address}`, `/pools/multi`, `/pools/{address}/info`, `/pools/{address}/ohlcv`, `/tokens/{address}/pools`, `/onchain/simple/.../token_price`, `/onchain/search/pools`, `/onchain/networks`, `/dexes`, `/onchain/networks/trending_pools` (global). Catatan: skill resmi CoinGecko menegaskan "Keyless can't call /onchain (401) — use api.geckoterminal.com/api/v2 instead"; dua pengecualian per-network di atas adalah temuan uji langsung, bukan janji dokumentasi — **jangan jadikan keduanya satu-satunya jalur scan** (lihat §6). |
| **Analyst / Pro (butuh key berbayar)** | Tidak ada di Demo overview, atau dilabeli eksklusif; host `pro-api.coingecko.com`. | **`/onchain/pools/megafilter`** (Analyst ke atas — dikonfirmasi artikel resmi CoinGecko "Megafilter … available on the Analyst tier or above", `https://pro-api.coingecko.com/api/v3/onchain/pools/megafilter?page=1&networks=solana…`), **`/coins/top_gainers_losers`** (error 10005 Pro-only), **holder endpoints** (`/tokens/{address}/top_holders`, `/holders_chart`), **wallet endpoints** (`/wallets/{address}/balances`, `/pnl`, `/transfers`, `/trades`), **`/coins/megafilter`** (versi coin), **WebSocket streaming** (Basic ke atas), `/onchain/.../trades/range`, `/top_traders`, `/liquidity_events`. |
| **GeckoTerminal (tanpa key, Beta)** | `api.geckoterminal.com/api/v2`, 30 calls/menit terdokumentasi. | Semua yang di §2 — ini **pengganti keyless untuk seluruh `/onchain/*` yang 401 di CoinGecko**, kecuali holder & token-OHLCV. |

**Megafilter — detail:** dokumentasi di `https://www.coingecko.com/learn/megafilter-endpoint` dan `https://docs.coingecko.com/reference/endpoint-overview` (§ Onchain → Pools → `/onchain/pools/megafilter`). Filter: `networks`, `dexes`, `fdv_usd_min/max`, `h24_volume_usd_min`, `reserve_in_usd_min`, `sort` (mis. `h6_trending`, `pool_created_at_desc`), `checks` (mis. `no_honeypot`, `good_gt_score`). **Butuh Analyst plan atau lebih tinggi + API key; tanpa key 401 (teruji).** Longtail Scout **tidak boleh** bergantung pada megafilter di jalur keyless — gantikan dengan kombinasi GT `new_pools` + `trending_pools` + filter lokal (lihat §6).

---

## 6. Rekomendasi arsitektur data Longtail Scout (keyless-first)

Prinsip: **GeckoTerminal = sumber on-chain utama; CoinGecko keyless = sumber coin/kategori; Solana RPC = sumber keamanan; semua angka dicap waktu + bertaut ke URL sumber di memo.** Budget kuota harian (estimasi): scan 2× GT list + ~20 token × ~4 panggilan GT + ~10 panggilan CG + ~20 RPC ≈ **< 150 panggilan/hari** — jauh di bawah 30/menit bila dijeda ≥3 dtk dan dijalankan 1× sehari + on-demand.

| Fitur agen | Endpoint utama (tanpa key) | Cadangan / catatan |
|---|---|---|
| **Scan — pool baru** | GT `GET /networks/solana/new_pools` (+ CG keyless `/onchain/networks/solana/new_pools` sebagai cross-check; keduanya 200) | Filter lokal: `pool_created_at` ≤24j, `fdv_usd`, `reserve_in_usd` ≥ ambang, `dex` dikenal (pump-fun, pumpswap, raydium-launchlab), `transactions.h24.unique_traders` > 0. **Bukan megafilter** (butuh Analyst). |
| **Scan — trending / momentum** | GT `GET /networks/solana/trending_pools` | Ambil `price_change_percentage.h24/h6`, `volume_usd.h24`, `transactions.h24`. |
| **Scan — kategori & komparasi** | CG `GET /coins/markets?category=solana-ecosystem` dan `?category=ai-agents` (+ `order=volume_desc`/`market_cap_desc`, `per_page=250` dipaginasi) | Bandingkan token vs median kategori (mcap, vol 24j, perubahan 24j). `GET /coins/categories` untuk konteks kategori. |
| **Due-diligence — identitas & harga token** | GT `GET /networks/solana/tokens/multi/{addresses}` (batch!) → `price_usd, fdv_usd, market_cap_usd, volume_usd.h24, decimals, total_supply, coingecko_coin_id` | Bila `coingecko_coin_id` ada → CG `GET /coins/{id}` untuk `platforms`, deskripsi, `market_cap_rank`, ATH/ATL. |
| **Due-diligence — metadata & sosial** | GT `GET /networks/solana/tokens/{address}/info` → `websites, twitter_handle, discord_url, telegram_handle, description` | Red flag bila: tanpa website/sosial, deskripsi kosong, atau `coingecko_coin_id` null (belum terindeks). |
| **Due-diligence — pool & likuiditas** | GT `GET /networks/solana/tokens/{address}/pools` → pool utama; GT `GET /networks/solana/pools/{address}` → `reserve_in_usd`, `locked_liquidity_percentage`, `fdv_usd`, `pool_created_at` | Red flag: `reserve_in_usd` kecil, `locked_liquidity_percentage` rendah/null, pool berumur <1 jam + volume didominasi sedikit trader. |
| **Due-diligence — pergerakan harga** | GT `GET /networks/solana/pools/{address}/ohlcv/hour` (bukan token-OHLCV — yang itu 401) + CG `GET /coins/{id}/market_chart?days=7` bila ada coin-ID | Hitung volatilitas, drawdown, dan perubahan h24/h6 dari field pool `price_change_percentage`. |
| **Due-diligence — aktivitas & wash-trade** | GT `GET /networks/solana/pools/{address}/trades` → `kind, volume_in_usd, is_anomalous, tx_from_address` | Sinyal: rasio buys/sells ekstrem, `unique_traders` kecil vs volume besar, trade `is_anomalous`. |
| **Holder — konsentrasi** | ⚠️ **TIDAK ADA sumber keyless yang andal** (lihat §3b) | Desain: skor holder = "tidak tersedia — tidak dinilai" (transparan di memo) + proxy kasar (`unique_traders`, sebaran buys/sells). **Bila Analyst key diklaim (form s.d. 12 Des):** CG `GET /onchain/networks/solana/tokens/{address}/top_holders` + `holders_chart` sebagai sumber resmi. Jangan pakai `getTokenLargestAccounts` RPC publik sebagai jalur utama (429 persisten). |
| **Keamanan — mint/freeze authority** | Solana RPC `getAccountInfo` + `encoding jsonParsed` → `mintAuthority`, `freezeAuthority`, `decimals`, `supply` | Skor: `mintAuthority null` + `freezeAuthority null` = lolos (contoh BONK); salah satu aktif = red flag berat (contoh USDC — wajar untuk stablecoin, tapi red flag untuk memecoin long-tail). Satu RPC call per token; throttle ≥1 dtk; retry 429 dengan backoff. |
| **Trending narasi** | CG `GET /search/trending` + `GET /simple/price` | Untuk konteks harian di watchlist (bukan sinyal beli). |
| **Pencarian alamat → pool** | GT `GET /search/pools?query={…}&network=solana` | Pengganti keyless untuk CG `/onchain/search/pools` (401). |

### Aturan operasional (tulis ke dalam agen)

1. **Throttle:** GT ≤20/menit (jeda ≥3 dtk), CG keyless ≤30/menit (jeda ≥2 dtk), RPC ≥1 dtk/call; backoff eksponensial di 429; cache respons mentah (JSON) per token/hari agar memo bisa diaudit.
2. **Fallback berlapis:** bila GT 429 → tunggu 60 dtk lalu ulangi sekali; bila masih gagal → pakai CG keyless `trending/new_pools` untuk scan dan tandai field token-level sebagai "tertunda". Bila RPC 429 → tandai otoritas sebagai "belum terverifikasi", jangan asumsikan aman.
3. **Jangan pernah** mengarang angka holder, audit, atau honeypot — bila sumbernya butuh key, tulis "tidak tersedia (butuh Analyst)" di memo.
4. **Atribusi wajib:** setiap angka di memo/watchlist bertaut ke URL sumber (GT pool/token, CoinGecko coin, Solana Explorer untuk mint) + label "Data by CoinGecko API" (syarat kit) dan cap waktu WIB.
5. **Keputusan kunci yang masih terbuka untuk Mr Danil (bukan riset ini):** apakah akan klaim Analyst gratis via form akses **sebelum 12 Des 2026 23:59 UTC** — klaim itu membuka megafilter + top_holders + token_price on-chain, tapi butuh pendaftaran (profil Earn) dan key harus disimpan di `.env`, tidak pernah di-commit. Riset ini TIDAK melakukan klaim tersebut. Tanpa klaim, agen tetap bisa jalan penuh kecuali skor holder.

---

## 7. Batasan & yang belum terverifikasi

- Uji dilakukan dari satu IP/VM; rate limit keyless bersifat **shared per IP** — angka 429 bisa berbeda di lingkungan deployment.
- `GET /onchain/networks/new_pools` (global) dan beberapa endpoint Demo lain tidak diuji keyless satu per satu; pola yang teramati: **hanya varian per-network `trending/new_pools` yang keyless**, sisanya 401.
- GT `/tokens/{address}/ohlcv` 401 diamati sekali — kemungkinan key-gated; belum diuji ulang setelah cooldown panjang. Gunakan pool-OHLCV (teruji 200) dan anggap token-OHLCV tidak tersedia keyless sampai terbukti sebaliknya.
- Isi resep "24/7 market agent" di Builder Kit tidak bisa diekstrak lewat fetch teks (aplikasi interaktif); ringkasan §4 bersandar pada halaman landing kit + listing track resmi Superteam. Bila butuh detail resep, buka kit di browser dan aktifkan "Show the API".
- Harga/contoh di laporan ini adalah **cuplikan saat uji (8 Des 2026 ~07:10 WIB)** — SOL $59,05–59,11; BTC $47.469; slot Solana 478.784.687 — bukan data live saat laporan dibaca.

## Sumber

- CoinGecko API v3 (uji langsung): `https://api.coingecko.com/api/v3/...`
- GeckoTerminal API v2 (uji langsung): `https://api.geckoterminal.com/api/v2/...`
- Solana RPC (uji langsung): `https://api.mainnet-beta.solana.com`
- Long Tail Builder Kit: `https://faint-thicket-5vqq.here.now`
- Endpoint Overview Pro: `https://docs.coingecko.com/reference/endpoint-overview`
- Endpoint Overview Demo/Keyless: `https://docs.coingecko.com/demo/reference/endpoint-overview`
- Track AI Agents (Superteam Earn): `https://superteam.fun/earn/listing/long-tail-ai-agents-with-coingecko-data/`
- Megafilter: `https://www.coingecko.com/learn/megafilter-endpoint`
- Rate limit GeckoTerminal (dukungan CoinGecko): `https://support.coingecko.com/articles/6867086195-does-geckoterminal-have-an-api` (30 calls/menit)
