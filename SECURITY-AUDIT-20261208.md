# SECURITY AUDIT — Longtail Scout (pre-submit check)

- **Tanggal:** 8 Des 2026
- **Target:** `~/workspace/web3-bounties/long-tail-ai-agent/` (1.287 baris: `scout/*.py`, `requirements.txt`, `.env.example`, `.gitignore`, `README.md`, `PLAN.md`)
- **Mode:** guidance / review terfokus (skill `~/workspace/custom-skills/security-audit/SKILL.md`); bukan workflow 6 fase penuh. Read-only terhadap repo — tidak ada file repo yang diubah kecuali laporan ini.
- **Metode:** baca semua file sumber + verifikasi lokal dengan fixture sintetis di `/tmp` memakai `.venv` repo (tanpa probe endpoint live: tidak ada panggilan ke `api.coingecko.com`, GeckoTerminal, atau Solana RPC dari audit ini; tidak ada data yang dikirim keluar VM; tidak ada akun/token yang dibuat).
- **Bukan repo git** (`git log/status` gagal: bukan repositori git), jadi tidak ada commit yang dirujuk.

## Ringkasan eksekutif

Agen ini pada dasarnya sudah dirancang dengan benar untuk ancaman utamanya: read-only, tanpa auth/transaksi, tanpa `subprocess`/shell, tanpa deserialisasi berbahaya (hanya `resp.json()` + `json.dump`), semua default HTTPS dengan verifikasi TLS bawaan `requests`, timeout 20 dtk di semua klien, API key hanya lewat env/`.env` dan tidak pernah di-log maupun di-commit (`.gitignore` menutup `.env`, `*.key`, `*.pem`, `out/`).

Tidak ada temuan **Critical** atau **High**. Namun ada **2 temuan Medium yang nyata dan terverifikasi secara lokal**, dan keduanya menyentuh klaim inti produk:

1. **Path traversal lewat nama file memo** — mint yang tidak divalidasi dari API/CLI mengalir mentah ke `out/memos/<mint>.md` dan dapat menulis ke luar direktori memo (termasuk path absolut).
2. **Angka `NaN`/`inf` dari API tak tepercaya mem-bypass veto dan menggelembungkan skor** — token dengan mint authority live + likuiditas tak diketahui lolos sebagai NEUTRAL 65,6 padahal dengan likuiditas 0 yang jujur ia REJECTED 28,1.

Keduanya bisa diperbaiki dengan perubahan kecil (validasi mint + penolakan non-finite di `_f`), sehingga verdict di bawah adalah **FAIL bersyarat**: perbaiki M-01 dan M-02, lalu gate ini lolos.

## Verdict

# ❌ FAIL (pre-submit gate) — bersyarat

**Bukan** kegagalan katastrofik: tidak ada RCE, kebocoran kredensial, atau eksekusi kode. Gate gagal karena 2 temuan Medium menyangkut integritas skor (klaim utama hackathon) dan penulisan file di luar direktori yang dimaksud. Setelah M-01 + M-02 diperbaiki dan diuji ulang dengan fixture yang sama, verdict yang diharapkan: **PASS**. Temuan Low/Info boleh diperbaiki bersamaan atau dicatat sebagai utang teknis, bukan penghalang submit.

## Jumlah temuan

| Tingkat | Jumlah |
|---|---|
| Critical | 0 |
| High | 0 |
| Medium | 2 |
| Low | 4 |
| Info | 3 |
| **Total** | **9** |

---

## Temuan Medium

### M-01 — Path traversal: mint tak tervalidasi menjadi nama file memo (tulis di luar `out/memos/`)

- **Bukti:** `scout/memo.py:183-190` — `write_memo()`:
  ```python
  memos_dir = os.path.join(out_dir, "memos")
  os.makedirs(memos_dir, exist_ok=True)
  path = os.path.join(memos_dir, f"{data.get('mint', 'unknown')}.md")
  with open(path, "w", encoding="utf-8") as fh:
  ```
  Tidak ada validasi/sanitasi `mint` di mana pun sebelum titik ini. Sumber mint: (a) `--token <mint>` CLI langsung (`scout/run.py:do_token`, `data["mint"] = mint`); (b) data API GeckoTerminal via `_base_mint()` (`scout/run.py:66-72`) yang mengambil `relationships.base_token.data.id` mentah setelah prefix `solana_` tanpa validasi format base58/panjang.
- **Verifikasi lokal (fixture, `/tmp`):** `write_memo("/tmp/audit-scout/out", {"mint": "../../pwn1", ...})` menulis ke `/tmp/audit-scout/pwn1.md` (keluar dari `out/memos/`); mint absolut `"/tmp/audit-scout/abs-pwn"` menulis ke `/tmp/audit-scout/abs-pwn.md` (`os.path.join` membuang prefix saat komponen absolut). File-file bukti dihapus setelah pengujian.
- **Dampak konkret:** principal yang dirugikan adalah operator (pemilik VM/repo) dan integritas repo; resource-nya file `*.md` apa pun yang dapat dijangkau path relatif/absolut — misalnya mint `../../README` menimpa `README.md` repo dengan isi memo (konten memo sebagian dikendalikan penyerang lewat nama/simbol token dari API). Blast radius terbatas pada file `.md` (ekstensi dipaksa) dan isi memo, bukan eksekusi kode — karena itu Medium, bukan High. Prekondisi tidak umum (butuh respons API yang crafted / pool dengan relationship id aneh — GeckoTerminal normalnya mengembalikan mint base58 asli), tapi boundary-nya nyata: data API eksternal → tulis file operator tanpa validasi.
- **Catatan batas:** untuk `--token`, operator sendiri yang memasok mint, jadi itu self-impact dan bukan temuan tersendiri; temuan ini berdiri pada jalur API (`--scan`) di mana mint berasal dari pihak luar.
- **Perbaikan minimal:** validasi mint sekali di titik masuk — terima hanya base58 32–44 karakter (samakan dengan cek yang sudah ada di `scout/solana.py:55`), tolak selain itu sebelum `write_memo`/pemanggilan API; di `write_memo`, bangun path lalu asertikan `os.path.realpath(path)` berada di dalam `realpath(memos_dir)` dan tolak bila tidak. Uji regresi: mint `../x`, `/abs/x`, dan `a/b` harus ditolak, bukan ditulis.

### M-02 — `NaN`/`inf` dari API mem-bypass veto dan menggelembungkan skor

- **Bukti:** `scout/score.py:64-76` — `_f()` mengembalikan `float(value)` apa adanya (termasuk `nan`/`inf` dari string `"nan"`/`"inf"` yang bisa dikirim API sebagai JSON string), dan `_clamp()` di `scout/score.py:74-75` (`max(lo, min(hi, x))`) berperilaku salah pada NaN: `_clamp(float("nan"))` terverifikasi mengembalikan `100.0`, dan `_log_scale(float("nan"))` juga `100.0`. Akibatnya perbandingan veto di `scout/score.py:194` (`liquidity < 10_000`) dan `:200` (`top10 > 80`) bernilai `False` untuk NaN, sehingga veto tidak menyala.
- **Verifikasi lokal (fixture):** token dengan `mint_authority` live, `liquidity_usd="nan"`, `price_change_h24="nan"`, `buys_h24="inf"`, `pool_age_hours=5.0` → `check_vetoes()` = `[]`, `score_token()` = **65,6 NEUTRAL** (liquidity 80,0; momentum 100,0; novelty 100,0). Token yang sama dengan angka jujur (`liquidity_usd=0`, dst.) → veto live-mint menyala, skor **28,1 REJECTED**. Selisih ini adalah manipulasi skor oleh input tak tepercaya, bukan sekadar crash parser.
- **Dampak konkret:** principal yang dirugikan adalah operator/juri yang mempercayai skor dan daftar REJECTED; resource-nya integritas watchlist/memo. Token berbahaya (mint live + likuiditas tak diketahui) dapat tampil sebagai kandidat layak, tepat berlawanan dengan janji "red-flag veto" di README. Prekondisi: API mengembalikan string non-finite — jarang dari penyedia sehat, tapi sepenuhnya dalam kendali data tak tepercaya dan tidak ditangani di satu baris pun.
- **Perbaikan minimal:** di `_f()` (dan `_f()` kembar di `scout/run.py:49-53`): tolak non-finite — `if not math.isfinite(v): return default` setelah `float(value)`; terapkan pola yang sama di `scout/memo.py:_usd/_pct` bila perlu. Uji regresi: fixture di atas harus menghasilkan REJECTED (atau minimal skor terdegradasi seperti angka 0), bukan 65,6 NEUTRAL. Bonus: `_clamp()` dibuat NaN-safe (`if x != x: return lo`).

---

## Temuan Low

### L-01 — Mint/pool address diinterpolasi mentah ke path URL API (tanpa URL-encoding & tanpa validasi format)

- **Bukti:** `scout/coingecko.py:76,79,82,86` dan `scout/geckoterminal.py:85,94,98,102,106,111` — semua memakai f-string `f"/networks/solana/tokens/{address}"`; `scout/geckoterminal.py:87-90` `tokens_multi()` menggabung alamat dengan `","` tanpa encoding. Tidak ada validasi `--token`/`--watch` sebelum panggilan API (berbeda dengan `scout/solana.py:55` yang sudah memvalidasi panjang mint 32–44 sebelum RPC).
- **Dampak konkret:** mint berisi `/`, `?`, `#`, atau `,` dapat mengubah path/query panggilan (mis. menjangkau endpoint lain di host API yang sama) atau memecah batch `tokens_multi` menjadi alamat-alamat tambahan. Terbatas pada host API yang sama, metode GET, tanpa kredensial di URL — tidak ada eksfiltrasi key; dampaknya kebingungan endpoint / data salah / potensi SSRF ringan ke host API itu sendiri.
- **Perbaikan minimal:** validasi format mint (base58 32–44) di `do_token`/`do_watch` sebelum panggilan apa pun; `urllib.parse.quote(address, safe="")` saat membangun path; di `tokens_multi`, tolak alamat yang mengandung `,`/`/`.

### L-02 — Markdown injection: nama/simbol dari API dirender tanpa escaping ke memo & watchlist

- **Bukti:** `scout/memo.py:65,67` (judul memo memakai `name`/`symbol` mentah), `:73,81` (veto/warning mentah), `:124-128` (tabel), dan `scout/run.py:250-256` (baris tabel watchlist memakai `symbol`/`name` mentah). Tidak ada escaping Markdown di mana pun.
- **Verifikasi lokal:** `render_memo()` dengan `symbol="A](https://evil.example/x"` dan `name="Evil\n| injected | row |"` menghasilkan baris `| injected | row | (A](https://evil.example/x) — due-diligence memo` — struktur tabel/heading rusak dan link eksternal dapat disisipkan.
- **Dampak konkret:** pembuat token (pihak tak tepercaya) dapat menyisipkan link phishing/menyesatkan dan merusak tata letak memo/watchlist yang dibaca operator/juri. Markdown yang dirender (mis. GitHub) men-sanitasi HTML/script, jadi bukan XSS — dampaknya penipuan visual / integritas dokumen, bukan eksekusi kode.
- **Perbaikan minimal:** escape `|`, `[`, `]`, `(`, `)`, backtick, dan newline pada `name`/`symbol` (dan veto/warning) sebelum interpolasi; atau render nama dalam code span. Uji regresi dengan fixture di atas.

### L-03 — Crash tak tertangani pada JSON API bertipe tak terduga & angka non-numerik (DoS scan lokal)

- **Bukti:**
  - `scout/coingecko.py:24-71` / `scout/geckoterminal.py:29-71`: `_get()` mengembalikan `resp.json()` tanpa memeriksa tipe; pemanggil langsung memakai `.get()` — mis. `scout/run.py:104` (`resp.get("data")`), `scout/run.py:200` (`resp.get("data")`), `scout/solana.py:41` (`.get("result")`). Terverifikasi: `["x"].get("data")` → `AttributeError`.
  - `scout/run.py:130-131` dan `:374-375`: `int(_f(...))` untuk `unique_traders_h24` — terverifikasi `int(float("inf"))` → `OverflowError`, `int(float("nan"))` → `ValueError`, keduanya tak tertangkap.
  - `scout/solana.py:72-91` `wallet_token_balances()`: `float(bal.get("uiAmount") or 0)` di `:85` tanpa try/except (string non-numerik → `ValueError`); rantai `.get()` berasumsi `account`/`data`/`parsed` berupa dict (nilai `None` → `AttributeError`); mint `None` dari RPC lalu diteruskan ke `tokens_multi()` (`scout/run.py:do_watch`) yang crash `TypeError` pada `",".join(...)` (terverifikasi).
- **Dampak konkret:** satu respons API/RPC aneh menggagalkan seluruh scan (`--scan` berhenti dengan traceback, tanpa watchlist) atau `--watch`. Ini DoS terhadap operator sendiri oleh data tak tepercaya; tidak ada korupsi data atau eskalasi.
- **Perbaikan minimal:** di `_get()`, kembalikan `None` bila `resp.json()` bukan `dict` (atau bukan `list` untuk `markets()`); bungkus `int(_f(...))` dengan `math.isfinite` check (setelah perbaikan M-02, sebagian tertutup — tetap pertahankan guard); di `wallet_token_balances()`, tangani `float()` dengan try/except dan lewati entri tanpa `mint` string.

### L-04 — `--watch`: tidak ada batas jumlah mint & tidak ada validasi alamat wallet

- **Bukti:** `scout/solana.py:72-91` — `wallet_token_balances()` tidak memvalidasi format/panjang wallet (berbeda dengan `mint_authorities()` di `:55`); `scout/run.py:do_watch` meneruskan semua mint dari RPC ke satu panggilan `tokens_multi()` tanpa batas.
- **Dampak konkret:** wallet dengan ratusan token account menghasilkan satu URL batch yang sangat panjang (risiko 414/penolakan server, pemborosan kuota) dan panggilan RPC dengan alamat arbitrer. Dampak operasional kecil; tidak ada kebocoran data (saldo hanya dicetak ke stdout operator sendiri).
- **Perbaikan minimal:** validasi wallet base58 32–44 seperti mint; potong/batch `tokens_multi` per ≤30 mint (batas yang sudah didokumentasikan di docstring `geckoterminal.py:88`).

---

## Temuan Info

### I-01 — Penanganan API key sudah benar; dua celah kecil di sekitarnya

- **Yang sudah benar (terverifikasi):** key hanya dari env/`.env` (`scout/config.py:28`); header `x-cg-demo-api-key` (`scout/coingecko.py:21`); tidak ada `print` nilai key — `scout/run.py:442` hanya mencetak `set/not set`; `load_dotenv()` (`scout/run.py:34-46`) tidak me-log nilai dan tidak menimpa env yang sudah ada; `.gitignore` menutup `.env`, `*.key`, `*.pem`, `out/`, `.venv/`; `.env.example` hanya berisi placeholder.
- **Celah kecil:** (a) `.gitignore` tidak menutup varian `.env.*` (mis. `.env.local`) — bila operator menyalin `.env` ke nama itu, key bisa ter-commit; (b) `COINGECKO_BASE_URL` / `GECKOTERMINAL_BASE_URL` / `SOLANA_RPC_URL` dari env (`scout/config.py:29-38`) dapat mengarahkan key + traffic ke host arbitrer — tetapi env dikendalikan operator sendiri (same principal), jadi ini bukan temuan lintas-principal, hanya catatan.
- **Perbaikan:** tambahkan `.env.*` ke `.gitignore` (dengan pengecualian `!.env.example`); dokumentasikan bahwa base URL kustom hanya untuk endpoint tepercaya.

### I-02 — Dependensi tidak di-pin batas atas; tidak ada batas ukuran respons

- **Bukti:** `requirements.txt` hanya berisi `requests>=2.32` (tanpa batas atas — instalasi di masa depan dapat menarik versi mayor baru yang belum teruji; versi terpasang di `.venv` adalah 2.34.2). `_get()` di kedua klien memanggil `resp.json()` tanpa batas ukuran — respons API yang sangat besar dapat menghabiskan memori.
- **Dampak:** risiko supply-chain drift / DoS memori, keduanya spekulatif dan di luar kontrol repo ini. Bukan penghalang submit.
- **Perbaikan:** pin `requests>=2.32,<3` (atau `==2.34.2` + hash bila mau ketat); pertimbangkan batas `Content-Length` sebelum `resp.json()`.

### I-03 — Penulisan output non-atomik, mengikuti symlink, tanpa batas waktu total

- **Bukti:** `scout/memo.py:189-190` dan `scout/run.py:268-270,299-300` memakai `open(path, "w")` langsung (menimpa file yang ada, mengikuti symlink bila `out/memos/<mint>.md` atau `out/watchlist.*` sudah berupa symlink; mode file mengikuti umask default). Retry di klien (`scout/coingecko.py:33-48`, `scout/geckoterminal.py:40-57`, `scout/solana.py:28-38`) memakai `sleep(10/30/60)` tanpa batas waktu total run.
- **Dampak:** penanaman symlink membutuhkan akses tulis lokal ke `out/` (sudah setara dengan akses tulis file) — bukan boundary lintas-principal; file output tidak berisi rahasia, jadi mode default dapat diterima. Crash di tengah tulis dapat meninggalkan file setengah jadi.
- **Perbaikan (opsional, bukan penghalang):** tulis ke file temporer di direktori yang sama lalu `os.replace()`; tolak bila target adalah symlink; pertimbangkan deadline total untuk retry.

---

## Hal yang diverifikasi AMAN (tidak menjadi temuan)

| Area | Bukti |
|---|---|
| Subprocess / shell | `grep` seluruh `scout/*.py`: tidak ada `subprocess`, `os.system`, `eval`, `exec`, `shell=True`. |
| Deserialisasi berbahaya | Tidak ada `pickle`/`yaml.load`; hanya `resp.json()` (JSON parser aman) + `json.dump` (`scout/run.py:300`). |
| Transaksi / signing | Tidak ada kode signing, private key, atau pengiriman transaksi; hanya GET API publik + `getAccountInfo`/`getTokenAccountsByOwner` RPC read-only. |
| Kredensial di log/commit | Lihat I-01; tidak ada nilai key yang dicetak atau di-commit. |
| TLS | Semua base URL default HTTPS (`scout/config.py:9-11`); tidak ada `verify=False` di mana pun. |
| Timeout | `request_timeout_s=20.0` dipakai di semua klien (`scout/config.py:16`, `coingecko.py:31`, `geckoterminal.py:36`, `solana.py:24`). |
| Otoritas tak terverifikasi tidak dianggap aman | `scout/score.py:score_security` membatasi skor ≤30 saat authority `"?"`; `check_warnings` menandai UNVERIFIED; veto tidak berasumsi bersih. |
| Skor negatif / rasio ekstrem | `score_liquidity`/`score_momentum` memakai `_clamp`/`_log_scale` sehingga nilai negatif/ekstrem tidak menggelembung di luar 0–100 (kecuali jalur NaN di M-02). |
| `load_dotenv` | Tidak menimpa env yang sudah ada; mengabaikan baris kosong/komentar (`scout/run.py:34-46`). Satu kelemahan kosmetik: `open()` tanpa context manager (file tidak ditutup eksplisit) — bukan temuan keamanan. |

## Needs validation (di luar jangkauan audit read-only ini)

1. **Perilaku nyata GeckoTerminal terhadap mint crafted** — apakah API pernah mengembalikan `relationships.base_token.data.id` dengan karakter `/`, `..`, atau non-base58? Tidak dapat dipastikan tanpa probe live (dilarang dalam audit ini). M-01 tetap valid sebagai pertahanan berlapis apa pun jawabannya, karena validasi tidak ada di sisi klien.
2. **Apakah API pernah mengembalikan string `"nan"`/`"inf"` pada field numerik** — tidak dapat dipastikan tanpa data live; M-02 tetap valid karena `_f()` menerima nilai tersebut dan mengubah hasil skor (terbukti lewat fixture).
3. **Tidak ada pengujian end-to-end live** (`--scan` / `--token` / `--watch` terhadap endpoint nyata) dalam audit ini — sesuai aturan tugas. Setelah M-01/M-02 diperbaiki, jalankan satu scan live dari main chat dan konfirmasi tidak ada regresi (otoritas RPC juga masih perlu verifikasi live, lihat `PLAN.md`).

## Cakupan & batasan

- Semua file sumber yang diminta dibaca (`scout/run.py`, `score.py`, `memo.py`, `coingecko.py`, `geckoterminal.py`, `solana.py`, `config.py`, `requirements.txt`, `.env.example`, `.gitignore`, `README.md`, `PLAN.md`); `tests/` kosong, `docs/`/`examples/`/`out/` tidak diaudit mendalam (di luar fokus yang diminta).
- Prinsip skill diikuti: hanya yang melanggar trust boundary nyata dengan principal, resource, dan dampak konkret yang diangkat sebagai temuan; best-practice generik dicatat sebagai Info, bukan temuan.
- Tidak ada file repo yang diubah; fixture hanya ditulis di `/tmp/audit-scout/` dan sudah dibersihkan.

---

## Remediasi oleh builder (8 Des 2026 malam — BUKAN bagian audit di atas)

Semua temuan di atas sudah diperbaiki di repo, lalu diuji ulang. Ringkasnya:

| Temuan | Perbaikan | File |
|---|---|---|
| M-01 path traversal memo | Validasi mint base58 32–44 (`is_valid_mint`, dipusatkan di `scout/config.py`) di semua titik masuk (`_base_mint`, `do_token`, `write_memo`) + asersi `realpath` di dalam `memos/` | `config.py`, `run.py`, `memo.py` |
| M-02 NaN/inf | `_f()` di `score.py` + `run.py` menolak non-finite (`math.isfinite`); `_clamp()` NaN-safe; `_usd`/`_pct` di `memo.py` sama | `score.py`, `run.py`, `memo.py` |
| L-01 URL mentah | `quote(address, safe='')` di semua path API; `tokens_multi` menolak alamat berisi `,`/`/`; validasi mint/wallet di CLI | `coingecko.py`, `geckoterminal.py`, `run.py` |
| L-02 markdown injection | Escape `\|[]()` `` ` `` + newline pada nama/simbol (memo + tabel watchlist) dan teks veto (yang menginterpolasi alamat authority dari RPC); warning adalah template tetap tanpa interpolasi API sehingga tidak di-escape | `memo.py`, `run.py` |
| L-03 crash JSON/angka | `_get()` kedua klien menolak JSON bertipe salah (`expect="dict"`/`"list"`); guard `isinstance` di semua `.get("data")`; `_int_or_zero()`; `wallet_token_balances()` tahan data RPC sampah | `coingecko.py`, `geckoterminal.py`, `run.py`, `solana.py` |
| L-04 `--watch` tanpa batas | Validasi wallet base58; batch `tokens_multi` dipotong per ≤30 mint | `run.py` |
| I-01 `.env.*` | `.gitignore` menutup `.env.*` dengan pengecualian `!.env.example` | `.gitignore` |
| I-02 pin dependensi | `requirements.txt`: `requests>=2.32,<3` | `requirements.txt` |
| I-03 tulis atomik | TIDAK diperbaiki — dicatat sebagai utang teknis (bukan penghalang submit) | — |

**Uji ulang (8 Des 2026 ~21:40 WIB):** `tests/test_security_fixes.py` (baru, stdlib saja, tanpa network) mereproduksi fixture audit — **6/6 PASS** (M-01 traversal ditolak, M-02 fixture `live mint + liquidity "nan"` kini REJECTED seperti versi jujurnya, L-01/L-02/L-03 lolos). Verifikasi live end-to-end setelah perbaikan: `python3 -m scout.run --token 4it4auVMDWy5Bf4VhvYPhfV4LERvei5sTmyeKm5fj1Ru` → **SANTAHAT 93.4/100 WATCH, skor identik dengan scan 21:30 WIB**, memo tertulis dengan benar, Solana RPC masih bekerja (mint/freeze authority terverifikasi revoked). Selama uji ulang ini juga terverifikasi retry 429 GeckoTerminal (backoff 60 dtk, retry berhasil).

**Verdict setelah remediasi: PASS (pre-submit gate)** — kedua temuan Medium sudah tertutup dan terbukti lewat fixture yang sama; tidak ada regresi fungsional. Satu catatan selama perbaikan: urutan escape backslash di `_esc` sempat terbalik (double-escape) dan sudah dibetulkan + tercakup test L-02.
