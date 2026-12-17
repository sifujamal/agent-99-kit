#!/usr/bin/env python3
"""agent99.py: pembuka Kit Agent 99, Editor Video. Hak cipta Sifubad.AI.

Yang fail ini buat:
  - Semak waktu sebenar dan kunci sesi di GitHub setiap kali dijalankan.
  - Dalam tempoh dibuka: buka arahan dan enjin edit, kemudian jalankan.
  - Selepas tempoh tamat: berhenti.
Yang fail ini tidak buat: tidak menghantar data, tidak membaca fail peribadi, tidak memadam fail pengguna.

  mula KOD                   buka agent dan papar arahan kerja
  status                     baki masa
  panduan pelan              semua medan fail pelan
  panduan style [NAMA]       padanan jenis video, atau tetapan satu style
  panduan contoh [NAMA]      contoh pelan siap
  baca, rangka, semak, draf, siap, gambar, grid, lagu, style      arahan enjin
"""
import atexit
import datetime
import email.utils
import hashlib
import hmac
import importlib.abc
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request

REPO = "https://github.com/sifujamal/agent-99-kit"
RUMAH = os.path.dirname(os.path.abspath(__file__))
FAIL_KOD = os.path.join(RUMAH, ".kod")
PELAYAN_WAKTU = ("https://pypi.org/simple/pip/", "https://registry.npmjs.org/", "https://github.com/robots.txt")
ENJIN = ("baca", "rangka", "semak", "draf", "siap", "gambar", "grid", "lagu", "style")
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
                raise Berhenti(3, "TAMAT. Tempoh penggunaan Agent 99 sudah berakhir. Hubungi Sifubad.AI untuk akses seterusnya.")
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
        raise Berhenti(3, f"TAMAT. Tempoh penggunaan Agent 99 berakhir pada {tulis_waktu(tamat)}. Hubungi Sifubad.AI untuk akses seterusnya.")
    if kini < mula.timestamp():
        raise Berhenti(6, f"BELUM DIBUKA. Agent 99 dibuka pada {tulis_waktu(mula)}.")
    # waktu mula dan tamat sebahagian daripada kunci: jika diubah, kit tidak boleh dibuka
    balut = hashlib.pbkdf2_hmac("sha256", "".join(kod.upper().split()).encode(), f"{sesi['garam']}|{sesi['mula']}|{sesi['tamat']}".encode(), 200_000)
    try:
        kunci = buka(balut, bytes.fromhex(sesi["kunci"]))
    except ValueError:
        raise Berhenti(4, "KOD SALAH. Salin semula Teks Pemuat daripada fasilitator.") from None
    return kunci, tamat, tamat.timestamp() - kini


def isi_kit(kunci, nama):
    with open(os.path.join(RUMAH, "kit", nama), "rb") as f:
        data = buka(kunci, f.read())
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:*") as t:
        return {m.name: t.extractfile(m).read() for m in t if m.isfile()}


class Enjin(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    """Muat skrip enjin terus dari memori."""

    def __init__(self, skrip, akar):
        self.skrip, self.akar = skrip, akar

    def find_spec(self, nama, path=None, target=None):
        return importlib.util.spec_from_loader(nama, self) if nama in self.skrip else None

    def create_module(self, spec):
        return None

    def exec_module(self, modul):
        modul.__file__ = os.path.join(self.akar, "skrip", modul.__name__ + ".py")
        exec(compile(self.skrip[modul.__name__], f"agent99/{modul.__name__}", "exec"), modul.__dict__)


def jalankan_enjin(kunci, argumen):
    fail = isi_kit(kunci, "enjin.kunci")
    akar = tempfile.mkdtemp(prefix="agent99-")  # fon, muzik dan model sementara, dibuang selepas arahan selesai
    atexit.register(shutil.rmtree, akar, ignore_errors=True)
    skrip = {}
    for nama, isi in fail.items():
        if nama.startswith("skrip/"):
            skrip[os.path.basename(nama)[:-3]] = isi
            continue
        ke = os.path.join(akar, nama)
        os.makedirs(os.path.dirname(ke), exist_ok=True)
        with open(ke, "wb") as f:
            f.write(isi)
    sys.dont_write_bytecode = True
    sys.meta_path.insert(0, Enjin(skrip, akar))
    sys.argv = ["agent99.py", *argumen]
    import edit
    edit.utama()


def panduan(kunci, pilihan):
    fail = {os.path.splitext(n)[0]: i.decode("utf-8") for n, i in isi_kit(kunci, "arahan.kunci").items() if n != "arahan.md"}
    jenis = pilihan[0] if pilihan else ""
    nama = "-".join([jenis, *pilihan[1:]]).lower()
    if nama not in fail:
        raise Berhenti(2, "Pilihan panduan: " + ", ".join(sorted(x.replace("-", " ", 1) for x in fail)))
    print(fail[nama])


def utama():
    arahan = sys.argv[1] if len(sys.argv) > 1 else ""
    if arahan not in ("mula", "status", "panduan", *ENJIN):
        raise Berhenti(2, __doc__)
    if arahan == "mula":
        if len(sys.argv) < 3:
            raise Berhenti(2, "Tulis kod selepas mula. Kod ada dalam Teks Pemuat daripada fasilitator.")
        kod = "".join(sys.argv[2:])
    elif os.path.exists(FAIL_KOD):
        with open(FAIL_KOD, encoding="utf-8") as f:
            kod = f.read()
    else:
        raise Berhenti(2, "Jalankan 'mula KOD' dahulu.")
    kunci, tamat, baki = buka_sesi(kod)
    print(f"DIBUKA | baki {tulis_baki(baki)} | tutup {tulis_waktu(tamat)}" + (" | Siapkan dan muat turun video sekarang." if baki < 1200 else ""), flush=True)
    if arahan == "mula":
        with open(os.open(FAIL_KOD, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
            f.write(kod)
        print("\n" + isi_kit(kunci, "arahan.kunci")["arahan.md"].decode("utf-8"))
    elif arahan == "panduan":
        panduan(kunci, sys.argv[2:])
    elif arahan != "status":
        jalankan_enjin(kunci, sys.argv[1:])


if __name__ == "__main__":
    try:
        utama()
    except Berhenti as e:
        print(e)
        sys.exit(e.kod)
