"""Upload Excel BKB (pengeluaran label dari Packing ke QC / SK).
Sheet "BKB QC": matriks H2:AN53 (nama type di kolom H, tanggal 1..31 di I..AM). Sheet "BKB SK": C2:AI53 (type di C, tanggal D..AH).
Hasil upload MENIMPA input foreman (label_terima sumber Packing / kosong / Upload BKB) pada tanggal-tanggal minggu yang dicentang.
Distribusi QC<->SK (label_distribusi), label SNI dan 'Gudang konsumen' tidak pernah disentuh."""
import re
from datetime import datetime

import pandas as pd

from core import data, label, stok
from core.rekap_pakai import minggu_hari

SUMBER = "Upload BKB"
_BLOK = {"QC": ("BKB QC", 8), "SK": ("BKB SK", 3)}  # dept -> (sheet, kolom nama type); tanggal 1..31 mulai kolom berikutnya
_BULAN = ["JANUARI", "FEBRUARI", "MARET", "APRIL", "MEI", "JUNI", "JULI", "AGUSTUS", "SEPTEMBER", "OKTOBER", "NOVEMBER", "DESEMBER"]


def bulan_dari_nama(nama):
    """'BKB_DESEMBER_2026_M1_2.xlsx' -> '2026-12' (None bila tidak terbaca)."""
    s = str(nama).upper()
    for i, b in enumerate(_BULAN):
        if b in s:
            m = re.search(r"(20\d\d)", s)
            th = m.group(1) if m else str(stok.hari_ini())[:4]  # nama file tanpa tahun ("12. DESEMBER.xlsx"): pakai tahun berjalan (bisa diubah di form)
            return f"{th}-{i + 1:02d}"
    return None


def petakan(nama, ada):
    """Nama type di file -> nama type di aplikasi (None bila tidak dikenal)."""
    n = str(nama).strip()
    if label.adalah_sni(n):
        return None
    if n in ada:
        return n
    cand = [{"BLUE": "B"}.get(n.upper(), ""), re.sub(r"^(SW\d+)JP$", r"\1IJP", n), n + "N", n.replace(" ", "")]
    for c in cand:
        if c and c in ada:
            return c
    return None


def _tanpa_validasi(f):
    """Salinan xlsx tanpa <dataValidations> / <conditionalFormatting> (aturan tampilan Excel yang tidak berpengaruh pada angka)."""
    import io
    import re
    import zipfile
    if hasattr(f, "seek"):
        f.seek(0)
        isi = f.read()
    else:
        with open(f, "rb") as fh:
            isi = fh.read()
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(isi)) as zi, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zo:
        for it in zi.infolist():
            d = zi.read(it.filename)
            if it.filename.startswith("xl/worksheets/") and it.filename.endswith(".xml"):
                t = d.decode("utf-8", "ignore")
                t = re.sub(r"<dataValidations\b.*?</dataValidations>", "", t, flags=re.S)
                t = re.sub(r"<dataValidations\b[^>]*/>", "", t)
                d = t.encode("utf-8")
            zo.writestr(it, d)
    out.seek(0)
    return out


def baca(f):
    """f = file/stream xlsx. Return (hasil, tak_dikenal, galat). hasil = {dept: {type_app: {hari: jumlah}}}; tak_dikenal = {nama: total}."""
    import openpyxl
    try:
        wb = openpyxl.load_workbook(f, data_only=True, read_only=False)
    except Exception as e:
        # Excel kadang menyimpan aturan validasi data (dropdown) yang rusak sehingga openpyxl gagal membuka ("expected MultiCellRange"). Validasi tidak dipakai: buang lalu coba lagi.
        try:
            wb = openpyxl.load_workbook(_tanpa_validasi(f), data_only=True, read_only=False)
        except Exception:
            return {}, {}, f"File tidak bisa dibuka: {e}"
    ada = set(stok.semua_label())
    hasil, asing = {}, {}
    for dept, (sh, kn) in _BLOK.items():
        if sh not in wb.sheetnames:
            return {}, {}, f'Sheet "{sh}" tidak ditemukan. Pakai file BKB yang formatnya sama dengan contoh.'
        ws = wb[sh]
        # tanggal 1..31 di baris 2, mulai kolom setelah kolom nama
        kol = {}
        for k in range(kn + 1, kn + 32):
            v = ws.cell(2, k).value
            try:
                kol[k] = int(v)
            except (TypeError, ValueError):
                pass
        if not kol:
            return {}, {}, f'Baris tanggal (1..31) pada sheet "{sh}" tidak terbaca.'
        h = {}
        for r in range(3, 54):
            nm = ws.cell(r, kn).value
            if nm is None or str(nm).strip() == "":
                continue
            for k, hari in kol.items():
                v = ws.cell(r, k).value
                try:
                    v = int(round(float(v)))
                except (TypeError, ValueError):
                    continue
                if v <= 0:
                    continue
                tp = petakan(nm, ada)
                if tp is None:
                    asing[str(nm).strip()] = asing.get(str(nm).strip(), 0) + v
                    continue
                d = h.setdefault(tp, {})
                d[hari] = d.get(hari, 0) + v
        hasil[dept] = h
    return hasil, asing, None


def ringkas(hasil, bulan, minggu):
    """{minggu: {dept: total pcs}} untuk minggu yang diminta (dari data file)."""
    out = {}
    for n in minggu:
        hs = set(minggu_hari(n, bulan))
        out[n] = {d: sum(v for lb in h.values() for hari, v in lb.items() if hari in hs) for d, h in hasil.items()}
    return out


def terapkan(bulan, minggu, hasil, oleh, dept_boleh=("QC", "SK")):
    """Ganti input foreman (label_terima) pada tanggal minggu terpilih dengan isi file. Return dict(hapus, tambah)."""
    hari = sorted({d for n in minggu for d in minggu_hari(n, bulan)})
    tgls = {f"{bulan}-{d:02d}" for d in hari}
    lama = data.baca("label_terima")
    hapus = pd.DataFrame(columns=["tgl", "waktu", "label"])
    n_hapus = 0
    if len(lama):
        l2 = lama.copy()
        l2["dept"] = l2["dept"].replace("", "QC") if "dept" in l2.columns else "QC"
        sm = l2["sumber"].astype(str) if "sumber" in l2.columns else pd.Series([""] * len(l2), index=l2.index)
        m = l2["tgl"].astype(str).isin(tgls) & l2["dept"].isin(dept_boleh) & sm.isin(["", "Packing", SUMBER, "nan"])
        m &= ~l2["label"].map(label.adalah_sni)  # label SNI bukan dari packing: tidak ikut ditimpa file
        hapus = l2[m][["tgl", "waktu", "label"]]
        n_hapus = len(hapus)
    waktu0 = datetime.now(data.WIB).strftime("%H:%M:%S")
    baru, i = [], 0
    for dept in dept_boleh:
        for lb, per in hasil.get(dept, {}).items():
            for hr, n in per.items():
                if hr in hari and n > 0:
                    baru.append({"tgl": f"{bulan}-{hr:02d}", "waktu": f"{waktu0}.{i}", "label": lb, "jumlah": int(n), "oleh": oleh, "dept": dept,
                                 "sumber": SUMBER, "catatan": f"Upload Excel BKB minggu {','.join(map(str, minggu))}"})
                    i += 1
    kol = ["tgl", "waktu", "label", "jumlah", "oleh", "dept", "sumber", "catatan"]
    db = pd.DataFrame(baru, columns=kol)
    if n_hapus:
        data.upsert("label_terima", pd.DataFrame(columns=kol), ["tgl", "waktu", "label"], hapus=hapus)
    if len(db):
        data.upsert("label_terima", db, ["tgl", "waktu", "label", "dept"])
    stok.catat_riwayat("upload BKB", f"{bulan}|minggu {','.join(map(str, minggu))}", f"hapus {n_hapus} baris input", f"tambah {len(db)} baris dari file", oleh, bulan + "-01")
    data.catat_update("STOK LABEL")
    stok._bersih()
    return {"hapus": n_hapus, "tambah": len(db)}
