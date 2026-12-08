#!/usr/bin/env python3
"""Synthesize demo narration with local Piper TTS (en_US-ryan-high)."""
import os
import subprocess
import sys

BASE = os.path.expanduser("~/workspace/web3-bounties/long-tail-ai-agent/docs/demo")
VOICE_DIR = os.path.expanduser("~/workspace/tools/piper-voices")
MODEL = os.path.join(VOICE_DIR, "en_US-ryan-high.onnx")
PIPER = os.path.expanduser("~/workspace/tools/venv-video/bin/piper")
FFMPEG = "/usr/bin/ffmpeg"
OUT = os.path.join(BASE, "narration")

SEGMENTS = {
    "title": "Longtail Scout. An autonomous due-diligence agent for Solana's long tail. It scans, scores, and writes a memo for every token it finds.",
    "terminal": "Every run starts the same way. The agent pulls trending and new pools on Solana from GeckoTerminal, enriches each candidate with price, liquidity and volume, and verifies mint and freeze authority live against Solana RPC. This run hit two rate limits — the client backed off for sixty seconds and retried. No human in the loop: every decision is rule-based and logged.",
    "watchlist": "Here is the watchlist from the scan at 14:30 UTC on December 8th. Five tokens ranked, five rejected. Santa Hat leads at 93.4 out of 100 — a Watch verdict — with about twenty-one thousand dollars of liquidity and a 758 percent move in twenty-four hours. Poppy follows at 91.3. Four tokens score above seventy. Claudia, the biggest pool here, sits fifth at 69.6 — a Neutral.",
    "memo": "Every ranked token gets its own memo. Santa Hat scores 78.9 on liquidity, a perfect 100 on momentum, 100 on security — both mint and freeze authority are verified revoked — and 100 on novelty. Holder health is not scored: no reliable keyless holder source exists, so its twenty points are redistributed across the other four scores, and the memo says so. Nothing is invented.",
    "scoring": "The model is transparent: five sub-scores, weighted, plus red-flag vetoes. A live mint authority with thin liquidity, top-ten holders above eighty percent, a honeypot flag, or a pool under one hour old with no locked liquidity — any of these rejects a token outright. In this scan, five tokens were vetoed, all brand-new pools with no lock signal.",
    "end": "Longtail Scout. Every score shows its work. Data by CoinGecko.",
}

def synth(name, text):
    os.makedirs(OUT, exist_ok=True)
    wav = os.path.join(OUT, f"{name}.wav")
    p = subprocess.run(
        [PIPER, "--model", MODEL, "--config", MODEL + ".json",
         "--output_file", wav],
        input=text.encode("utf-8"), capture_output=True)
    if p.returncode != 0 or not os.path.exists(wav):
        print(f"FAIL piper {name}: {p.stderr.decode()[-500:]}")
        raise SystemExit(1)
    print(f"done {name}: {os.path.getsize(wav)} bytes")

if __name__ == "__main__":
    only = sys.argv[1:] or list(SEGMENTS)
    for name in only:
        synth(name, SEGMENTS[name])
