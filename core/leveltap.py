"""Proyek 4 - Laporan Level TAP (catatan hasil tes air panas).
Modul BARU: hanya MEMBACA tabel lama (hasil_YYYY-MM) dan menyimpan data barunya di tabel baru (tap_budomari, tap_saldo).
Aturan (lihat README 'Proyek 4'):
  * SAP lokasi 'QC OP120' saja (QCSK diabaikan), tanggal = Posting Date. Rencana TAP = Total Periksa, Hasil TAP = Total, Afkir = Afkir (E) Retak Air Panas.
  * Rencana Bagus / Kirim Gudang = file Budomari (sheet M1-RA..M5-RA kolom S dan T), dijumlah per type.
  * Level harian: akumulasi kolom Total; afkir E 1-4 turun satu level (akumulasi = batas bawah level baru, bagus hari itu tidak ditambah);
    afkir E >= 5 dalam sehari -> L1 / 0; 14 hari berturut-turut tanpa baris SAP OP120 pada type itu -> L1 / 0. Afkir selain E tidak mempengaruhi level."""
import calendar
import re
from datetime import date, datetime, timedelta

import pandas as pd

from core import store as _store

# tabel baru didaftarkan di sini (tanpa mengubah core/store.py)
_store.KOLOM.setdefault("tap_budomari", ["bulan", "minggu", "periode", "type", "rencana_bagus", "aktual_bagus", "file", "waktu"])
_store.KOLOM.setdefault("tap_saldo", ["type", "bulan_awal", "saldo", "aktivitas_terakhir", "lalu_rencana_bagus", "lalu_kirim_gudang",
                                      "lalu_rencana_tap", "lalu_hasil_tap", "lalu_afkir", "oleh", "waktu", "bulan_tampil"])

_store.KOLOM.setdefault("tap_riwayat", ["tgl", "type", "periksa", "total", "afkir_e", "file", "waktu"])  # riwayat SAP QC OP120 per hari per type (untuk bulan yang tidak ada di hasil_)

TYPES = ["L38V1", "L521V1A", "L521V3", "L529V1", "L568V3", "LW211CJ", "LW230J", "LW236CJ", "LW240CJ", "LW246J", "LW247CJ",
         "LW248JT1", "LW523NJ", "LW540J", "LW642CJ", "LW647CJ"]
AMBANG = [(0, 1), (200, 2), (500, 3), (1000, 4), (2000, 5)]
HARI_REHAT = 14
ROMAWI = ["I", "II", "III", "IV", "V"]
KOL_E = "Afkir (E) - Retak Air Panas"
_SUBTOTAL = {"Afkir Total", "Afkir (S) - Total", "Afkir (ZC) - Total"}  # jumlah turunan: tidak dihitung dua kali

# Rantai level dimulai 1 April 2026 (libur Lebaran: semua type reset 30 Maret). Saldo 1 April dari file LEVEL TAP April26.
BAWAAN_APR = {"L568V3": 16, "LW230J": 15, "LW240CJ": 38, "LW540J": 12}
# nilai Bln. LALU bulan pertama yang ditampilkan (Oktober 2026) dari file LEVEL TAP / CATATAN TAP Oktober milik admin (bulan pertama, boleh diubah di halaman admin)
BAWAAN_OKT = {
    "L38V1": (127, (126, 116, 94, 94, 0)), "L568V3": (0, (247, 268, 251, 248, 2)), "LW211CJ": (141, (635, 665, 599, 595, 4)),
    "LW230J": (622, (832, 848, 40, 40, 0)), "LW236CJ": (136, (338, 341, 325, 324, 1)), "LW240CJ": (174, (541, 527, 232, 231, 1)),
    "LW247CJ": (200, (1214, 1142, 672, 669, 2)), "LW540J": (291, (93, 78, 78, 78, 0)), "LW642CJ": (0, (298, 287, 293, 287, 6)),
}


# ---------------------------------------------------------------- dasar
def level_dari(acc):
    return max(l for t, l in AMBANG if acc >= t)


def batas_bawah(level):
    return dict((l, t) for t, l in AMBANG)[level]


def _data():
    from core import data  # impor tunda: modul ini juga dipakai tes tanpa Streamlit
    return data


def minggu_tgl(bulan):
    """[(awal, akhir)] x5 (tanggal 1..31). Sama dengan pembagian minggu laporan pemakaian label (Sabtu-Jumat); hari-hari sisa di luar minggu ke-5
    (mis. 31 Okt yang jatuh hari Sabtu) digabung ke minggu ke-5. Minggu yang tidak ada = (0, -1)."""
    from core import rekap_pakai as R
    out, sisa = [], []
    for n in range(1, 8):
        h = R.minggu_hari(n, bulan)
        if h:
            (out if len(out) < 5 else sisa).append([min(h), max(h)])
    if sisa and out:
        out[-1][1] = max(x[1] for x in sisa)
    out = [tuple(x) for x in out] + [(0, -1)] * (5 - len(out))
    return out


def bulan_seb(bulan):
    y, m = int(bulan[:4]), int(bulan[5:7])
    return f"{y - 1}-12" if m == 1 else f"{y}-{m - 1:02d}"


def bulan_sesudah(bulan):
    y, m = int(bulan[:4]), int(bulan[5:7])
    return f"{y + 1}-01" if m == 12 else f"{y}-{m + 1:02d}"


def _angka(s):
    return pd.to_numeric(s, errors="coerce").fillna(0)


# ---------------------------------------------------------------- data SAP (QC OP120)
def _dari_riwayat(bulan):
    """Bulan yang tidak punya data hasil_ OP120: pakai riwayat SAP OP120 (tabel tap_riwayat, diupload admin khusus Level TAP)."""
    r = _data().baca("tap_riwayat")
    kos = pd.DataFrame(columns=["tgl", "type", "shift", "nama", "periksa", "total", "afkir_e"])
    if r.empty:
        return kos
    r = r[r["tgl"].astype(str).str[:7] == bulan]
    if r.empty:
        return kos
    return pd.DataFrame({"tgl": pd.to_datetime(r["tgl"], errors="coerce").dt.date, "type": r["type"].astype(str).str.strip().str.upper(), "shift": "",
                         "nama": "(riwayat SAP)", "periksa": _angka(r["periksa"]), "total": _angka(r["total"]), "afkir_e": _angka(r["afkir_e"])}).dropna(subset=["tgl"]).reset_index(drop=True)


def sap_op120(bulan):
    """DataFrame baris SAP QC OP120 pada bulan Posting Date itu: tgl(date), type, shift, nama, periksa, total, afkir_e, dan kolom afkir lain.
    Sumber: hasil_YYYY-MM bila bulan itu ada di aplikasi dan punya baris QC OP120; bila tidak, riwayat SAP OP120 (tap_riwayat)."""
    kos = pd.DataFrame(columns=["tgl", "type", "shift", "nama", "periksa", "total", "afkir_e"])
    if bulan not in set(_data().daftar_bulan()):
        return _dari_riwayat(bulan)
    h = _data().baca(f"hasil_{bulan}")
    if h.empty or "lokasi" not in h.columns:
        return _dari_riwayat(bulan)
    h = h[h["lokasi"].astype(str).str.strip().str.upper() == "QC OP120"].copy()
    if h.empty:
        return _dari_riwayat(bulan)
    g = lambda c: _angka(h[c]) if c in h.columns else pd.Series(0, index=h.index)
    out = pd.DataFrame({
        "tgl": pd.to_datetime(h["tgl"], errors="coerce").dt.date,
        "type": h["type"].astype(str).str.strip().str.upper(),
        "shift": h["SAP | Shift"].astype(str).str.strip() if "SAP | Shift" in h.columns else "",
        "nama": h["nama_sap"].astype(str),
        "periksa": _angka(h["SAP | Total Periksa"]) if "SAP | Total Periksa" in h.columns else _angka(h["periksa"]),
        "total": g("SAP | Total"),
        "afkir_e": g("SAP | " + KOL_E),
    })
    for c in h.columns:
        if c.startswith("SAP | Afkir (") and c[6:] != KOL_E and c[6:] not in _SUBTOTAL:
            out["A|" + c[6:]] = _angka(h[c])
    return out.dropna(subset=["tgl"]).reset_index(drop=True)


def sap_rentang(bulan_awal, bulan_akhir):
    b, bagian = bulan_awal, []
    while b <= bulan_akhir:
        bagian.append(sap_op120(b))
        b = bulan_sesudah(b)
    bagian = [x for x in bagian if len(x)]
    return pd.concat(bagian, ignore_index=True) if bagian else sap_op120("0000-00")


def aktivitas_terakhir_sap(sebelum_bulan, bulan_mundur=8):
    """{type: tanggal terakhir ada baris QC OP120} pada bulan-bulan sebelum 'sebelum_bulan' (dari data SAP di aplikasi)."""
    b, out = sebelum_bulan, {}
    for _ in range(bulan_mundur):
        b = bulan_seb(b)
        d = sap_op120(b)
        for t, g in d.groupby("type"):
            out[t] = max(out.get(t, g["tgl"].max()), g["tgl"].max())
    return out


def baca_riwayat_sap(file):
    """File SAP (Catatan Periksa) -> (DataFrame[tgl,type,periksa,total,afkir_e] per hari per type, catatan). Hanya Lokasi 'QC OP120' (Posting Date).
    Dipakai untuk bulan yang datanya tidak ada di aplikasi; TIDAK menyentuh data hasil kerja."""
    df = pd.read_excel(file)
    perlu = ["Posting Date", "Type", "Lokasi", "Total Periksa", "Total", KOL_E]
    hilang = [c for c in perlu if c not in df.columns]
    if hilang:
        raise ValueError("Kolom tidak ditemukan di file SAP: " + ", ".join(hilang))
    catatan = []
    kunci = [c for c in df.columns if c != "No."]
    n0 = len(df)
    df = df[df["Posting Date"].notna()].drop_duplicates(subset=kunci)
    if len(df) < n0:
        catatan.append(f"{n0 - len(df)} baris kosong/kembar dibuang.")
    pd_ = df["Posting Date"]
    if pd.api.types.is_numeric_dtype(pd_):  # tanggal tersimpan sebagai nomor seri Excel
        tg = pd.Timestamp("1899-12-30") + pd.to_timedelta(pd_.astype(float), unit="D")
    else:
        tg = pd.to_datetime(pd_, errors="coerce")
    df = df.assign(_tg=tg.dt.strftime("%Y-%m-%d"))
    df = df[df["Lokasi"].astype(str).str.strip().str.upper() == "QC OP120"]
    if df.empty:
        raise ValueError("Tidak ada baris Lokasi 'QC OP120' di file ini.")
    g = df.assign(type=df["Type"].astype(str).str.strip().str.upper(), periksa=_angka(df["Total Periksa"]), total=_angka(df["Total"]),
                  afkir_e=_angka(df[KOL_E])).groupby(["_tg", "type"], as_index=False)[["periksa", "total", "afkir_e"]].sum()
    g = g.rename(columns={"_tg": "tgl"})
    g = g[g["type"].isin(TYPES)]
    for c in ("periksa", "total", "afkir_e"):
        g[c] = g[c].astype(int)
    return g, catatan


def simpan_riwayat_sap(df, nama_file):
    """Ganti baris riwayat pada tanggal-tanggal yang ada di file; tanggal lain tetap."""
    w = datetime.now(_data().WIB).strftime("%Y-%m-%d %H:%M")
    lama = _data().baca("tap_riwayat")
    lama = lama[~lama["tgl"].isin(set(df["tgl"]))]
    baru = pd.concat([lama, df.assign(file=nama_file, waktu=w)], ignore_index=True).astype(str)
    _data().tulis("tap_riwayat", baru[_store.KOLOM["tap_riwayat"]])


# ---------------------------------------------------------------- saldo awal & Budomari
def baca_saldo():
    d = _data().baca("tap_saldo")
    return d


def bulan_awal():
    d = baca_saldo()
    if d.empty:
        return None
    return d["bulan_awal"].astype(str).min()


def bulan_tampil():
    """Bulan pertama yang ditampilkan di laporan (default = bulan awal rantai)."""
    d = baca_saldo()
    if d.empty:
        return None
    bt = d["bulan_tampil"].astype(str).str.strip() if "bulan_tampil" in d.columns else pd.Series([""])
    bt = [x for x in bt if x]
    return min(bt) if bt else bulan_awal()


def simpan_saldo(baris, bulan, oleh="", tampil=None):
    """baris: {type: dict(saldo, aktivitas_terakhir, lalu=(rb,kg,rt,ht,afkir))}. Mengganti seluruh isian saldo awal.
    bulan = bulan awal rantai level; tampil = bulan pertama laporan (nilai 'lalu' berlaku untuk bulan itu)."""
    w = datetime.now(_data().WIB).strftime("%Y-%m-%d %H:%M")
    rows = []
    for t, v in baris.items():
        l = list(v.get("lalu") or (0, 0, 0, 0, 0)) + [0] * 5
        rows.append([t, bulan, int(v.get("saldo") or 0), str(v.get("aktivitas_terakhir") or ""), *map(int, l[:5]), oleh, w, tampil or bulan])
    df = pd.DataFrame(rows, columns=_store.KOLOM["tap_saldo"])
    _data().tulis("tap_saldo", df)


def baca_budomari(file):
    """File Laporan Budomari -> (DataFrame[bulan, minggu, periode, type, rencana_bagus, aktual_bagus], catatan). Kolom S = Rencana bagus, T = Actual bagus,
    dijumlah per type dari semua baris sheet M1-RA..M5-RA (kolom V yang #VALUE! tidak dipakai)."""
    import warnings
    import openpyxl
    warnings.filterwarnings("ignore")
    try:
        wb = openpyxl.load_workbook(file, data_only=True, read_only=False)
    except Exception as e:
        raise ValueError("File Budomari tidak bisa dibuka: " + str(e)[:120])
    catatan, rows, bulan = [], [], None
    bln = {n.upper(): i for i, n in enumerate(["", "JANUARI", "FEBRUARI", "MARET", "APRIL", "MEI", "JUNI", "JULI", "AGUSTUS", "SEPTEMBER", "OKTOBER", "NOVEMBER", "DESEMBER"])}
    for n in range(1, 6):
        nama = f"M{n}-RA"
        if nama not in wb.sheetnames:
            catatan.append(f"Sheet {nama} tidak ada: minggu {ROMAWI[n - 1]} dilewati.")
            continue
        ws = wb[nama]
        periode = str(ws["C3"].value or "").strip()
        m = re.search(r"([A-Za-z]+)\s+(\d{4})", periode)
        if not m or m.group(1).upper() not in bln:
            raise ValueError(f"Periode di sheet {nama} sel C3 tidak terbaca: '{periode}'")
        b = f"{m.group(2)}-{bln[m.group(1).upper()]:02d}"
        if bulan and b != bulan:
            raise ValueError(f"Sheet {nama} bulan {b}, sheet lain bulan {bulan}: file campur bulan.")
        bulan = b
        jum = {}
        for r in range(7, ws.max_row + 1):
            t = ws.cell(r, 3).value
            if not isinstance(t, str):
                continue
            t = t.strip().upper()
            if t not in TYPES:
                continue
            s_, a_ = ws.cell(r, 19).value, ws.cell(r, 20).value
            x = jum.setdefault(t, [0, 0])
            x[0] += s_ if isinstance(s_, (int, float)) else 0
            x[1] += a_ if isinstance(a_, (int, float)) else 0
        for t in TYPES:
            x = jum.get(t, [0, 0])
            rows.append([b, str(n), periode, t, int(round(x[0])), int(round(x[1])), "", ""])
    if not rows:
        raise ValueError("Tidak ada sheet M1-RA sampai M5-RA di file ini.")
    return pd.DataFrame(rows, columns=_store.KOLOM["tap_budomari"]), catatan


def simpan_budomari(df, nama_file):
    w = datetime.now(_data().WIB).strftime("%Y-%m-%d %H:%M")
    df = df.assign(file=nama_file, waktu=w)
    for c in ("minggu", "rencana_bagus", "aktual_bagus"):
        df[c] = df[c].astype(str)
    _data().upsert("tap_budomari", df, ["bulan", "minggu", "type"])


def _budomari(bulan):
    d = _data().baca("tap_budomari")
    d = d[d["bulan"].astype(str) == bulan]
    out = {}
    for t, m, a, b in zip(d["type"], d["minggu"], d["rencana_bagus"], d["aktual_bagus"]):
        out[(t, int(float(m)))] = (int(float(a or 0)), int(float(b or 0)))
    return out


# ---------------------------------------------------------------- level harian
_BLN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September", "Oktober", "November", "Desember"]


def _harian_type(df_t, awal, akhir, acc, terakhir):
    """Jalankan aturan per hari untuk satu type dari tanggal awal..akhir. Return (daftar hari, acc, terakhir).
    df_t: baris SAP OP120 type itu (kolom tgl, total, afkir_e)."""
    per = {}
    for tg, tot, e in zip(df_t["tgl"], df_t["total"], df_t["afkir_e"]):
        v = per.setdefault(tg, [0, 0, 0])
        v[0] += tot; v[1] += e; v[2] += 1
    hari, d = [], awal
    while d <= akhir:
        ada = d in per
        tot, e = (per[d][0], per[d][1]) if ada else (0, 0)
        ket = ""
        lv0 = level_dari(acc)
        jeda = (d - terakhir).days if terakhir else 0
        if terakhir and ((ada and jeda > HARI_REHAT) or (not ada and jeda >= HARI_REHAT)):
            if acc:
                ket = f"reset: {HARI_REHAT} hari tanpa proses"
            acc = 0
        if ada:
            if e >= 5:
                acc, ket = 0, f"afkir E {int(e)} pcs (>=5) -> L1"
            elif e > 0:
                if level_dari(acc) > 1:
                    acc = batas_bawah(level_dari(acc) - 1)
                    ket = f"afkir E {int(e)} pcs -> turun ke L{level_dari(acc)}"
                else:
                    acc, ket = 0, f"afkir E {int(e)} pcs (sudah L1)"
            else:
                acc += tot
            terakhir = d
        lv1 = level_dari(acc)
        ket = ""
        if lv1 != lv0:
            ket = f"{'Naik' if lv1 > lv0 else 'Turun'} Level {lv1} per tanggal {d.day} {_BLN[d.month - 1]} {d.year}"
        hari.append(dict(tgl=d, total=int(tot), afkir_e=int(e), ada=ada, acc=int(acc), level=lv1, ket=ket))
        d += timedelta(days=1)
    return hari, acc, terakhir


def _awal_type(t, saldo_df):
    r = saldo_df[saldo_df["type"] == t]
    if r.empty:
        return 0, None, (0, 0, 0, 0, 0)
    r = r.iloc[0]
    try:
        ter = date.fromisoformat(str(r["aktivitas_terakhir"])[:10]) if str(r["aktivitas_terakhir"]).strip() else None
    except ValueError:
        ter = None
    lalu = tuple(int(float(r[c] or 0)) for c in ("lalu_rencana_bagus", "lalu_kirim_gudang", "lalu_rencana_tap", "lalu_hasil_tap", "lalu_afkir"))
    return int(float(r["saldo"] or 0)), ter, lalu


def _hari_dari(bulan_mulai, bulan_sampai, sap, saldo_df):
    """{type: [hari...]} dari 1 bulan_mulai sampai akhir bulan_sampai (berantai dari saldo awal)."""
    y1, m1 = int(bulan_mulai[:4]), int(bulan_mulai[5:])
    y2, m2 = int(bulan_sampai[:4]), int(bulan_sampai[5:])
    awal, akhir = date(y1, m1, 1), date(y2, m2, calendar.monthrange(y2, m2)[1])
    out = {}
    for t in TYPES:
        acc, ter, _ = _awal_type(t, saldo_df)
        dt = sap[sap["type"] == t]
        out[t] = _harian_type(dt, awal, akhir, acc, ter)[0]
    return out


# ---------------------------------------------------------------- laporan bulanan
def laporan(bulan):
    """{'ok': bool, 'pesan': str, 'baris': {type: dict(lalu=[...,level], minggu=[{rb,kg,rt,ht,af,level}...5], total=[..., level])}}.
    Level dihitung berantai dari bulan awal rantai (saldo awal). Bln. LALU bulan pertama yang ditampilkan = isian 'lalu'; bulan berikutnya = TOTAL bulan sebelumnya."""
    sd = baca_saldo()
    ba, bt = bulan_awal(), bulan_tampil()
    if sd.empty or not ba:
        return dict(ok=False, pesan="Saldo awal belum diisi (admin: Level TAP → Saldo awal).", baris={})
    if bulan < bt:
        return dict(ok=False, pesan=f"Laporan dimulai dari {bt}. Bulan sebelumnya tidak ditampilkan.", baris={})
    sap = sap_rentang(ba, bulan)
    hari = _hari_dari(ba, bulan, sap, sd)
    daftar, b = [], bt
    while b <= bulan:
        daftar.append(b); b = bulan_sesudah(b)
    lalu = {t: _awal_type(t, sd)[2] for t in TYPES}
    yt, mt = int(bt[:4]), int(bt[5:])
    sebelum = date(yt, mt, 1) - timedelta(days=1)
    lv_lalu = {}
    for t in TYPES:  # level akhir hari terakhir sebelum bulan tampil pertama (reset 14 hari sudah ikut)
        hh0 = [h for h in hari[t] if h["tgl"] == sebelum]
        lv_lalu[t] = hh0[0]["level"] if hh0 else level_dari(_awal_type(t, sd)[0])
    hasil = {}
    for bl in daftar:
        mg, bud = minggu_tgl(bl), _budomari(bl)
        y, m = int(bl[:4]), int(bl[5:])
        d_bl = sap[(sap["tgl"] >= date(y, m, 1)) & (sap["tgl"] <= date(y, m, calendar.monthrange(y, m)[1]))]
        baru = {}
        for t in TYPES:
            dt = d_bl[d_bl["type"] == t]
            hh = {h["tgl"]: h for h in hari[t]}
            ming = []
            for i, (a, z) in enumerate(mg):
                if z < a:
                    ming.append(dict(rb=0, kg=0, rt=0, ht=0, af=0, level=ming[-1]["level"] if ming else lv_lalu[t], kosong=True, ket="")); continue
                s_ = dt[(dt["tgl"] >= date(y, m, a)) & (dt["tgl"] <= date(y, m, z))]
                rb, kg = bud.get((t, i + 1), (0, 0))
                ket = "; ".join(k["ket"] for k in (hh[date(y, m, dd)] for dd in range(a, z + 1)) if k["ket"])
                ming.append(dict(rb=rb, kg=kg, rt=int(s_["periksa"].sum()), ht=int(s_["total"].sum()), af=int(s_["afkir_e"].sum()),
                                 level=hh[date(y, m, z)]["level"], acc=hh[date(y, m, z)]["acc"], kosong=False, ket=ket))
            tot = [sum(x[k] for x in ming) for k in ("rb", "kg", "rt", "ht", "af")]
            baru[t] = dict(lalu=list(lalu[t]) + [lv_lalu[t]], minggu=ming, total=tot + [ming[-1]["level"]], mg=mg)
        hasil = baru
        lalu = {t: tuple(baru[t]["total"][:5]) for t in TYPES}
        lv_lalu = {t: baru[t]["total"][5] for t in TYPES}
    return dict(ok=True, pesan="", baris=hasil, bulan=bulan, minggu=minggu_tgl(bulan), saldo_awal=ba)


def riwayat_harian(tipe, bulan):
    """Daftar harian satu type pada satu bulan: tgl, total, afkir E, akumulasi, level, keterangan."""
    sd = baca_saldo(); ba = bulan_awal()
    if sd.empty or bulan < ba:
        return []
    sap = sap_rentang(ba, bulan)
    y, m = int(bulan[:4]), int(bulan[5:])
    return [h for h in _hari_dari(ba, bulan, sap, sd)[tipe] if h["tgl"].year == y and h["tgl"].month == m]


def rincian_afkir(tipe, bulan, minggu):
    """(selisih, afkir_e_df, lain_df, info). selisih = (Rencana TAP - Hasil TAP) - Afkir E untuk type & minggu itu.
    afkir_e_df: tanggal, shift, type, PIC, pcs. lain_df: tanggal, shift, jenis afkir lain, PIC, pcs."""
    y, m = int(bulan[:4]), int(bulan[5:])
    a, z = (1, calendar.monthrange(y, m)[1]) if minggu == 0 else minggu_tgl(bulan)[minggu - 1]
    kos = pd.DataFrame(columns=["Tanggal", "Shift", "Type", "PIC", "Pcs"])
    if z < a:
        return 0, kos, pd.DataFrame(columns=["Tanggal", "Shift", "Jenis Afkir", "PIC", "Pcs"]), dict(rt=0, ht=0, e=0)
    d = sap_op120(bulan)
    d = d[(d["type"] == tipe) & (d["tgl"] >= date(y, m, a)) & (d["tgl"] <= date(y, m, z))]
    rt, ht, e = int(d["periksa"].sum()), int(d["total"].sum()), int(d["afkir_e"].sum())
    fmt = lambda t: t.strftime("%d/%m/%Y")
    ae = pd.DataFrame([[fmt(t), s, tp, n, int(v)] for t, s, tp, n, v in zip(d["tgl"], d["shift"], d["type"], d["nama"], d["afkir_e"]) if v > 0],
                      columns=kos.columns).sort_values("Tanggal") if (d["afkir_e"] > 0).any() else kos
    lain = []
    for c in [c for c in d.columns if c.startswith("A|")]:
        for t, s, n, v in zip(d["tgl"], d["shift"], d["nama"], d[c]):
            if v > 0:
                lain.append([fmt(t), s, c[2:], n, int(v)])
    lain = pd.DataFrame(lain, columns=["Tanggal", "Shift", "Jenis Afkir", "PIC", "Pcs"])
    return (rt - ht) - e, ae.reset_index(drop=True), lain, dict(rt=rt, ht=ht, e=e)
