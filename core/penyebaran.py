"""Laporan PENYEBARAN BODY OP100: per type (dipecah per Kode Pabrik + Jenis Forming bila type punya >1 kombinasi), per tanggal POSTING.
Baris: PERIKSA, PERBAIKAN, GERINDA, TAP (hanya type L), KIRIM, AFKIR + persen terhadap PERIKSA. Sumber: SAP yang diupload admin."""
import calendar
import io

import pandas as pd

from . import logic

MODE = {"QC": ("QC OP100", None), "SK First Firing": ("QCSK OP100", "First Firing"), "SK Refiring": ("QCSK OP100", "ReFiring")}
BARIS = [("PERIKSA", "Total Periksa"), ("PERBAIKAN", "Perbaikan"), ("GERINDA", "Gerinda"), ("TAP", "TAP"), ("KIRIM", "Kirim Bagus"), ("AFKIR", "Afkir Total")]
# urutan type mengikuti file contoh; type yang tidak ada di daftar ini ditaruh di bawah (urut abjad)
URUT = ["CE6", "CE7", "CE9", "CW420J", "CW421J", "CW52J", "CW633J", "CW53PJ", "CW53J", "L38V1", "L568V3", "LW211CJ", "LW230J", "LW236CJ",
        "LW240CJ", "LW247CJ", "LW642CJ", "SW420IJP", "SW53IJP", "SW633IJP", "U57M"]
FM_URUT = {"HP": 0, "BC": 1, "MC": 2}
FM_NAMA = {"HP": "HPC", "BC": "BC", "MC": "(MESIN)"}


def _angka(s):
    return pd.to_numeric(s, errors="coerce").fillna(0)


def _kunci_pabrik(x):
    t = str(x).strip()
    return str(int(t)) if t.isdigit() else t


def punya_tap(tipe):
    return str(tipe).upper().startswith("L")


def hitung(bulan, mode="QC"):
    """-> (daftar blok, jumlah hari). blok = dict(nama, tipe, tap, nilai={baris: [per hari 1..n]}). Hanya blok yang ada nilainya."""
    lokasi, proses = MODE[mode]
    th, bl = int(bulan[:4]), int(bulan[5:])
    n_hari = calendar.monthrange(th, bl)[1]
    h = logic.hasil_bulan(bulan, posting=True)
    if h.empty or "SAP | Lokasi" not in h.columns:
        return [], n_hari
    h = h[h["SAP | Lokasi"].astype(str).str.strip() == lokasi]
    if proses:
        h = h[h["SAP | Jenis Proses"].astype(str).str.strip().str.lower().str.replace(" ", "") == proses.lower().replace(" ", "")]
    if h.empty:
        return [], n_hari
    h = h.copy()
    h["_t"] = h["SAP | Type"].astype(str).str.strip()
    h["_p"] = h["SAP | Kode Pabrik"].map(_kunci_pabrik)
    h["_f"] = h["SAP | Jenis Forming"].astype(str).str.strip().str.upper()
    h["_h"] = h["tgl"].astype(str).str[8:10].astype(int)
    for _, kol in BARIS:
        h["_" + kol] = _angka(h["SAP | " + kol]) if "SAP | " + kol in h.columns else 0
    blok = []
    tipe_ada = sorted(h["_t"].unique(), key=lambda t: (URUT.index(t) if t in URUT else 999, t))
    for t in tipe_ada:
        ht = h[h["_t"] == t]
        kombi = sorted({(p, f) for p, f in zip(ht["_p"], ht["_f"])}, key=lambda x: (x[0], FM_URUT.get(x[1], 9), x[1]))
        banyak_p, banyak_f = len({p for p, _ in kombi}) > 1, len({f for _, f in kombi}) > 1
        pecah = len(kombi) > 1
        for p, f in kombi:
            hs = ht[(ht["_p"] == p) & (ht["_f"] == f)] if pecah else ht
            nama = t
            if pecah:
                if banyak_f:
                    nama += " " + FM_NAMA.get(f, f)
                if banyak_p:
                    nama += f" #PABRIK {p}"
            nilai = {}
            for b, kol in BARIS:
                v = [0] * n_hari
                for d_, x in hs.groupby("_h")["_" + kol].sum().items():
                    if 1 <= d_ <= n_hari:
                        v[d_ - 1] = int(round(x))
                nilai[b] = v
            if sum(nilai["PERIKSA"]) or any(sum(nilai[b]) for b, _ in BARIS):
                blok.append({"nama": nama, "tipe": t, "tap": punya_tap(t), "nilai": nilai})
    return blok, n_hari


def baris_blok(b):
    return [x for x, _ in BARIS if x != "TAP" or b["tap"]]


def hari_aktif(blok, n):
    """Tanggal (1..n) yang punya nilai di salah satu blok; tanggal kosong (libur / SAP belum diupdate) disembunyikan."""
    return [d for d in range(1, n + 1) if any(b["nilai"][x][d - 1] for b in blok for x in b["nilai"])]


def pct(nilai, jumlah, periksa):
    """% terhadap PERIKSA; PERIKSA sendiri 100% bila ada isi, kosong bila 0."""
    return None if not periksa else (1.0 if nilai is None else nilai / periksa)


def ke_excel(bulan, mode):
    """Unduh Excel dengan tata letak mirip sheet PENYEBARAN BODY (TYPE | baris | tgl 1..n PCS/% | TOTAL)."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter as L
    blok, n = hitung(bulan, mode)
    hari = hari_aktif(blok, n)
    wb = Workbook()
    ws = wb.active
    ws.title = "PENYEBARAN BODY"
    tipis = Side(style="thin", color="999999")
    kotak = Border(left=tipis, right=tipis, top=tipis, bottom=tipis)
    biru = PatternFill("solid", fgColor="1A5FC8")
    ws.merge_cells("A1:B2")
    ws["A1"] = f"TYPE · {mode} · {bulan}"
    for c in range(1, 3 + 2 * (len(hari) + 1)):
        for r in (1, 2):
            cl = ws.cell(r, c)
            cl.fill, cl.font, cl.border = biru, Font(name="Arial", bold=True, color="FFFFFF", size=9), kotak
            cl.alignment = Alignment(horizontal="center", vertical="center")
    m = len(hari)
    for i in range(1, m + 2):
        c = 3 + 2 * (i - 1)
        ws.merge_cells(start_row=1, start_column=c, end_row=1, end_column=c + 1)
        ws.cell(1, c).value = hari[i - 1] if i <= m else "TOTAL"
        ws.cell(2, c).value, ws.cell(2, c + 1).value = "PCS", "%"
    r = 3
    for b in blok:
        rows = baris_blok(b)
        ws.merge_cells(start_row=r, start_column=1, end_row=r + len(rows) - 1, end_column=1)
        ws.cell(r, 1).value = b["nama"]
        ws.cell(r, 1).font = Font(name="Arial", bold=True, size=10)
        ws.cell(r, 1).alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        per = b["nilai"]["PERIKSA"]
        for k, nm in enumerate(rows):
            ws.cell(r + k, 2).value = nm
            ws.cell(r + k, 2).font = Font(name="Arial", bold=True, size=9)
            for i in range(m + 1):
                v = sum(b["nilai"][nm]) if i == m else b["nilai"][nm][hari[i] - 1]
                pr = sum(per) if i == m else per[hari[i] - 1]
                c = 3 + 2 * i
                ws.cell(r + k, c).value = v if v else 0
                ws.cell(r + k, c + 1).value = (None if not pr else (1.0 if nm == "PERIKSA" else v / pr))
                ws.cell(r + k, c + 1).number_format = "0.0%"
                for cc in (c, c + 1):
                    ws.cell(r + k, cc).font = Font(name="Arial", size=11 if i == m else 9, bold=(i == m))
                    ws.cell(r + k, cc).alignment = Alignment(horizontal="right")
        for rr in range(r, r + len(rows)):
            for cc in range(1, 3 + 2 * (m + 1)):
                ws.cell(rr, cc).border = kotak
        r += len(rows)
    ws.column_dimensions["A"].width = 22
    ws.column_dimensions["B"].width = 12
    for c in range(3, 3 + 2 * (m + 1)):
        ws.column_dimensions[L(c)].width = 6.5 if (c - 3) % 2 == 0 else 6.5
    ws.freeze_panes = "C3"
    bio = io.BytesIO()
    wb.save(bio)
    return bio.getvalue()
