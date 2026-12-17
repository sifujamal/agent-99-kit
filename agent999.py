#!/usr/bin/env python3
"""agent999.py: pembuka Kit Agent 999, Agent Creator. Hak cipta Sifubad.AI.

Yang fail ini buat:
  - Semak waktu sebenar dan kunci sesi di GitHub setiap kali dijalankan.
  - Dalam tempoh dibuka: buka arahan agent.
  - Selepas tempoh tamat: berhenti.
Yang fail ini tidak buat: tidak menghantar data, tidak membaca fail peribadi, tidak memadam fail pengguna.

  mula KOD        buka agent dan papar arahan kerja
  status KOD      semak sama ada kit masih dibuka, dan baki masa
"""
import datetime
import email.utils
import hashlib
import hmac
import json
import lzma
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

REPO = "https://github.com/sifujamal/agent-99-kit"
RUMAH = os.path.dirname(os.path.abspath(__file__))
PELAYAN_WAKTU = ("https://pypi.org/simple/pip/", "https://registry.npmjs.org/", "https://github.com/robots.txt")
BULAN = "Januari Februari Mac April Mei Jun Julai Ogos September Oktober November Disember".split()


class Berhenti(Exception):
    """Kit tidak dibuka. Mesej dipapar kepada pengguna tanpa jejak kod."""

    def __init__(self, kod, mesej):
        super().__init__(mesej)
        self.kod = kod


def tulis_waktu(w):
    w = w.astimezone(datetime.timezone(datetime.timedelta(hours=8)))
    bila = "pagi" if w.hour < 12 else "tengah hari" if w.hour < 14 else "petang" if w.hour < 19 else "malam"
    return f"{(w.hour - 1) % 12 + 1}:{w.minute:02d} {bila}, {w.day} {BULAN[w.month - 1]} {w.year}"


def tulis_baki(saat):
    jam, minit = divmod(int(saat // 60), 60)
    return " ".join([f"{jam} jam"] * (jam > 0) + [f"{minit} minit"] * (minit > 0 or not jam))


def waktu_kini():
    """Waktu daripada pelayan awam. Jam komputer dipakai hanya jika semua pelayan tidak menjawab."""
    for alamat in PELAYAN_WAKTU:
        try:
            with urllib.request.urlopen(urllib.request.Request(alamat, method="HEAD"), timeout=8) as r:
                return email.utils.parsedate_to_datetime(r.headers["Date"]).timestamp()
        except Exception:
            continue
    return time.time()


def ambil_sesi():
    """Kunci sesi wujud di GitHub semasa tempoh dibuka sahaja. Ia diambil semula setiap kali dan tidak disimpan."""
    bekas = tempfile.mkdtemp(prefix="sesi-")
    try:
        for cuba in range(3):
            ke = os.path.join(bekas, str(cuba))
            try:
                r = subprocess.run(["git", "clone", "-q", "--depth", "1", "--single-branch", "--branch", "sesi", REPO, ke],
                                   capture_output=True, text=True, timeout=60, env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "LC_ALL": "C"})
            except subprocess.TimeoutExpired:
                continue
            if r.returncode == 0:
                with open(os.path.join(ke, "sesi.json"), encoding="utf-8") as f:
                    return json.load(f)
            ralat = r.stderr.lower()
            if any(x in ralat for x in ("remote branch", "not found", "could not read username", "authentication failed", "terminal prompts disabled")):
                raise Berhenti(3, "TAMAT. Tempoh penggunaan Agent 999 sudah berakhir. Hubungi Sifubad.AI untuk akses seterusnya.")
            time.sleep(2)
    finally:
        shutil.rmtree(bekas, ignore_errors=True)
    raise Berhenti(5, "TIADA SAMBUNGAN. Ruang kerja ini tidak dapat mencapai github.com. Hidupkan akses rangkaian untuk pelaksanaan kod dalam tetapan Claude, kemudian buka chat baharu.")


def buka(kunci, bungkus):
    """Sahkan tanda dahulu, kemudian nyahsulit (aliran SHAKE-256, tanda HMAC-SHA256)."""
    garam, tanda, isi = bungkus[:16], bungkus[16:48], bungkus[48:]
    if not hmac.compare_digest(tanda, hmac.new(kunci, b"tanda" + garam + isi, hashlib.sha256).digest()):
        raise ValueError("tanda tidak sah")
    aliran = hashlib.shake_256(b"isi" + kunci + garam).digest(len(isi))
    return (int.from_bytes(isi, "little") ^ int.from_bytes(aliran, "little")).to_bytes(len(isi), "little")


def buka_sesi(kod):
    """Pulang (kunci, waktu tutup, baki saat). Berhenti jika di luar tempoh atau kod salah."""
    sesi = ambil_sesi()
    mula, tamat = (datetime.datetime.fromisoformat(sesi[x]) for x in ("mula", "tamat"))
    kini = waktu_kini()
    if kini >= tamat.timestamp():
        raise Berhenti(3, f"TAMAT. Tempoh penggunaan Agent 999 berakhir pada {tulis_waktu(tamat)}. Hubungi Sifubad.AI untuk akses seterusnya.")
    if kini < mula.timestamp():
        raise Berhenti(6, f"BELUM DIBUKA. Agent 999 dibuka pada {tulis_waktu(mula)}.")
    # waktu mula dan tamat sebahagian daripada kunci: jika diubah, kit tidak boleh dibuka
    balut = hashlib.pbkdf2_hmac("sha256", "".join(kod.upper().split()).encode(), f"{sesi['garam']}|{sesi['mula']}|{sesi['tamat']}".encode(), 200_000)
    try:
        kunci = buka(balut, bytes.fromhex(sesi["kunci"]))
    except ValueError:
        raise Berhenti(4, "KOD SALAH. Salin semula Teks Pemuat daripada fasilitator.") from None
    return kunci, tamat, tamat.timestamp() - kini



def utama():
    if len(sys.argv) < 3 or sys.argv[1] not in ("mula", "status"):
        raise Berhenti(2, __doc__)
    kunci, tamat, baki = buka_sesi("".join(sys.argv[2:]))
    print(f"DIBUKA | baki {tulis_baki(baki)} | tutup {tulis_waktu(tamat)}" + (" | Serah dan muat turun instruction sekarang." if baki < 900 else ""), flush=True)
    if sys.argv[1] == "mula":
        with open(os.path.join(RUMAH, "kit", "arahan.kunci"), "rb") as f:
            print("\n" + lzma.decompress(buka(kunci, f.read())).decode("utf-8"))


if __name__ == "__main__":
    try:
        utama()
    except Berhenti as e:
        print(e)
        sys.exit(e.kod)
