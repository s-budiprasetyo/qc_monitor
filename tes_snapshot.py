"""Tahap 13H: snapshot angka lama (hasil kerja, pemakaian label, afkir, stok per meja) sebagai pengaman.
Pakai: python tes_snapshot.py simpan  -> tulis snapshot_regresi.json
       python tes_snapshot.py cek     -> hitung ulang & bandingkan; selisih sekecil apa pun dilaporkan
Jalankan dengan data yang sama (QC_DATA_DIR=...) sebelum dan sesudah perubahan."""
import hashlib, json, os, sys
import pandas as pd
os.environ.setdefault("QC_MULAI_STOK", "2026-11-20")
import warnings; warnings.filterwarnings("ignore")
from core import data, laporan, logic, stok

FILE = os.environ.get("QC_SNAP", "snapshot_regresi.json")


def _h(df):
    if df is None or len(df) == 0:
        return "kosong"
    d = df.copy().fillna("").astype(str)
    d = d[sorted(d.columns)].sort_values(list(d.columns)).reset_index(drop=True)
    return hashlib.md5(d.to_csv(index=False).encode()).hexdigest()


def ambil():
    s = {}
    for b in sorted(data.daftar_bulan()):
        h = logic.hasil_bulan(b)
        s[f"hasil_bulan {b} baris"] = len(h)
        s[f"hasil_bulan {b} periksa/prn"] = {str(k): int(v) for k, v in pd.to_numeric(h["periksa"], errors="coerce").fillna(0).groupby(h["prn"].fillna("-")).sum().items()}
        try:
            t = laporan.tabel(b)
            s[f"laporan.tabel {b} baris"] = len(t)
            s[f"laporan.tabel {b} hash"] = _h(t)
            s[f"laporan.tabel {b} jumlah kolom angka"] = {c: int(pd.to_numeric(t[c], errors="coerce").fillna(0).sum()) for c in t.columns if pd.api.types.is_numeric_dtype(t[c])}
        except Exception as e:
            s[f"laporan.tabel {b}"] = "galat " + type(e).__name__
        try:
            pb = laporan.pcs_bagus(b)
            s[f"pcs_bagus {b} per label"] = {k: int(v) for k, v in pb.groupby("label")["bagus"].sum().items()}
        except Exception as e:
            s[f"pcs_bagus {b}"] = "galat " + type(e).__name__
    try:
        sm = stok.stok_per_meja()
        s["stok_per_meja"] = _h(pd.DataFrame(sm)) if not isinstance(sm, pd.DataFrame) else _h(sm)
    except Exception as e:
        s["stok_per_meja"] = "galat " + type(e).__name__
    try:
        s["stok_semua"] = str(stok.stok_semua())[:20000]
    except Exception as e:
        s["stok_semua"] = "galat " + type(e).__name__
    for t in ("label_afkir", "karyawan", "alias", "label_terima", "label_meja", "label_pindah", "label_pakaimeja"):
        s[f"tabel {t}"] = _h(data.baca(t))
    return s


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "cek"
    now = ambil()
    if mode == "simpan":
        json.dump(now, open(FILE, "w"), indent=1, sort_keys=True, default=str)
        print("snapshot disimpan:", len(now), "butir ->", FILE)
    else:
        lama = json.load(open(FILE))
        beda = [k for k in sorted(set(lama) | set(now)) if json.loads(json.dumps(now.get(k), default=str)) != lama.get(k)]
        print("TIDAK ADA PERBEDAAN" if not beda else f"ADA {len(beda)} PERBEDAAN: {beda}")
        sys.exit(1 if beda else 0)
