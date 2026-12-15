"""Rencana produksi bulanan (file 'Draft Rencana Produksi' per pabrik). Hanya blok RENCANA PRODUKSI QUALITY CONTROL
yang dibaca; blok departemen lain (Forming, Dry Body, Glazing) diabaikan. Disimpan per (bulan, pabrik, dept)."""
import re
import pandas as pd
from core import data

KOLOM_HARI = ["bulan", "pabrik", "dept", "type", "tgl", "jumlah"]
KOLOM = ["bulan", "pabrik", "dept", "type", "periksa", "bagus", "file", "waktu"]
BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September", "Oktober", "November", "Desember"]


def bulan_dari_nama(nama):
    """'..._November_2026_...' -> '2026-11' (None bila tidak ditemukan)."""
    m = re.search(r"(" + "|".join(BULAN) + r")\D{0,3}(20\d\d)", str(nama), re.I)
    if not m:
        return None
    return f"{m.group(2)}-{[b.lower() for b in BULAN].index(m.group(1).lower()) + 1:02d}"


def nama_bulan(ym):
    try:
        return f"{BULAN[int(ym[5:7]) - 1]} {ym[:4]}"
    except Exception:
        return str(ym)


def kunci_type(t, mesin=""):
    """Nama type di rencana -> nama baris/label di rekap. CE7#W = label CE7; kolom M = 'CW420J (M)'."""
    t = str(t).strip()
    if t == "CE7#W":
        return "CE7"
    if str(mesin).strip().upper() == "M" and not t.endswith("(M)"):
        return f"{t} (M)"
    return t


def _angka(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else 0.0


DEPT_SK = {"SK-FF": "SK Firstfiring", "SK-RF": "SK Refiring"}
BLOK = {"QC": ("QUALITY CONTROL", "PERIKSA"), "KAMA": ("GLAZING", "GLAZUR")}  # KAMA = blok GLAZING (hasil glazur masuk kama/bakar)
NAMA_DEPT = {"QC": "QC", "KAMA": "KAMA"}


def _blok(ws, dept):
    """Satu blok departemen -> (total[type, periksa, bagus], harian[type, tgl, jumlah], forming[])."""
    judul, kolom_total = BLOK[dept]
    col0 = None
    for c in ws[3]:
        if isinstance(c.value, str) and judul in c.value.upper() and "RENCANA PRODUKSI" in c.value.upper():
            col0 = c.column
            break
    if col0 is None:
        raise ValueError(f"Blok 'RENCANA PRODUKSI {judul}' tidak ditemukan di baris 3.")
    cp = cb = None
    hari = {}
    for c in ws[10]:
        if c.column < col0:
            continue
        v = c.value
        if isinstance(v, (int, float)) and not isinstance(v, bool) and not cp and 1 <= int(v) <= 31:
            hari[c.column] = int(v)
        elif isinstance(v, str):
            u = v.strip().upper()
            if u == kolom_total:
                cp = c.column
            elif u == "BAGUS" and cp and not cb:
                cb = c.column
        if cb:
            break
    if cp is None or cb is None or not hari:
        raise ValueError(f"Kolom tanggal / {kolom_total} / BAGUS pada blok {judul} tidak ditemukan.")
    forming, tot, har = [], [], []
    akhir = ws.max_row
    for r in range(11, ws.max_row + 1):  # data berakhir di baris GRAND TOTAL (kolom A); di bawahnya hanya catatan
        a = ws.cell(r, 1).value
        if isinstance(a, str) and a.strip().upper().startswith("GRAND TOTAL"):
            akhir = r - 1
            break
    for r in range(11, akhir + 1):
        t = ws.cell(r, col0).value
        if not isinstance(t, str) or not t.strip():
            continue
        t = t.strip()
        u = t.upper()
        m = re.match(r"FORMING\s+(\d+)", u)
        if m:
            forming.append(int(m.group(1)))
            continue
        if u.startswith("GRAND TOTAL PC0"):
            break
        if u.startswith(("TOTAL", "GRAND TOTAL", "HAL")):
            continue
        k = kunci_type(t, ws.cell(r, col0 + 1).value) if dept == "QC" else kunci_type(t if t != "CE7#W" else "CE7", ws.cell(r, col0 + 1).value)
        tot.append({"type": k, "periksa": _angka(ws.cell(r, cp).value), "bagus": _angka(ws.cell(r, cb).value)})
        for c, d in hari.items():
            v = _angka(ws.cell(r, c).value)
            if v:
                har.append({"type": k, "tgl": d, "jumlah": v})
    if not tot:
        raise ValueError(f"Tidak ada baris type pada blok {judul}.")
    d = pd.DataFrame(tot).groupby("type", sort=False, as_index=False).sum()
    d["periksa"] = d["periksa"].round().astype(int)
    d["bagus"] = d["bagus"].round().astype(int)
    h = pd.DataFrame(har, columns=["type", "tgl", "jumlah"])
    if len(h):
        h = h.groupby(["type", "tgl"], as_index=False).sum()
        h["jumlah"] = h["jumlah"].round().astype(int)
    return d, h, forming


def baca_file(f):
    """-> (pabrik, {dept: (total, harian)}, peringatan[]). Pabrik dikenali dari nomor FORMING (1-4 = P1, 5-8 = P2).
    Blok QC (PERIKSA) dan KAMA (GLAZUR) dibaca; Forming & Dry Body diabaikan."""
    import openpyxl
    wb = openpyxl.load_workbook(f, data_only=True)
    if "Renc Produksi" not in wb.sheetnames:
        raise ValueError("Sheet 'Renc Produksi' tidak ditemukan. Pastikan ini file Draft Rencana Produksi.")
    ws = wb["Renc Produksi"]
    out, forming = {}, []
    for dept in BLOK:
        d, h, fm = _blok(ws, dept)
        out[dept] = (d, h)
        forming = forming or fm
    pabrik = "2" if forming and min(forming) >= 5 else "1"
    return pabrik, out, []


def baca_rf_master(f):
    """Master QC-SK RF (.xls, bisa puluhan MB): hanya sheet 'Input SK' dibaca. RF tidak punya rencana -> dipakai AKTUAL: jumlah kolom Bagus
    untuk Pekerjaan 100 (= Bagus OP100) per tanggal & type. Pabrik dari kolom PB: '1' = pabrik 1, '.1.' = pabrik 2 ('-' diabaikan).
    Type '... (M)' / '... (BC)' digabung ke type dasar; type berakhiran CRJP & 'spare' diabaikan. Kolom dicari lewat judul (tata letak asli maupun yang
    ada kolom penyesuaian tambahan sama-sama terbaca). -> (bulan|None, {pabrik: (total, harian)}, peringatan[]). Hanya hasil ringkas yang disimpan."""
    import xlrd
    isi = f.read() if hasattr(f, "read") else open(f, "rb").read()
    wb = xlrd.open_workbook(file_contents=isi, on_demand=True)
    nama = next((n for n in wb.sheet_names() if n.strip().lower() == "input sk"), None)
    if nama is None:
        raise ValueError("Sheet 'Input SK' tidak ditemukan.")
    sh = wb.sheet_by_name(nama)
    bulan, brs = None, None
    for r in range(0, min(sh.nrows, 20)):
        v = [str(x).strip() for x in sh.row_values(r)[:12]]
        for x in v:
            if x.lower().startswith("bulan") and not bulan:
                bulan = bulan_dari_nama(x)
        if "PB" in v and "Date" in v and "TYPE" in v:
            brs = r
            break
    if brs is None:
        raise ValueError("Baris judul (PB, Date, TYPE, Pekerjaan, Bagus) pada sheet Input SK tidak ditemukan.")
    hdr = [str(x).strip() for x in sh.row_values(brs)]
    try:
        ix = {k: hdr.index(k) for k in ("PB", "Date", "TYPE", "Pekerjaan", "Bagus")}
    except ValueError as e:
        raise ValueError(f"Kolom judul tidak lengkap: {e}")
    acc, abaikan = {}, 0
    for r in range(brs + 1, sh.nrows):
        v = sh.row_values(r)
        pek, tg = v[ix["Pekerjaan"]], v[ix["Date"]]
        if not isinstance(tg, (int, float)) or not isinstance(pek, (int, float)) or int(pek) != 100:
            continue
        pb = str(v[ix["PB"]]).strip()
        pab = "1" if pb in ("1", "1.0") else ("2" if pb == ".1." else None)
        t = re.sub(r"\s*\((M|BC)\)\s*$", "", str(v[ix["TYPE"]]).strip())
        b = v[ix["Bagus"]]
        if not isinstance(b, (int, float)) or not b:
            continue
        if pab is None or not t or t.lower() == "spare" or t.upper().endswith("CRJP"):
            abaikan += int(b)
            continue
        k = kunci_type(t, "")
        acc[(pab, k, int(tg))] = acc.get((pab, k, int(tg)), 0) + b
    out = {}
    for pab in ("1", "2"):
        rows = [(k, d, round(v)) for (p_, k, d), v in acc.items() if p_ == pab]
        h = pd.DataFrame(rows, columns=["type", "tgl", "jumlah"])
        d = h.groupby("type", as_index=False)["jumlah"].sum().rename(columns={"jumlah": "periksa"})
        d["bagus"] = d["periksa"]
        out[pab] = (d, h)
    warn = [f"{abaikan:,} pcs bagus diabaikan (pabrik '-' atau type CRJP/spare).".replace(",", ".")] if abaikan else []
    return bulan, out, warn


def baca_sk_ff(f):
    """File 'Draft Rencana Produksi dan Bagus QC SK First Firing': blok 'RENCANA PRODUKSI QUALITY CONTROL FIRST FIRING' (kolom AX..CL pada contoh),
    baris tanggal 1..31, kolom PERIKSA (rencana) & BAGUS. Satu file memuat FORMING 1-4 (pabrik 1) dan FORMING 5-8 (pabrik 2); tiap bagian ditutup baris 'TOTAL n'.
    Baris setelah TOTAL terakhir (ringkasan RF) diabaikan. -> (bulan 'YYYY-MM'|None, {pabrik: (total, harian)}, peringatan[]); None bila format bukan ini."""
    import openpyxl
    wb = openpyxl.load_workbook(f, data_only=True)
    ws = None
    for w in wb.worksheets:
        for r in w.iter_rows(min_row=1, max_row=8):
            for c in r:
                if isinstance(c.value, str) and "RENCANA PRODUKSI" in c.value.upper() and "QUALITY CONTROL" in c.value.upper():
                    ws, col0, row0 = w, c.column, c.row
                    break
            if ws:
                break
        if ws:
            break
    if ws is None:
        return None
    bulan = None
    for r in range(row0, row0 + 6):
        if str(ws.cell(r, col0).value or "").strip().lower() == "bulan":
            bulan = bulan_dari_nama(str(ws.cell(r, col0 + 1).value or ""))
    brs = None
    for r in range(row0 + 2, row0 + 12):
        if sum(1 for c in range(col0 + 1, col0 + 60) if isinstance(ws.cell(r, c).value, (int, float)) and 1 <= ws.cell(r, c).value <= 31) >= 10:
            brs = r
            break
    if brs is None:
        raise ValueError("Baris tanggal (1-31) pada blok Quality Control tidak ditemukan.")
    hari, mulai = {}, False
    for c in range(col0 + 1, col0 + 60):  # deretan kolom tanggal yang bersambung (1..31)
        v = ws.cell(brs, c).value
        if isinstance(v, (int, float)) and 1 <= v <= 31:
            hari[c], mulai = int(v), True
        elif mulai:
            break
    cp = cb = None
    for c in range(max(hari) + 1, max(hari) + 14):
        v = str(ws.cell(brs, c).value or "").strip().upper()
        if v == "PERIKSA":
            cp = c
        elif v == "BAGUS":
            cb = c
    if cp is None:
        raise ValueError("Kolom PERIKSA tidak ditemukan di sebelah kanan kolom tanggal.")
    tot, har, buf, warn = {"1": [], "2": []}, {"1": [], "2": []}, [], []
    for r in range(brs + 1, ws.max_row + 1):
        t = ws.cell(r, col0).value
        u = str(t).strip().upper() if t is not None else ""
        m = re.match(r"TOTAL\s+(\d)$", u)
        if m:
            pab = "1" if int(m.group(1)) <= 4 else "2"
            for rr in buf:
                k = kunci_type(str(ws.cell(rr, col0).value).strip(), "")
                jml, bg = _angka(ws.cell(rr, cp).value), (_angka(ws.cell(rr, cb).value) if cb else 0.0)
                tot[pab].append({"type": k, "periksa": jml, "bagus": bg})
                for c, d in hari.items():
                    v = _angka(ws.cell(rr, c).value)
                    if v:
                        har[pab].append({"type": k, "tgl": d, "jumlah": v})
            buf = []
            continue
        if u.startswith("FORMING") or not u:
            continue
        if u.startswith("TOTAL PERIKSA") or u.startswith("GRAND"):
            break
        if not isinstance(t, str):
            if _angka(ws.cell(r, cp).value):
                warn.append(f"Baris {r}: ada rencana {int(_angka(ws.cell(r, cp).value))} pcs tanpa nama type, diabaikan.")
            continue
        buf.append(r)
    out = {}
    for pab in ("1", "2"):
        if not tot[pab]:
            continue
        d = pd.DataFrame(tot[pab]).groupby("type", sort=False, as_index=False).sum()
        d["periksa"] = d["periksa"].round().astype(int)
        d["bagus"] = d["bagus"].round().astype(int)
        h = pd.DataFrame(har[pab], columns=["type", "tgl", "jumlah"])
        if len(h):
            h = h.groupby(["type", "tgl"], as_index=False).sum()
            h["jumlah"] = h["jumlah"].round().astype(int)
        out[pab] = (d, h)
    if not out:
        raise ValueError("Tidak ada baris type pada blok rencana SK Firstfiring.")
    return bulan, out, warn


def baca_sk(f, nama=""):
    """Rencana produksi SK (Firstfiring / Refiring) — pembaca umum: cari blok berjudul 'RENCANA PRODUKSI', kolom tanggal 1..31 dan kolom total.
    -> (pabrik, (total, harian), peringatan[]). Pabrik dari tulisan 'PABRIK: n' / nama file; bila tidak ketemu '1' (bisa diganti di layar)."""
    import openpyxl
    wb = openpyxl.load_workbook(f, data_only=True)
    ws = None
    for w in wb.worksheets:
        if any(isinstance(c.value, str) and "RENCANA PRODUKSI" in c.value.upper() for r in w.iter_rows(min_row=1, max_row=8) for c in r):
            ws = w
            break
    if ws is None:
        raise ValueError("Judul 'RENCANA PRODUKSI' tidak ditemukan di 8 baris pertama. Kirim contoh file SK-nya supaya formatnya bisa disesuaikan.")
    judul = [c for r in ws.iter_rows(min_row=1, max_row=8) for c in r if isinstance(c.value, str) and "RENCANA PRODUKSI" in c.value.upper()]
    col0 = min(c.column for c in judul)
    brs = None
    for r in range(5, 20):  # baris tanggal: >= 10 angka 1..31 di kanan kolom type
        n = sum(1 for c in range(col0 + 1, col0 + 60) if isinstance(ws.cell(r, c).value, (int, float)) and 1 <= ws.cell(r, c).value <= 31)
        if n >= 10:
            brs = r
            break
    if brs is None:
        raise ValueError("Baris tanggal (1-31) tidak ditemukan. Kirim contoh file SK-nya supaya formatnya bisa disesuaikan.")
    hari = {c: int(ws.cell(brs, c).value) for c in range(col0 + 1, col0 + 60)
            if isinstance(ws.cell(brs, c).value, (int, float)) and 1 <= ws.cell(brs, c).value <= 31}
    ct = None
    for c in range(max(hari) + 1, max(hari) + 12):
        for rr in range(brs - 2, brs + 2):
            v = ws.cell(rr, c).value
            if isinstance(v, str) and v.strip().upper() in ("TOTAL", "JUMLAH", "PERIKSA", "KIRIM", "BAGUS", "TOTAL BULAN"):
                ct = ct or c
    tot, har = [], []
    for r in range(brs + 1, ws.max_row + 1):
        t = ws.cell(r, col0).value
        if not isinstance(t, str) or not t.strip():
            continue
        u = t.strip().upper()
        if u.startswith("GRAND TOTAL"):
            break
        if u.startswith(("TOTAL", "FORMING", "HAL")):
            continue
        k = kunci_type(t.strip(), "")
        dh = {d: _angka(ws.cell(r, c).value) for c, d in hari.items()}
        jml = _angka(ws.cell(r, ct).value) if ct else sum(dh.values())
        tot.append({"type": k, "periksa": jml, "bagus": 0.0})
        for d, v in dh.items():
            if v:
                har.append({"type": k, "tgl": d, "jumlah": v})
    if not tot:
        raise ValueError("Tidak ada baris type pada blok rencana SK.")
    d = pd.DataFrame(tot).groupby("type", sort=False, as_index=False).sum()
    d["periksa"] = d["periksa"].round().astype(int)
    d["bagus"] = 0
    h = pd.DataFrame(har, columns=["type", "tgl", "jumlah"])
    if len(h):
        h = h.groupby(["type", "tgl"], as_index=False).sum()
        h["jumlah"] = h["jumlah"].round().astype(int)
    m = re.search(r"PABRIK\s*:?\s*(\d)", " ".join(str(c.value) for r in ws.iter_rows(min_row=1, max_row=6) for c in r if isinstance(c.value, str)).upper()) \
        or re.search(r"(?:PABRIK\s*|\bP)(\d)\b", str(nama).upper())
    return (m.group(1) if m else "1"), (d, h), []


def simpan(bulan, pabrik, hasil, nama_file, lintas_pabrik=False):
    """hasil = {dept: (total, harian)} dari baca_file. Data lama (bulan, pabrik, dept) diganti."""
    for dept in ([] if lintas_pabrik else hasil):  # upload ulang file bernama sama = menggantikan, walau pabrik terbaca lain
        for tb in ("rencana_qc", "rencana_harian"):
            _hapus_file(tb, bulan, dept, nama_file, keep_pabrik=str(pabrik))
    for dept, (d, h) in hasil.items():
        b = pd.DataFrame({"bulan": bulan, "pabrik": str(pabrik), "dept": dept, "type": d["type"], "periksa": d["periksa"],
                          "bagus": d["bagus"], "file": nama_file, "waktu": data.sekarang()})
        _ganti("rencana_qc", b[KOLOM], bulan, pabrik, dept, ["bulan", "pabrik", "dept", "type"])
        hh = pd.DataFrame({"bulan": bulan, "pabrik": str(pabrik), "dept": dept, "type": h["type"], "tgl": h["tgl"], "jumlah": h["jumlah"]})
        _ganti("rencana_harian", hh[KOLOM_HARI], bulan, pabrik, dept, ["bulan", "pabrik", "dept", "type", "tgl"])


def _hapus_file(tabel, bulan, dept, nama_file, keep_pabrik):
    """Hapus baris bulan+dept yang berasal dari file bernama sama tetapi pabrik berbeda (sisa upload lama yang pabriknya terbaca lain)."""
    lama = data.baca_segar(tabel)
    if lama.empty or "file" not in lama.columns and tabel == "rencana_qc":
        return
    q = lama[(lama["bulan"] == bulan) & (lama["dept"] == dept) & (lama["pabrik"].astype(str) != keep_pabrik)]
    if tabel == "rencana_qc":
        q = q[q["file"] == nama_file]
        if len(q):
            data.upsert(tabel, q.iloc[0:0], ["bulan", "pabrik", "dept", "type"], hapus=q[["bulan", "pabrik", "dept", "type"]])
        return
    # rencana_harian tidak menyimpan nama file: ikut hapus pabrik yang sama dengan baris rencana_qc yang dihapus
    t = data.baca_segar("rencana_qc")
    ada = {str(x) for x in t[(t["bulan"] == bulan) & (t["dept"] == dept)]["pabrik"]} if len(t) else set()
    q = q[~q["pabrik"].astype(str).isin(ada)]
    if len(q):
        data.upsert(tabel, q.iloc[0:0], ["bulan", "pabrik", "dept", "type", "tgl"], hapus=q[["bulan", "pabrik", "dept", "type", "tgl"]])


def _ganti(tabel, baru, bulan, pabrik, dept, kunci):
    lama = data.baca_segar(tabel)
    hapus = lama[(lama["bulan"] == bulan) & (lama["pabrik"].astype(str) == str(pabrik)) & (lama["dept"] == dept)] if len(lama) else None
    data.upsert(tabel, baru, kunci, hapus=hapus[kunci] if hapus is not None and len(hapus) else None)


def harian(bulan, dept="QC"):
    """DataFrame[pabrik, type, tgl, jumlah] untuk bulan & dept."""
    d = data.baca_segar("rencana_harian")
    if d.empty:
        return d
    d = d[(d["bulan"] == bulan) & (d["dept"] == dept)].copy()
    d["tgl"] = pd.to_numeric(d["tgl"], errors="coerce").fillna(0).astype(int)
    d["jumlah"] = pd.to_numeric(d["jumlah"], errors="coerce").fillna(0).astype(int)
    return d


def ada():
    d = data.baca("rencana_qc")
    return d


def per_type(bulan, dept="QC"):
    """{type: periksa} gabungan semua pabrik untuk bulan itu."""
    d = data.baca_segar("rencana_qc")
    if d.empty:
        return {}
    d = d[(d["bulan"] == bulan) & (d["dept"] == dept)].copy()
    d["periksa"] = pd.to_numeric(d["periksa"], errors="coerce").fillna(0)
    return d.groupby("type")["periksa"].sum().astype(int).to_dict()


def bulan_tersedia():
    d = data.baca("rencana_qc")
    return sorted(set(d["bulan"])) if len(d) else []
