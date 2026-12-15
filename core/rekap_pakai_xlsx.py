"""Excel laporan REKAPAN PEMAKAIAN LABEL: satu sheet per bulan (format file REKAPAN) + sheet REKAPAN PER BULAN.
Rumus tetap hidup: K, T, U, X, TOTAL, baris CE7 (CE7 + warna), baris SNI (jumlah CW kecuali CW52J), H = Y bulan sebelumnya,
dan REKAPAN PER BULAN menunjuk ke TOTAL tiap sheet bulan."""
import calendar
import io
import re
from datetime import datetime

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import column_index_from_string, get_column_letter as L
from openpyxl.worksheet.properties import PageSetupProperties

from core import data, rekap_pakai as R

F = "Arial"
TIPIS = Side(style="thin", color="888888")
KOTAK = Border(left=TIPIS, right=TIPIS, top=TIPIS, bottom=TIPIS)
BIRU = PatternFill("solid", fgColor="D9E1F2")
KUNING = PatternFill("solid", fgColor="FFF2CC")
NF = '#,##0;-#,##0;"-"'
BARIS0 = 11
BARIS_TOTAL = BARIS0 + len(R.NAMA)  # 57
BARIS_SNI = BARIS_TOTAL + 2  # 59
BARIS_Y = BARIS_SNI + 2  # 61
NAMA_SHEET = [n.upper() for n in R.NAMA_BULAN[1:]]
JUDUL = {"QC": "QUALITY CONTROL TK", "SK": "QUALITY CONTROL SK", "GAB": "QUALITY CONTROL TK & SK"}
KOL_PLAIN = ["I", "L", "M", "N", "Y", "AA", "AB", "AC", "AD", "AG", "AH", "AI", "AJ", "AK", "AL", "AM"]
KOL_JUMLAH_CE7 = ["G", "J", "O", "P", "Q", "R", "S", "AG", "AH", "AI", "AJ", "AK", "AL", "AM"]  # CE7 = CE7 + semua warna
KOL_JUMLAH_SNI = ["G", "J", "O", "P", "Q", "R", "S", "AA", "AB", "AC", "AD"]  # SNI = jumlah CW (kecuali CW52J)
KOL_TOTAL = ["G", "H", "I", "J", "K", "L", "M", "N", "O", "P", "Q", "R", "S", "T", "Y", "AG", "AH", "AI", "AJ", "AK", "AL", "AM"]


def _sel(ws, ref, nilai=None, tebal=False, biru=False, nf=None, rata=None, isi=None, kotak=True, ukuran=10, bungkus=False):
    c = ws[ref]
    if nilai is not None:
        c.value = nilai
    c.font = Font(name=F, bold=tebal, color="0000FF" if biru else "000000", size=ukuran)
    if nf:
        c.number_format = nf
    if rata or bungkus:
        c.alignment = Alignment(horizontal=rata, vertical="center", wrap_text=bungkus)
    if isi:
        c.fill = isi
    if kotak:
        c.border = KOTAK
    return c


BIRU_TUA = PatternFill("solid", fgColor="1F3864")
HID = R.KOL_TERSEMBUNYI
GESER = 5  # tampilan Ringkas: kolom O..S dibuang, kolom T dst. bergeser 5 ke kiri
TETAP = Side(style="medium", color="000000")


def C(c, ringkas):
    """Huruf kolom akhir (T dst. bergeser di tampilan Ringkas)."""
    ci = column_index_from_string(c)
    return L(ci - GESER) if ringkas and ci >= 20 else c


def _rentang(bulan, hari):
    nm = R.NAMA_BULAN[int(bulan[5:])]
    if not hari:
        return f"1 - {calendar.monthrange(int(bulan[:4]), int(bulan[5:]))[1]} {nm} {bulan[:4]}"
    h, runs = sorted(hari), []
    for d in h:
        if runs and d == runs[-1][1] + 1:
            runs[-1][1] = d
        else:
            runs.append([d, d])
    return " & ".join(f"{a} - {b}" if a != b else f"{a}" for a, b in runs) + f" {nm} {bulan[:4]}"


def _kepala(ws, bulan, dept, per=None, ringkas=False, hari=None):
    nm = R.NAMA_BULAN[int(bulan[5:])]
    akhir = "N" if ringkas else "S"
    kanan = "P" if ringkas else "U"
    ws["E1"] = "PT. SURYA PERTIWI NUSANTARA"
    ws["E1"].font = Font(name=F, size=12)
    ws["E2"] = f"LAPORAN\nMONITORING PENGGUNAAN LABEL\n{JUDUL[dept]}"
    ws["E2"].font = Font(name=F, bold=True, size=16)
    ws["E7"] = f"Periode : {_rentang(bulan, hari)}"
    ws["E7"].font = Font(name=F, bold=True, size=11)
    d = datetime.now(data.WIB)
    ws["K2"] = f"Gresik, {d.day:02d} {R.NAMA_BULAN[d.month]} {d.year}"
    ws["K2"].font = Font(name=F, size=10)
    ws.merge_cells(f"E1:{kanan}1")
    ws.merge_cells("E2:J6")
    ws["E1"].alignment = Alignment(horizontal="center", vertical="center")
    ws["E2"].alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for r, h in ((1, 15.75), (2, 14), (4, 18), (5, 18), (6, 22)):
        ws.row_dimensions[r].height = h
    sebelum = R.NAMA_BULAN[int(R.bulan_sebelum(bulan)[5:])].upper()
    judul = {"E8": "NO", "F8": "TYPE", "G8": "RENCANA PRODUKSI", "H8": ("STOK AWAL PERIODE" if per else f"STOK {sebelum}"), "I8": "PENGAMBILAN (BKB)", "J8": "PEMAKAIAN LABEL",
             "T8": "TOTAL RUSAK", "U8": "PRESENTASE AFKIR (%)", "X8": "STOK SISTEM", "Y8": f"STOK AKHIR {nm.upper()}", "AA8": "AFKIR PROSES",
             "AF8": "KIRIM KE PACKING (OP166)", "AG8": "STOK BODY AKHIR BULAN",
             "J9": "BAGUS OP100", "K9": "AFKIR LABEL", "O9": "AFKIR LABEL PROSES (DALAM BAGUS OP100)",
             "K10": "PROSES OP100", "L10": "LENGKET", "M10": "KOTOR", "N10": "GARIS", "O10": "PERBAIKAN", "P10": "GERINDA",
             "Q10": "CEK ULANG", "R10": "TAP & TAD", "S10": "SETTING CR", "AA10": "M", "AB10": "LA", "AC10": "LB", "AD10": "F",
             "AG9": "OP100", "AH9": "OP105", "AI9": "OP110", "AJ9": "OP115", "AK9": "OP120", "AL9": "OP107", "AM9": "OP166"}
    if ringkas:
        for k in ("O9", "O10", "P10", "Q10", "R10", "S10"):
            judul.pop(k)
    for ref, t in judul.items():
        ws[ref] = t
    rng_ = ["E8:E10", "F8:F10", "G8:G10", "H8:H10", "I8:I10", f"J8:{akhir}8", "T8:T10", "U8:U10", "X8:X10", "Y8:Y10", "AA8:AD9", "AF8:AF10", "AG8:AM8", "K9:N9", "J9:J10"]
    if not ringkas:
        rng_.append("O9:S9")
    for rng in rng_:
        ws.merge_cells(rng)
    ws.row_dimensions[8].height = 30
    ws.row_dimensions[9].height = 22
    ws.row_dimensions[10].height = 34


def _tanda_tangan(ws):
    # kotak tanda tangan: K-L, M-N, O-P (digambar setelah kolom dipadatkan)
    for (a, b), judul_, nama, jab in ((("K", "L"), "Dibuat,", None, "Foreman"), (("M", "N"), "Diperiksa,", "Sutanto", "Supervisor"), (("O", "P"), "Disetujui", "Soegito", "Manager")):
        for r1, r2, v in ((3, 3, judul_), (4, 6, nama), (7, 7, jab)):
            for r in range(r1, r2 + 1):
                for c in (a, b):
                    _sel(ws, f"{c}{r}", kotak=False)
            ws[f"{a}{r1}"] = v
            ws[f"{a}{r1}"].font = Font(name=F, size=10)
            ws[f"{a}{r1}"].alignment = Alignment(horizontal="center", vertical="center")
            ws.merge_cells(f"{a}{r1}:{b}{r2}")
            for r in range(r1, r2 + 1):
                for c in (a, b):
                    ws[f"{c}{r}"].border = Border(left=TIPIS if c == a else None, right=TIPIS if c == b else None,
                                                  top=TIPIS if r == r1 else None, bottom=TIPIS if r == r2 else None)


def _padatkan(ws):
    """Tampilan Ringkas: buang kolom O..S (kosong) -> kolom T dst. bergeser 5 ke kiri; rumus ikut disesuaikan."""
    tinggi = [m.coord for m in ws.merged_cells.ranges if m.min_col >= 20]
    for m in tinggi:
        ws.unmerge_cells(m)
    ws.move_range(f"T1:AM{BARIS_Y + 12}", cols=-GESER, translate=False)
    pola = re.compile(r"(?<![A-Za-z])(\$?)([A-Z]{1,3})(\$?)(\d+)(?![\d(A-Za-z])")

    def ganti(mm):
        ci = column_index_from_string(mm.group(2))
        return f"{mm.group(1)}{L(ci - GESER) if ci >= 20 else mm.group(2)}{mm.group(3)}{mm.group(4)}"
    for row in ws.iter_rows():
        for c in row:
            if isinstance(c.value, str) and c.value.startswith("="):
                c.value = pola.sub(ganti, c.value)
    for m in tinggi:
        a, b = m.split(":")
        ws.merge_cells(f"{pola.sub(ganti, a)}:{pola.sub(ganti, b)}")


def _gaya(ws, ringkas):
    """Format sesuai contoh file revisi manual: header tabel utama polos, header kolom tambahan biru tua, bingkai tebal, tanpa garis kisi."""
    c_ = lambda x: C(x, ringkas)
    kanan = c_("U")
    kiri = list("EFGHIJKLMN") + ([] if ringkas else list("OPQRS"))
    utama = kiri + [c_("T"), c_("U")]
    tambah = [c_(x) for x in ["X", "Y", "AA", "AB", "AC", "AD", "AF", "AG", "AH", "AI", "AJ", "AK", "AL", "AM"]]
    for r in range(8, 11):
        for c in utama:
            _sel(ws, f"{c}{r}", tebal=True, rata="center", bungkus=True, ukuran=8 if (r == 10 and c == "K") else 9)
        for c in tambah:
            _sel(ws, f"{c}{r}", tebal=True, isi=BIRU_TUA, rata="center", bungkus=True, ukuran=9).font = Font(name=F, bold=True, size=9, color="FFFFFF")

    def sisi(ref, **kw):
        b = ws[ref].border
        ws[ref].border = Border(left=kw.get("left", b.left), right=kw.get("right", b.right), top=kw.get("top", b.top), bottom=kw.get("bottom", b.bottom))
    blok = [L(i) for i in range(5, column_index_from_string(kanan) + 1)]
    for c in blok:
        sisi(f"{c}2", top=TETAP)
        sisi(f"{c}{BARIS_TOTAL}", bottom=TETAP)
        sisi(f"{c}{BARIS_SNI}", top=TETAP, bottom=TETAP)
    for r in list(range(2, BARIS_TOTAL + 1)) + [BARIS_SNI]:
        sisi(f"E{r}", left=TETAP)
        if not (ringkas and 3 <= r <= 7):  # P3:P7 = kotak tanda tangan
            sisi(f"{kanan}{r}", right=TETAP)
    # lebar kolom & tampilan
    ws.column_dimensions["A"].width = 2
    for c in "BCD":
        ws.column_dimensions[c].width = 1.5
    lebar = {"E": 5, "F": 12, "G": 11, "H": 11, "I": 13.8, "J": 11, "K": 9.5, "L": 9, "M": 9.4, "N": 9}
    for c, w in lebar.items():
        ws.column_dimensions[c].width = w
    ws.column_dimensions[c_("T")].width = 10
    ws.column_dimensions[c_("U")].width = 12.4
    for c in ("V", "W", "Z", "AE"):
        ws.column_dimensions[c_(c)].width = 2
    for c in ("X", "Y", "AA", "AB", "AC", "AD", "AF", "AG", "AH", "AI", "AJ", "AK", "AL", "AM"):
        ws.column_dimensions[c_(c)].width = 11
    if not ringkas:
        for c in "OPQRS":
            ws.column_dimensions[c].width = 11
    ws.sheet_view.showGridLines = False
    ws.sheet_view.zoomScale = 90
    ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
    ws.page_setup.orientation = "landscape"
    ws.page_setup.paperSize = 9
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.print_title_rows = "8:10"


def _baris(ws, bulan, dept, df, prev_sheet, riwayat_nilai=None, sebagian=False, ringkas=False):
    """Tulis tabel data. df: DataFrame hasil R.data_bulan (nilai dasar); riwayat_nilai: dict baris->kolom (angka lama, nilai biasa)."""
    r_of = {n: BARIS0 + i for i, n in enumerate(R.NAMA)}
    r_ce7, r_w0, r_w1 = r_of["CE7"], r_of["PIV"], r_of["MA"]
    cw_rows = [r_of[n] for n in R.CW_SNI]
    cw_ref = lambda c: "=SUM(" + f"{c}{cw_rows[0]}:{c}{cw_rows[3]},{c}{cw_rows[4]}:{c}{cw_rows[-1]}" + ")"  # CW420J..CW427J, CW53J..CW637J
    for n in R.NAMA + [R.SNI]:
        r = r_of.get(n, BARIS_SNI)
        v = df.loc[n] if riwayat_nilai is None else {c: riwayat_nilai.get(n, {}).get(c, 0) for c in R.KOLOM_ANGKA}
        if n != R.SNI:
            _sel(ws, f"E{r}", R.NAMA.index(n) + 1, rata="center")
        else:
            _sel(ws, f"E{r}", 47, rata="center")
        _sel(ws, f"F{r}", n, tebal=(n in ("CE7", "SNI")))
        # kolom nilai
        for c in ["G", "I", "J", "L", "M", "N", "O", "P", "Q", "R", "S", "Y", "AA", "AB", "AC", "AD", "AG", "AH", "AI", "AJ", "AK", "AL", "AM"]:
            if ringkas and c in HID:
                continue
            nilai = int(v[c])
            if riwayat_nilai is None and n == "CE7" and c in KOL_JUMLAH_CE7:
                basis = nilai - int(df.loc[R.WARNA, c].sum())
                nilai = f"={basis}+SUM({c}{r_w0}:{c}{r_w1})"
            elif n == R.SNI and c in KOL_JUMLAH_SNI and riwayat_nilai is None:
                nilai = cw_ref(c)
            if sebagian and c in ("AG", "AH", "AI", "AJ", "AK", "AL", "AM"):
                nilai = None  # hasil hitung aktual & stok body hanya ada untuk sebulan penuh
            _sel(ws, f"{c}{r}", nilai, biru=(c in ("Y", "AG", "AH", "AI", "AJ", "AK", "AL", "AM") and not isinstance(nilai, str)), nf=NF)
        # H
        if sebagian:
            _sel(ws, f"H{r}", int(v["H"]), nf=NF)
        elif prev_sheet:
            _sel(ws, f"H{r}", f"='{prev_sheet}'!Y{r}", nf=NF)
        else:
            _sel(ws, f"H{r}", int(v["H"]), nf=NF)
        if n == R.SNI:
            _sel(ws, f"K{r}", f"=SUM(K{cw_rows[0]}:K{cw_rows[3]},K{cw_rows[4]}:K{cw_rows[-1]})", nf=NF)
        else:
            _sel(ws, f"K{r}", f"=SUM(AA{r}:AD{r})", nf=NF)
        _sel(ws, f"T{r}", f"=SUM(K{r}:{'N' if ringkas else 'S'}{r})", nf=NF)
        _sel(ws, f"U{r}", f"=IFERROR(T{r}/J{r},0)", nf="0.0%")
        _sel(ws, f"X{r}", f"=H{r}+I{r}-J{r}-T{r}", nf=NF)
        _sel(ws, f"AF{r}", None, nf=NF)
        if n == "CE7":
            _sel(ws, f"F{r}", n, tebal=True, isi=KUNING)
    # TOTAL
    rt = BARIS_TOTAL
    _sel(ws, f"E{rt}", "TOTAL", tebal=True, isi=KUNING)
    ws.merge_cells(f"E{rt}:F{rt}")
    for c in KOL_TOTAL:
        if ringkas and c in HID:
            continue
        _sel(ws, f"{c}{rt}", f"=SUM({c}{BARIS0}:{c}{rt - 1})", tebal=True, isi=KUNING, nf=NF)
    _sel(ws, f"U{rt}", f"=IFERROR(T{rt}/J{rt},0)", tebal=True, isi=KUNING, nf="0.0%")
    _sel(ws, f"Y{BARIS_Y}", f"=SUM(Y{BARIS0}:Y{BARIS_SNI})", tebal=True, nf=NF, kotak=False)


def _sheet_bulan(wb, bulan, dept, prev_sheet, riwayat, hari=None, per=None, ringkas=False):
    ws = wb.create_sheet(NAMA_SHEET[int(bulan[5:]) - 1])
    _kepala(ws, bulan, dept, per if hari else None, ringkas, hari)
    if riwayat is not None:
        _baris(ws, bulan, dept, None, prev_sheet, riwayat, ringkas=ringkas)
        cat = ["Angka bulan ini dari file REKAPAN lama (gabungan QC + SK)."]
    else:
        df, cat = R.data_bulan(bulan, dept, hari)
        _baris(ws, bulan, dept, df, prev_sheet, sebagian=bool(hari), ringkas=ringkas)
    ws[f"E{BARIS_Y + 2}"] = "Catatan:"
    ws[f"E{BARIS_Y + 2}"].font = Font(name=F, bold=True, size=9)
    if hari:
        cat = [f"Periode {per}: rencana, pengambilan, bagus, dan afkir = jumlah tanggal terpilih; STOK AWAL = stok sistem akhir hari sebelum periode (bukan dijumlah); STOK SISTEM = stok awal + pengambilan - bagus - afkir; "
               "STOK AKHIR = hasil hitung aktual (opname) terbaru di dalam periode, kosong bila tidak ada. Stok body hanya ada di laporan sebulan penuh."] + cat
    aturan = ["Baris CE7 = CE7 + semua warna; baris SNI = jumlah semua type CW kecuali CW52J.",
              "Stok sistem = (stok bulan lalu + pengambilan) - (pcs bagus OP100 + afkir proses + lengket + kotor + garis). Afkir OP105-OP120 sudah termasuk dalam bagus OP100.",
              "Afkir proses mengikuti input/perbaikan foreman (sama dengan laporan afkir per karyawan); bila belum diinput foreman diambil dari SAP. Rincian M/LA/LB/F dibagi menurut porsi SAP.",
              "Kolom biru = angka dari aplikasi (nilai); hitam = rumus."] + cat
    for i, t in enumerate(aturan):
        ws[f"E{BARIS_Y + 3 + i}"] = t
        ws[f"E{BARIS_Y + 3 + i}"].font = Font(name=F, size=9, italic=True)
    if ringkas:
        _padatkan(ws)
    _tanda_tangan(ws)
    _gaya(ws, ringkas)
    return ws.title


def _rekapan(wb, tahun, ada, ringkas=False):
    ws = wb.create_sheet("REKAPAN PER BULAN")
    ws["B1"] = "PT. SURYA PERTIWI NUSANTARA"
    ws["B1"].font = Font(name=F, bold=True, size=12)
    ws["B2"] = "LAPORAN MONITORING PENGGUNAAN LABEL QUALITY CONTROL TK & SK"
    ws["B2"].font = Font(name=F, bold=True, size=12)
    pasang = [("NO", ""), ("BULAN", ""), ("RENCANA PRODUKSI", "G"), ("STOK AWAL BULAN", "H"), ("PENGAMBILAN (BKB)", "I"), ("BAGUS OP100", "J"),
              ("AFKIR PROSES", "K"), ("LENGKET", "L"), ("KOTOR", "M"), ("GARIS", "N"), ("PERBAIKAN", "O"), ("GERINDA", "P"), ("CEK ULANG", "Q"),
              ("TAP & TAD", "R"), ("SETTING CR", "S"), ("TOTAL RUSAK", "T"), ("PRESENTASE AFKIR (%)", "")]
    if ringkas:
        pasang = [x for x in pasang if x[1] not in HID]  # O..S dibuang (sebelum T diganti ke O)
    if ringkas:
        pasang = [(a, "O" if b == "T" else b) for a, b in pasang]  # kolom T sheet bulan ringkas bergeser ke O
    judul = [x[0] for x in pasang]
    asal = [x[1] for x in pasang]
    n = len(pasang)
    kR, kG, kT = L(2 + n - 1), L(2 + asal.index("G")), L(2 + asal.index("O" if ringkas else "T"))  # kolom persen, rencana, total rusak
    for i, t in enumerate(judul):
        _sel(ws, f"{L(2 + i)}8", t, tebal=True, isi=BIRU_TUA, rata="center", bungkus=True, ukuran=9).font = Font(name=F, bold=True, size=9, color="FFFFFF")
    ws.row_dimensions[8].height = 36
    for m in range(1, 13):
        r = 10 + m
        _sel(ws, f"B{r}", m, rata="center")
        _sel(ws, f"C{r}", R.NAMA_BULAN[m].upper())
        sh = NAMA_SHEET[m - 1]
        for i, c in enumerate(asal):
            if not c:
                continue
            _sel(ws, f"{L(2 + i)}{r}", f"='{sh}'!{c}{BARIS_TOTAL}" if sh in ada else None, nf=NF)
        _sel(ws, f"{kR}{r}", f"=IFERROR({kT}{r}/{kG}{r},0)" if sh in ada else None, nf="0.0%")
    _sel(ws, "B23", "TOTAL", tebal=True, isi=KUNING)
    ws.merge_cells("B23:C23")
    for i, c in enumerate(asal):
        if c:
            _sel(ws, f"{L(2 + i)}23", f"=SUM({L(2 + i)}11:{L(2 + i)}22)", tebal=True, isi=KUNING, nf=NF)
    _sel(ws, f"{kR}23", f"=IFERROR({kT}23/{kG}23,0)", tebal=True, isi=KUNING, nf="0.0%")
    ws.column_dimensions["A"].width = 2
    ws.column_dimensions["B"].width = 6
    ws.column_dimensions["C"].width = 14
    for ci in range(4, 2 + n + 1):
        ws.column_dimensions[L(ci)].width = 13
    ws["B25"] = ("Stok awal bulan = jumlah stok awal semua baris sheet bulan itu. Persentase = total rusak ÷ bagus OP100. "
                 "Semua angka menunjuk ke baris TOTAL tiap sheet bulan.")
    ws["B25"].font = Font(name=F, size=9, italic=True)


def buat(bulan, dept, setahun=False, hari=None, per=None, ringkas=False):
    """Workbook: satu sheet bulan (setahun=False) atau semua bulan tahun itu + REKAPAN PER BULAN (setahun=True).
    Bulan sebelum aplikasi berjalan (Januari–Oktober) hanya ada untuk dept 'GAB' (dari file REKAPAN lama)."""
    wb = Workbook()
    wb.remove(wb.active)
    if not setahun:
        _sheet_bulan(wb, bulan, dept, None, None, hari, per, ringkas)
        return wb
    tahun = bulan[:4]
    riw = R.riwayat()
    ada, prev = set(), None
    for m in range(1, 13):
        b = f"{tahun}-{m:02d}"
        if b in riw and dept == "GAB":
            prev = _sheet_bulan(wb, b, dept, prev, riw[b], None, None, ringkas)
        elif b in riw:
            continue  # bulan lama hanya tersedia gabungan
        else:
            prev = _sheet_bulan(wb, b, dept, prev, None, None, None, ringkas)
        ada.add(prev)
    _rekapan(wb, tahun, ada, ringkas)
    return wb


def bytes_xlsx(bulan, dept, setahun=False, hari=None, per=None, ringkas=False):
    buf = io.BytesIO()
    buat(bulan, dept, setahun, None if setahun else hari, per, ringkas).save(buf)
    return buf.getvalue()
