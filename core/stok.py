"""Stok label: dua jenis stok yang dijumlahkan.

  1. Stok FOREMAN (stok utama): bertambah dari Input Label Bagus (label dari packing), berkurang saat operator menerima label,
     bertambah lagi bila stok meja dikembalikan ke foreman.
  2. Stok MEJA (satu saldo per meja per label): bertambah saat operator menerima label / stok dipindah masuk,
     berkurang oleh pemakaian (pcs bagus SAP + semua kategori afkir) dan oleh pemindahan keluar.

Label SNI punya stok sendiri (diterima dan dipindah terpisah dari type induknya).
Pemakaian operator dibebankan ke meja tempat dia bekerja pada hari itu (dari penerimaan label atau input label afkir).
Tombol Kosongkan Label Meja mereset semua meja satu pabrik menjadi 0 mulai awal tanggal tombol ditekan.
Hasil hitung dengan ADJUST mengganti saldo lokasi itu (foreman / satu meja) di akhir tanggal hitung."""
import os
import re
import time
import uuid
from collections import defaultdict
from datetime import date, datetime, timedelta

import pandas as pd

from core import data, label, laporan, logic

MULAI = os.environ.get("QC_MULAI_STOK", "2026-11-20")  # lembar stok baru: dihitung dari tanggal ini (stok awal = hasil opname/ADJUST akhir shift B); kejadian sebelum tanggal ini diabaikan. Ubah ke 2026-11-01 bila data 1-20 Nov sudah dirapikan.
FOREMAN = "FOREMAN"        # stok Foreman QC (Pabrik 1 dan Pabrik 2)
FOREMAN_SK = "FOREMAN SK"  # stok Foreman SK (pabrik QC SK); data lama tanpa keterangan = QC
DEPT = {"QC": ["Pabrik 1", "Pabrik 2"], "SK": ["QC SK"]}


def dept_pabrik(pabrik):
    return "SK" if pabrik == "QC SK" else "QC"


def foreman_dept(dept):
    return FOREMAN_SK if dept == "SK" else FOREMAN


def adalah_foreman(lk):
    return lk in (FOREMAN, FOREMAN_SK)


def dept_lokasi(lk):
    if lk == FOREMAN_SK:
        return "SK"
    if lk == FOREMAN:
        return "QC"
    return dept_pabrik(lk.split("|", 1)[0])


def dept_cocok(lk, dept):
    return not dept or dept_lokasi(lk) == dept


def lok(pabrik, meja):
    return f"{pabrik}|{meja}"


def lok_nama(lk):
    if lk == FOREMAN_SK:
        return "Foreman SK"
    if not lk or lk == FOREMAN:
        return "Foreman QC"
    p, m = lk.split("|", 1)
    return f"Meja {m} · {p}"


def _lok_pisah(lk):
    p, m = lk.split("|", 1)
    return p, m


def semua_label():
    """Semua label yang punya stok: label biasa + satu label SNI, berurutan seperti tabel jenis label."""
    t = label.jenis_tabel()
    hasil = []
    for lb in t["label"]:
        if lb and lb not in hasil:
            hasil.append(lb)
    if label.SNI not in hasil and any(label.punya_sni(x) for x in hasil):
        hasil.append(label.SNI)
    return hasil


def _int(x):
    try:
        return int(float(x))
    except (TypeError, ValueError):
        return 0


def _id():
    return datetime.now(data.WIB).strftime("%Y%m%d%H%M%S") + "-" + uuid.uuid4().hex[:6]


def _waktu():
    return datetime.now(data.WIB).strftime("%H:%M:%S")


def _jm(w):
    """Jam transaksi sebagai penanda '@HH:MM' (ditambahkan di ujung keterangan kejadian ledger; dipakai tabel Telusuri). '' bila tidak ada."""
    m = re.search(r"(\d{1,2}):(\d{2})", str(w or ""))
    return f"@{int(m.group(1)):02d}:{m.group(2)}" if m else ""


def hari_ini():
    return datetime.now(data.WIB).strftime("%Y-%m-%d")


_memo = {"t": 0.0, "v": 0, "d": {}}
_versi = [0]


def _bersih():
    _versi[0] += 1
    _memo["d"] = {}


# ---------------------------------------------------------------- riwayat
def catat_riwayat(jenis, kunci, sebelum, sesudah, oleh, tgl=""):
    d = pd.DataFrame([{"waktu": datetime.now(data.WIB).strftime("%Y-%m-%d %H:%M:%S"), "tgl": tgl, "oleh": oleh, "jenis": jenis,
                       "kunci": kunci, "sebelum": sebelum, "sesudah": sesudah}], columns=["waktu", "tgl", "oleh", "jenis", "kunci", "sebelum", "sesudah"])
    data.upsert("label_riwayat", d, ["waktu", "kunci", "jenis"])


def riwayat_daftar(kunci_awal="", batas=30):
    d = data.baca("label_riwayat")
    if d.empty:
        return d
    if kunci_awal:
        d = d[d["kunci"].astype(str).str.startswith(kunci_awal)]
    return d.sort_values("waktu", ascending=False).head(batas).reset_index(drop=True)


# ---------------------------------------------------------------- 1. label diterima foreman (dari packing)
def terima_simpan(tgl, baris, oleh, dept="QC"):
    """baris = [(label, jumlah)]. Satu baris per input. Masuk stok Foreman departemen itu (QC | SK)."""
    waktu = _waktu()
    d = pd.DataFrame([{"tgl": tgl, "waktu": waktu, "label": lb, "jumlah": int(n), "oleh": oleh, "dept": dept} for lb, n in baris if lb and _int(n) > 0],
                    columns=["tgl", "waktu", "label", "jumlah", "oleh", "dept"])
    if len(d):
        d["waktu"] = [f"{waktu}.{i}" for i in range(len(d))]
        data.upsert("label_terima", d, ["tgl", "waktu", "label", "dept"])
        data.catat_update("STOK LABEL")
        _bersih()
    return len(d)


def terima_hapus(tgl, waktu, lb, oleh=""):
    h = pd.DataFrame([{"tgl": tgl, "waktu": waktu, "label": lb}])
    data.upsert("label_terima", pd.DataFrame(columns=["tgl", "waktu", "label", "jumlah", "oleh", "dept"]), ["tgl", "waktu", "label"], hapus=h)
    catat_riwayat("hapus label bagus", f"{tgl}|{lb}", "", "dihapus", oleh, tgl)
    _bersih()


def terima_ubah(tgl, waktu, lb, tgl_baru, lb_baru, jumlah_baru, oleh=""):
    """Ubah satu penerimaan (type, jumlah, tanggal). Jam dan pencatat asli tetap. Return pesan kesalahan atau None."""
    jumlah_baru = _int(jumlah_baru)
    if jumlah_baru <= 0:
        return "Jumlah harus lebih dari 0."
    if not lb_baru:
        return "Pilih type."
    if str(tgl_baru) > hari_ini():
        return "Tanggal tidak boleh di masa depan."
    d = data.baca("label_terima")
    if d.empty:
        return "Data penerimaan tidak ditemukan."
    m = d[(d["tgl"].astype(str) == str(tgl)) & (d["waktu"].astype(str) == str(waktu)) & (d["label"].astype(str) == str(lb))]
    if m.empty:
        return "Penerimaan ini sudah tidak ada (mungkin dihapus / diubah dari perangkat lain)."
    r = m.iloc[0].to_dict()
    baru = dict(r, tgl=str(tgl_baru), label=lb_baru, jumlah=jumlah_baru)
    kol = list(d.columns)
    dn = pd.DataFrame([baru], columns=kol)
    data.upsert("label_terima", dn, ["tgl", "waktu", "label"])
    if (str(tgl_baru), str(lb_baru)) != (str(tgl), str(lb)):
        h = pd.DataFrame([{"tgl": tgl, "waktu": waktu, "label": lb}])
        data.upsert("label_terima", pd.DataFrame(columns=kol), ["tgl", "waktu", "label"], hapus=h)
    catat_riwayat("ubah label bagus", f"{tgl}|{lb}", f"{tgl} {lb} {_int(r.get('jumlah'))}", f"{tgl_baru} {lb_baru} {jumlah_baru}", oleh, str(tgl_baru))
    data.catat_update("STOK LABEL")
    _bersih()
    return None


def terima_daftar(bulan=None, dept=None):
    d = data.baca("label_terima")
    if d.empty:
        return d
    d = d.copy()
    if "dept" not in d.columns:
        d["dept"] = ""
    d["dept"] = d["dept"].replace("", "QC")
    if dept:
        d = d[d["dept"] == dept]
    d["jumlah"] = d["jumlah"].map(_int)
    if bulan:
        d = d[d["tgl"].astype(str).str[:7] == bulan]
    return d.sort_values(["tgl", "waktu"], ascending=False).reset_index(drop=True)


# ---------------------------------------------------------------- 2. label diterima operator (foreman -> meja)
def meja_terima_daftar(prn=None, tgl=None):
    d = data.baca("label_meja")
    if d.empty:
        return d
    d = d.copy()
    d["jumlah"] = d["jumlah"].map(_int)
    if prn:
        d = d[d["prn"] == prn]
    if tgl:
        d = d[d["tgl"] == tgl]
    return d.sort_values(["tgl", "waktu"], ascending=False).reset_index(drop=True)


def meja_terima_simpan(tgl, prn, nama, pabrik, meja, baris, oleh):
    """baris = [(label, jumlah)]. Return pesan galat (str) atau None bila tersimpan."""
    if not pabrik or not meja:
        return "Pabrik dan nomor meja wajib dipilih."
    baris = [(lb, _int(n)) for lb, n in baris if lb and _int(n) > 0]
    if not baris:
        return "Isi minimal satu type label dengan jumlah lebih dari 0."
    if str(tgl) > hari_ini():
        return "Tanggal tidak boleh lebih dari hari ini."
    waktu = _waktu()
    d = pd.DataFrame([{"id": _id(), "tgl": tgl, "waktu": waktu, "prn": prn, "nama": nama, "pabrik": pabrik, "meja": str(meja),
                       "label": lb, "jumlah": n, "oleh": oleh} for lb, n in baris], columns=["id", "tgl", "waktu", "prn", "nama", "pabrik", "meja", "label", "jumlah", "oleh"])
    d["id"] = [f"{x}-{i}" for i, x in enumerate(d["id"])]
    data.upsert("label_meja", d, ["id"])
    data.catat_update("STOK LABEL")
    _bersih()
    return None


PRN_FOREMAN = "FOREMAN"  # penanda baris label_meja yang diinput/dikoreksi foreman (bukan operator)


def meja_cek(tgl, pabrik, meja):
    """Label diterima satu meja pada satu tanggal, satu baris per type:
    DataFrame[label, jumlah (total semua input + koreksi), oleh (pengisi terakhir), foreman (True bila pengisi terakhir foreman), jam, n]."""
    kol = ["label", "jumlah", "oleh", "foreman", "jam", "n"]
    d = data.baca("label_meja")
    if d.empty:
        return pd.DataFrame(columns=kol)
    d = d[(d["tgl"] == tgl) & (d["pabrik"] == pabrik) & (d["meja"].astype(str) == str(meja))].copy()
    if d.empty:
        return pd.DataFrame(columns=kol)
    d["jumlah"] = d["jumlah"].map(_int)
    d = d.sort_values("waktu")
    baris = []
    for lb, g in d.groupby("label", sort=False):
        t = g.iloc[-1]
        baris.append({"label": lb, "jumlah": int(g["jumlah"].sum()), "oleh": (t["nama"] or t["oleh"] or "").strip(),
                      "foreman": str(t["prn"]) == PRN_FOREMAN, "jam": str(t["waktu"])[:5], "n": len(g)})
    out = pd.DataFrame(baris, columns=kol)
    return out.set_index("label").loc[urut_label(set(out["label"]))].reset_index()


def meja_cek_simpan(tgl, pabrik, meja, target, oleh):
    """target = {label: jumlah akhir}. Selisih terhadap total tercatat disimpan sebagai baris koreksi foreman (jumlah bisa minus);
    input asli operator tidak dihapus. Return (jumlah type berubah, pesan galat atau None)."""
    if not pabrik or not meja:
        return 0, "Pabrik dan nomor meja wajib dipilih."
    if str(tgl) > hari_ini():
        return 0, "Tanggal tidak boleh lebih dari hari ini."
    if any(_int(v) < 0 for v in target.values()):
        return 0, "Jumlah tidak boleh di bawah 0."
    cur = meja_cek(tgl, pabrik, meja)
    ada = dict(zip(cur["label"], cur["jumlah"]))
    waktu = _waktu()
    baris, riwayat = [], []
    for lb, v in target.items():
        delta = _int(v) - ada.get(lb, 0)
        if not delta:
            continue
        baris.append({"id": f"{_id()}-{len(baris)}", "tgl": tgl, "waktu": waktu, "prn": PRN_FOREMAN, "nama": oleh, "pabrik": pabrik,
                      "meja": str(meja), "label": lb, "jumlah": delta, "oleh": oleh})
        riwayat.append({"waktu": datetime.now(data.WIB).strftime("%Y-%m-%d %H:%M:%S"), "tgl": tgl, "oleh": oleh, "jenis": "koreksi label meja",
                        "kunci": f"{tgl}|{pabrik}|{meja}|{lb}", "sebelum": str(ada.get(lb, 0)), "sesudah": str(_int(v))})
    if not baris:
        return 0, None
    data.upsert("label_meja", pd.DataFrame(baris, columns=["id", "tgl", "waktu", "prn", "nama", "pabrik", "meja", "label", "jumlah", "oleh"]), ["id"])
    data.upsert("label_riwayat", pd.DataFrame(riwayat, columns=["waktu", "tgl", "oleh", "jenis", "kunci", "sebelum", "sesudah"]), ["waktu", "kunci", "jenis"])
    data.catat_update("STOK LABEL")
    _bersih()
    return len(baris), None


def meja_terima_hapus(id_, oleh):
    d = data.baca("label_meja")
    x = d[d["id"] == id_]
    if x.empty:
        return
    r = x.iloc[0]
    data.upsert("label_meja", pd.DataFrame(columns=list(d.columns)), ["id"], hapus=pd.DataFrame([{"id": id_}]))
    catat_riwayat("hapus label diterima", f"{r['tgl']}|{r['prn']}|{r['pabrik']}|{r['meja']}|{r['label']}", f"{_int(r['jumlah'])}", "dihapus", oleh, r["tgl"])
    _bersih()


def meja_terima_koreksi(id_, label_baru, jumlah, pabrik, meja, prn, nama, oleh):
    """Perbaiki satu entri 'label diterima' di meja (karyawan salah ketik type/jumlah/meja/nama). Return galat (str) atau None."""
    d = data.baca("label_meja")
    x = d[d["id"] == id_]
    if x.empty:
        return "Entri tidak ditemukan."
    if not label_baru or not pabrik or not meja:
        return "Type, pabrik, dan meja wajib diisi."
    if _int(jumlah) == 0:
        return "Jumlah tidak boleh 0 (gunakan Hapus bila entri memang salah)."
    r = x.iloc[0].to_dict()
    sebelum = f"{r['label']} {_int(r['jumlah'])} @ {r['pabrik']}|{r['meja']} ({r.get('nama', '')})"
    r.update({"label": label_baru, "jumlah": str(_int(jumlah)), "pabrik": pabrik, "meja": str(meja), "prn": prn, "nama": nama})
    data.upsert("label_meja", pd.DataFrame([r], columns=list(d.columns)), ["id"])
    sesudah = f"{label_baru} {_int(jumlah)} @ {pabrik}|{meja} ({nama})"
    catat_riwayat("koreksi label diterima", f"{r['tgl']}|{id_}", sebelum, sesudah, oleh, r["tgl"])
    data.catat_update("STOK LABEL")
    _bersih()
    return None


def _ringkas_saldo(tgl=None):
    s, _ = saldo(tgl)
    return {k: v for k, v in s.items() if v}


def selisih_saldo(sebelum, sesudah):
    """Daftar [(lokasi, label, sebelum, sesudah)] yang saldonya berubah."""
    out = []
    for k in sorted(set(sebelum) | set(sesudah)):
        a, b = sebelum.get(k, 0), sesudah.get(k, 0)
        if a != b:
            out.append((k[0], k[1], a, b))
    return out


def timpa_opname(tgl, lokasi_daftar, label_daftar):
    """Hasil ADJUST opname bertanggal >= tgl yang menimpa saldo (lokasi, label) tertentu -> koreksi sebelum tanggal itu tidak mengubah stok sesudahnya.
    Return [(tgl_opname, lokasi, label, aktual)]."""
    h = data.baca("label_hitung")
    if h.empty:
        return []
    if "lokasi" not in h.columns:
        h["lokasi"] = ""
    h["lokasi"] = h["lokasi"].replace("", FOREMAN)
    h = h[(h["adjust"] == "ya") & (h["tgl"] >= tgl) & h["lokasi"].isin(list(lokasi_daftar)) & h["label"].isin(list(label_daftar))]
    h = h.sort_values(["tgl", "waktu"]).drop_duplicates(["tgl", "lokasi", "label"], keep="last")
    return [(r.tgl, r.lokasi, r.label, _int(r.aktual)) for r in h.itertuples()]


def meja_terakhir(prn, sampai=None):
    """(pabrik, meja) terakhir operator itu (dari penerimaan label atau input label afkir) sebelum/sampai tanggal."""
    sampai = sampai or hari_ini()
    d = data.baca("label_meja")
    cand = []
    if len(d):
        d = d[(d["prn"] == prn) & (d["tgl"] <= sampai)]
        cand += [(r.tgl, r.waktu, r.pabrik, str(r.meja)) for r in d.itertuples()]
    a = data.baca("label_afkir")
    if len(a):
        a = a[(a["prn"] == prn) & (a["tgl"] <= sampai)]
        cand += [(r.tgl, r.waktu, r.pabrik, str(r.meja)) for r in a.itertuples()]
    if not cand:
        return None, None
    c = sorted(cand)[-1]
    return c[2], c[3]


# ---------------------------------------------------------------- 3. pemindahan stok
def pindah_simpan(tgl, dari_pabrik, dari_meja, ke, baris, oleh, prn=""):
    """ke = FOREMAN (kembali ke Foreman departemen meja asal) atau (pabrik, meja). baris = [(label, jumlah)]. Return galat (str) atau None."""
    if not dari_pabrik or not dari_meja:
        return "Meja asal belum dipilih."
    if ke != FOREMAN and (not ke or not ke[0] or not ke[1]):
        return "Alamat pindah wajib dilengkapi (foreman, atau pabrik dan meja tujuan)."
    if ke != FOREMAN and (ke[0], str(ke[1])) == (dari_pabrik, str(dari_meja)):
        return "Meja tujuan tidak boleh sama dengan meja asal."
    baris = [(lb, _int(n)) for lb, n in baris if lb and _int(n) > 0]
    if not baris:
        return "Isi jumlah yang dipindahkan (lebih dari 0) untuk minimal satu type."
    stok_asal = stok_meja(dari_pabrik, dari_meja, tgl)
    for lb, n in baris:
        if n > stok_asal.get(lb, 0):
            return f"Jumlah {lb} yang dipindahkan ({n}) melebihi stok di meja asal ({stok_asal.get(lb, 0)})."
    kp, km = ("", "") if ke == FOREMAN else (ke[0], str(ke[1]))
    waktu = _waktu()
    d = pd.DataFrame([{"id": f"{_id()}-{i}", "tgl": tgl, "waktu": waktu, "dari_pabrik": dari_pabrik, "dari_meja": str(dari_meja),
                       "ke_pabrik": kp, "ke_meja": km, "label": lb, "jumlah": n, "oleh": oleh, "prn": prn} for i, (lb, n) in enumerate(baris)],
                    columns=["id", "tgl", "waktu", "dari_pabrik", "dari_meja", "ke_pabrik", "ke_meja", "label", "jumlah", "oleh", "prn"])
    data.upsert("label_pindah", d, ["id"])
    data.catat_update("STOK LABEL")
    _bersih()
    return None


def pindah_daftar(prn=None, tgl=None):
    d = data.baca("label_pindah")
    if d.empty:
        return d
    d = d.copy()
    d["jumlah"] = d["jumlah"].map(_int)
    if prn:
        d = d[d["prn"] == prn]
    if tgl:
        d = d[d["tgl"] == tgl]
    return d.sort_values(["tgl", "waktu"], ascending=False).reset_index(drop=True)


def pindah_ubah(id_, jumlah, oleh):
    """Ubah jumlah satu pemindahan (stok asal harus cukup). Return galat (str) atau None; tercatat di riwayat."""
    d = data.baca("label_pindah")
    x = d[d["id"] == id_]
    if x.empty:
        return "Pemindahan tidak ditemukan (mungkin sudah dihapus)."
    r = x.iloc[0].copy()
    n = _int(jumlah)
    if n <= 0:
        return "Jumlah harus lebih dari 0 (untuk membatalkan gunakan Hapus)."
    lama = _int(r["jumlah"])
    if n > lama:
        sisa = stok_meja(r["dari_pabrik"], r["dari_meja"], r["tgl"]).get(r["label"], 0)
        if n - lama > sisa:
            return f"Menambah {n - lama} pcs melebihi stok meja asal pada akhir hari itu ({sisa})."
    r["jumlah"] = str(n)
    data.upsert("label_pindah", pd.DataFrame([r], columns=list(d.columns)), ["id"])
    catat_riwayat("ubah pemindahan", f"{r['tgl']}|{r['dari_pabrik']}|{r['dari_meja']}|{r['label']}", f"{lama}", f"{n}", oleh, r["tgl"])
    data.catat_update("STOK LABEL")
    _bersih()
    return None


def pindah_hapus(id_, oleh):
    d = data.baca("label_pindah")
    x = d[d["id"] == id_]
    if x.empty:
        return
    r = x.iloc[0]
    data.upsert("label_pindah", pd.DataFrame(columns=list(d.columns)), ["id"], hapus=pd.DataFrame([{"id": id_}]))
    catat_riwayat("hapus pemindahan", f"{r['tgl']}|{r['dari_pabrik']}|{r['dari_meja']}|{r['label']}", f"{_int(r['jumlah'])}", "dihapus", oleh, r["tgl"])
    _bersih()


# ---------------------------------------------------------------- 3a. distribusi / pinjam label antar foreman (QC <-> SK)
def distribusi_simpan(tgl, dari, ke, baris, oleh, ket=""):
    """dari, ke = 'QC' | 'SK'. baris = [(label, jumlah)]. Return galat (str) atau None."""
    if dari not in DEPT or ke not in DEPT or dari == ke:
        return "Pilih foreman asal dan foreman tujuan yang berbeda (QC / SK)."
    baris = [(lb, _int(n)) for lb, n in baris if lb and _int(n) > 0]
    if not baris:
        return "Isi minimal satu type label dengan jumlah lebih dari 0."
    if str(tgl) > hari_ini():
        return "Tanggal tidak boleh lebih dari hari ini."
    waktu = _waktu()
    d = pd.DataFrame([{"id": f"{_id()}-{i}", "tgl": tgl, "waktu": waktu, "dari": dari, "ke": ke, "label": lb, "jumlah": n, "oleh": oleh, "ket": ket}
                      for i, (lb, n) in enumerate(baris)], columns=["id", "tgl", "waktu", "dari", "ke", "label", "jumlah", "oleh", "ket"])
    data.upsert("label_distribusi", d, ["id"])
    catat_riwayat("distribusi foreman", f"{tgl}|{dari}>{ke}", "", ", ".join(f"{lb} {n}" for lb, n in baris)[:300], oleh, tgl)
    data.catat_update("STOK LABEL")
    _bersih()
    return None


def distribusi_daftar(batas=40):
    d = data.baca("label_distribusi")
    if d.empty:
        return d
    d = d.copy()
    d["jumlah"] = d["jumlah"].map(_int)
    return d.sort_values(["tgl", "waktu"], ascending=False).head(batas).reset_index(drop=True)


def distribusi_hapus(id_, oleh):
    d = data.baca("label_distribusi")
    x = d[d["id"] == id_]
    if x.empty:
        return
    r = x.iloc[0]
    data.upsert("label_distribusi", pd.DataFrame(columns=list(d.columns)), ["id"], hapus=pd.DataFrame([{"id": id_}]))
    catat_riwayat("hapus distribusi foreman", f"{r['tgl']}|{r['dari']}>{r['ke']}|{r['label']}", f"{_int(r['jumlah'])}", "dihapus", oleh, r["tgl"])
    _bersih()


# ---------------------------------------------------------------- 3b. operator pindah meja
def pindahmeja_simpan(tgl, prn, nama, dari, ke, baris, oleh):
    """dari/ke = (pabrik, meja). baris = [(label, sisa_fisik_di_meja_lama, dibawa_ke_meja_baru)].
    Pemakaian di meja lama = stok sistem (tanpa pcs bagus SAP operator ini hari itu) - sisa fisik. Sisa yang tidak dibawa tinggal di meja lama.
    Return galat (str) atau None."""
    if not dari or not dari[0] or not dari[1]:
        return "Meja saat ini wajib dipilih."
    if not ke or not ke[0] or not ke[1]:
        return "Meja selanjutnya wajib dipilih (pabrik dan nomor meja)."
    if (dari[0], str(dari[1])) == (ke[0], str(ke[1])):
        return "Meja selanjutnya tidak boleh sama dengan meja saat ini."
    if str(tgl) > hari_ini():
        return "Tanggal tidak boleh lebih dari hari ini."
    awal = stok_lokasi(lok(*dari), tgl, abaikan=(prn, tgl))
    waktu = _waktu()
    rows = []
    ring = []
    for i, (lb, sisa, bawa) in enumerate(baris):
        if not lb or sisa is None:
            continue
        sisa, bawa = _int(sisa), _int(bawa)
        if sisa < 0 or bawa < 0:
            return f"Jumlah {lb} tidak boleh minus."
        if bawa > sisa:
            return f"Label {lb} yang dibawa ({bawa}) melebihi sisa di meja ({sisa})."
        s0 = awal.get(lb, 0)
        rows.append({"id": f"{_id()}-{i}", "tgl": tgl, "waktu": waktu, "prn": prn, "nama": nama, "dari_pabrik": dari[0], "dari_meja": str(dari[1]),
                     "ke_pabrik": ke[0], "ke_meja": str(ke[1]), "label": lb, "bagus": max(0, s0 - sisa), "oleh": oleh,
                     "sisa": sisa, "bawa": bawa, "koreksi": max(0, sisa - s0)})
        ring.append(f"{lb} sisa {sisa} bawa {bawa}")
    if not rows:  # tidak ada label yang diisi: tetap catat perpindahannya
        rows.append({"id": f"{_id()}-0", "tgl": tgl, "waktu": waktu, "prn": prn, "nama": nama, "dari_pabrik": dari[0], "dari_meja": str(dari[1]),
                     "ke_pabrik": ke[0], "ke_meja": str(ke[1]), "label": "", "bagus": 0, "oleh": oleh, "sisa": 0, "bawa": 0, "koreksi": 0})
    kol = ["id", "tgl", "waktu", "prn", "nama", "dari_pabrik", "dari_meja", "ke_pabrik", "ke_meja", "label", "bagus", "oleh", "sisa", "bawa", "koreksi"]
    data.upsert("label_pindahmeja", pd.DataFrame(rows, columns=kol), ["id"])
    catat_riwayat("pindah meja", f"{tgl}|{prn}|{dari[0]}|{dari[1]}", lok_nama(lok(*dari)), (lok_nama(lok(*ke)) + " · " + "; ".join(ring))[:300], oleh, tgl)
    data.catat_update("STOK LABEL")
    _bersih()
    return None


def pindahmeja_daftar(prn=None, tgl=None):
    d = data.baca("label_pindahmeja")
    if d.empty:
        return d
    d = d.copy()
    for k in ("bagus", "sisa", "bawa", "koreksi"):
        if k not in d.columns:
            d[k] = 0
        d[k] = d[k].map(_int)
    if prn:
        d = d[d["prn"] == prn]
    if tgl:
        d = d[d["tgl"] == tgl]
    return d.sort_values(["tgl", "waktu"]).reset_index(drop=True)


def pindahmeja_hapus(waktu, tgl, prn, oleh):
    d = data.baca("label_pindahmeja")
    x = d[(d["waktu"] == waktu) & (d["tgl"] == tgl) & (d["prn"] == prn)]
    if x.empty:
        return
    r = x.iloc[0]
    data.upsert("label_pindahmeja", pd.DataFrame(columns=list(d.columns)), ["id"], hapus=x[["id"]])
    catat_riwayat("hapus pindah meja", f"{tgl}|{prn}|{r['dari_pabrik']}|{r['dari_meja']}", "", "dihapus", oleh, tgl)
    _bersih()


def afkir_hari(prn, tgl):
    """{(pabrik, meja, label): jumlah afkir} operator itu pada tanggal (input foreman, semua kategori)."""
    a = data.baca("label_afkir")
    out = defaultdict(int)
    if len(a):
        a = a[(a["prn"] == prn) & (a["tgl"] == tgl)]
        for r in a.itertuples():
            out[(r.pabrik, str(r.meja), r.type)] += sum(_int(getattr(r, j)) for j in laporan.JENIS)
    return dict(out)


# ---------------------------------------------------------------- 4. kosongkan label meja
def kosongkan(tgl, pabrik, oleh):
    if pabrik not in label.PABRIK:
        return "Pilih pabrik."
    d = pd.DataFrame([{"id": _id(), "tgl": tgl, "waktu": _waktu(), "pabrik": pabrik, "oleh": oleh}], columns=["id", "tgl", "waktu", "pabrik", "oleh"])
    data.upsert("label_kosong", d, ["id"])
    catat_riwayat("kosongkan label meja", f"{tgl}|{pabrik}", "", "semua meja jadi 0", oleh, tgl)
    data.catat_update("STOK LABEL")
    _bersih()
    return None


# ---------------------------------------------------------------- 5. hitung aktual (per lokasi)
def hitung_simpan(tgl, baris, oleh, adjust=False, lokasi=FOREMAN):
    """baris = [(label, aktual, sistem)]. adjust=True: aktual jadi saldo baru lokasi itu (akhir hari tgl)."""
    waktu = datetime.now(data.WIB).strftime("%H:%M:%S.%f")
    d = pd.DataFrame([{"tgl": tgl, "waktu": f"{waktu}-{i:02d}", "label": lb, "aktual": int(a), "sistem": int(sx),
                       "adjust": "ya" if adjust else "", "oleh": oleh, "lokasi": lokasi} for i, (lb, a, sx) in enumerate(baris) if lb],
                    columns=["tgl", "waktu", "label", "aktual", "sistem", "adjust", "oleh", "lokasi"])
    if len(d):
        data.upsert("label_hitung", d, ["tgl", "waktu", "label", "lokasi"])
        data.catat_update("STOK LABEL")
        _bersih()
    return len(d)


def hitung_terakhir(tgl=None, lokasi=FOREMAN):
    """Hasil hitung terbaru per label untuk satu lokasi (yang bertanggal tgl bila diberikan)."""
    kol = ["tgl", "waktu", "label", "aktual", "sistem", "adjust", "oleh", "lokasi"]
    d = data.baca("label_hitung")
    if d.empty:
        return pd.DataFrame(columns=kol)
    d = d.copy()
    if "lokasi" not in d.columns:
        d["lokasi"] = ""
    d["lokasi"] = d["lokasi"].replace("", FOREMAN)
    d = d[d["lokasi"] == lokasi]
    d["aktual"] = d["aktual"].map(_int)
    d["sistem"] = d["sistem"].map(_int)
    if tgl:
        d = d[d["tgl"] == tgl]
    return d.sort_values(["tgl", "waktu"]).drop_duplicates("label", keep="last").reset_index(drop=True)


# ---------------------------------------------------------------- 5b. stok opname (hitung fisik berkala)
KOSONG = "(kosong)"  # penanda "lokasi ini sudah dihitung dan kosong"


_SP = {}


def saldo_pagi(tgl):
    """{(lokasi, label): saldo} STOK SISTEM sebelum hasil hitung aktual tanggal tgl: semua kejadian sebelum tgl + kejadian pagi tgl (tanpa ADJUST dan pemakaian sore hari itu)."""
    ev, _t = _ledger_c(tgl)
    c_ = _SP.get(tgl)
    if c_ is not None and c_[0] is ev:  # ledger yang sama (memo 20 detik) -> hasil dipakai ulang
        return c_[1]
    if len(_SP) > 8:
        _SP.clear()
    hasil = _saldo_pagi_hitung(tgl, ev)
    _SP[tgl] = (ev, hasil)
    return hasil


def _saldo_pagi_hitung(tgl, ev):
    sal = defaultdict(int)
    for tg, o, jenis, lk, lb, v, *_k in ev:
        if tg > tgl or (tg == tgl and o >= 3):
            continue
        _terap(sal, jenis, lk, lb, v)
    return dict(sal)


def saldo_akhir_dept(tgl, dept):
    """{label: stok sistem} gabungan Foreman + semua meja departemen dept pada AKHIR hari tgl (semua kejadian sampai tgl, termasuk shift sore/B).
    Memakai ledger yang sama dengan Telusur Stok."""
    ev, _t = _ledger_c(tgl)
    sal = defaultdict(int)
    for tg, o, jenis, lk, lb, v, *_k in ev:
        if tg > tgl:
            break
        _terap(sal, jenis, lk, lb, v)
    out = defaultdict(int)
    for (lk, lb), n in sal.items():
        if lk and n and (lk == foreman_dept(dept) or (not adalah_foreman(lk) and dept_lokasi(lk) == dept)):
            out[lb] += n
    return dict(out)


def sistem_pagi(lokasi, tgl):
    return {lb: n for (lk, lb), n in saldo_pagi(tgl).items() if lk == lokasi and n != 0}


def meja_dikenal(dept, tgl):
    """Meja (bukan Foreman) departemen dept yang pernah punya kejadian stok sampai tgl."""
    ev, _t = _ledger_c(tgl)
    return sorted({lk for tg, _o, _j, lk, _lb, _v, *_k in ev if tg <= tgl and lk and not adalah_foreman(lk) and dept_cocok(lk, dept) and "|" in str(lk)})


def meja_belum_dihitung(tgl, dept):
    """Meja dept yang dikenal sistem tetapi tidak ada hitungannya pada opname tanggal tgl (akan dianggap 0 saat ADJUST)."""
    sdh = opname_status(tgl)
    return [lk for lk in meja_dikenal(dept, tgl) if lk not in sdh]


def opname_status(tgl):
    """{lokasi: True bila hasil hitung terakhir lokasi itu sudah di-ADJUST} untuk semua lokasi yang dihitung pada tanggal itu."""
    d = data.baca("label_hitung")
    if d.empty:
        return {}
    d = d[d["tgl"] == tgl].copy()
    if d.empty:
        return {}
    if "lokasi" not in d.columns:
        d["lokasi"] = ""
    d["lokasi"] = d["lokasi"].replace("", FOREMAN)
    out = {}
    for lk, g in d.groupby("lokasi"):
        g = g.sort_values("waktu")
        out[lk] = (g.drop_duplicates("label", keep="last")["adjust"] == "ya").all()
    return out


def opname_sebagian(tgl, lokasi):
    """Type yang hitungan terakhirnya BELUM di-ADJUST padahal lokasi itu sudah pernah di-ADJUST pada tanggal yang sama (mis. type ditambah/diubah sesudah ADJUST).
    Hitungan seperti ini tidak dipakai stok sampai di-ADJUST ulang. Return list type (kosong bila tidak ada)."""
    d = data.baca("label_hitung")
    if d.empty:
        return []
    d = d[d["tgl"] == tgl].copy()
    if "lokasi" not in d.columns:
        d["lokasi"] = ""
    d["lokasi"] = d["lokasi"].replace("", FOREMAN)
    d = d[d["lokasi"] == lokasi]
    if d.empty or not (d["adjust"] == "ya").any():
        return []
    g = d.sort_values("waktu").drop_duplicates("label", keep="last")
    return sorted(g[(g["adjust"] != "ya") & (g["label"] != KOSONG)]["label"])


def opname_baris(tgl, lokasi):
    """{label: (aktual, sistem)} hasil hitung terbaru satu lokasi pada tanggal itu (penanda kosong tidak ikut)."""
    h = hitung_terakhir(tgl, lokasi)
    sp = sistem_pagi(lokasi, tgl)  # SISTEM dihitung ulang dari data terkini (bukan salinan saat hitungan disimpan), supaya perbaikan transaksi langsung tampak
    return {r.label: (r.aktual, sp.get(r.label, 0)) for r in h.itertuples() if r.label != KOSONG}


def opname_info(tgl, lokasi):
    """(oleh, jam 'HH:MM', sudah_adjust) hitungan tersimpan satu lokasi pada tanggal itu; None bila belum pernah."""
    d = data.baca("label_hitung")
    if d.empty:
        return None
    d = d.copy()
    if "lokasi" not in d.columns:
        d["lokasi"] = ""
    d["lokasi"] = d["lokasi"].replace("", FOREMAN)
    d = d[(d["tgl"] == tgl) & (d["lokasi"] == lokasi)]
    if d.empty:
        return None
    d = d.sort_values("waktu")
    t = d.iloc[-1]
    return str(t.get("oleh", "")), str(t["waktu"])[:5], bool((d.drop_duplicates("label", keep="last")["adjust"] == "ya").all())


def opname_simpan(tgl, lokasi, aktual, oleh):
    """aktual = {label: jumlah}. Label yang punya stok sistem tetapi tidak diisi dianggap 0. Lokasi kosong tetap tercatat sudah dihitung."""
    sudah = opname_status(tgl).get(lokasi)
    lama = opname_baris(tgl, lokasi)
    sis = sistem_pagi(lokasi, tgl)
    baris = {}
    for lb in set(sis) | set(lama) | set(aktual):
        a = _int(aktual.get(lb, 0))
        sx = lama[lb][1] if (sudah and lb in lama) else sis.get(lb, 0)
        baris[lb] = (a, sx)
    rows = [(lb, a, sx) for lb, (a, sx) in baris.items()]
    if not rows:
        rows = [(KOSONG, 0, 0)]
    return hitung_simpan(tgl, rows, oleh, adjust=False, lokasi=lokasi)


def opname_adjust(tgl, oleh, lokasi_daftar=None, nol=None):
    """Jadikan hasil hitung (aktual) sebagai stok awal: semua lokasi yang dihitung pada tanggal itu (atau lokasi_daftar). Return jumlah lokasi.
    Semua lokasi ditulis SEKALIGUS (satu kali tulis per tabel) supaya cepat walau puluhan meja."""
    status = opname_status(tgl)
    pilih = [lk for lk in (lokasi_daftar or list(status)) if lk in status]
    nol = [lk for lk in (nol or []) if lk not in status]  # meja yang tidak dihitung: dianggap 0
    if not pilih and not nol:
        return 0
    d = data.baca("label_hitung").copy()
    if "lokasi" not in d.columns:
        d["lokasi"] = ""
    d["lokasi"] = d["lokasi"].replace("", FOREMAN)
    d = d[(d["tgl"] == tgl) & (d["lokasi"].isin(pilih))].sort_values(["tgl", "waktu"]).drop_duplicates(["lokasi", "label"], keep="last")
    # type yang punya stok sistem tetapi tidak dihitung -> aktual 0 (supaya muncul di laporan selisih)
    sp = saldo_pagi(tgl)
    tambahan = []
    for lk in pilih + nol:
        ada_lb = set(d[d["lokasi"] == lk]["label"]) if len(d) else set()
        for (l2, lb), n in sp.items():
            if l2 == lk and n != 0 and lb not in ada_lb:
                tambahan.append({"tgl": tgl, "waktu": "", "label": lb, "aktual": "0", "sistem": str(n), "adjust": "ya", "oleh": oleh, "lokasi": lk})
                ada_lb.add(lb)
        if lk in nol and not ada_lb:
            tambahan.append({"tgl": tgl, "waktu": "", "label": KOSONG, "aktual": "0", "sistem": "0", "adjust": "ya", "oleh": oleh, "lokasi": lk})
    if tambahan:
        d = pd.concat([d, pd.DataFrame(tambahan, columns=list(d.columns) if len(d.columns) else None)], ignore_index=True)
        pilih = pilih + [lk for lk in nol if lk not in pilih]
    if d.empty:
        return 0
    now = datetime.now(data.WIB)
    waktu = now.strftime("%H:%M:%S.%f")
    baris, riwayat, n = [], [], 0
    for lk in pilih:
        g = d[d["lokasi"] == lk]
        if g.empty:
            continue
        n += 1
        for r in g.itertuples():
            baris.append({"tgl": tgl, "waktu": f"{waktu}-{len(baris):04d}", "label": r.label, "aktual": _int(r.aktual), "sistem": _int(r.sistem),
                          "adjust": "ya", "oleh": oleh, "lokasi": lk})
        riwayat.append({"waktu": now.strftime("%Y-%m-%d %H:%M:%S"), "tgl": tgl, "oleh": oleh, "jenis": "adjust stok opname", "kunci": f"{tgl}|{lk}",
                        "sebelum": "", "sesudah": ", ".join(f"{r.label}={_int(r.aktual)}" for r in g.itertuples() if r.label != KOSONG)[:300]})
    data.upsert("label_hitung", pd.DataFrame(baris, columns=["tgl", "waktu", "label", "aktual", "sistem", "adjust", "oleh", "lokasi"]),
                ["tgl", "waktu", "label", "lokasi"])
    data.upsert("label_riwayat", pd.DataFrame(riwayat, columns=["waktu", "tgl", "oleh", "jenis", "kunci", "sebelum", "sesudah"]),
                ["waktu", "kunci", "jenis"])
    data.catat_update("STOK LABEL")
    _bersih()
    return n


def opname_koreksi(tgl, lokasi, perubahan, oleh):
    """Ubah jumlah hitung aktual type tertentu pada opname tanggal tgl di satu lokasi. perubahan = {label: aktual_baru}.
    Semua baris hitung (sebelum maupun sesudah ADJUST) untuk type itu diubah; type yang belum ada ditambahkan. Return galat (str) atau None."""
    perubahan = {lb: _int(a) for lb, a in perubahan.items() if lb}
    if not perubahan:
        return "Tidak ada perubahan."
    if any(a < 0 for a in perubahan.values()):
        return "Jumlah aktual tidak boleh negatif."
    d = data.baca("label_hitung")
    if "lokasi" not in d.columns:
        d["lokasi"] = ""
    lk = d["lokasi"].replace("", FOREMAN)
    sudah = opname_status(tgl).get(lokasi)
    if sudah is None:
        return "Opname lokasi itu pada tanggal tersebut tidak ditemukan."
    # lokasi yang SUDAH PERNAH di-ADJUST pada tanggal itu: hasil koreksi langsung berlaku (jangan tertinggal 'belum ADJUST' hanya karena satu type)
    sudah = bool(sudah) or bool(((d["tgl"] == tgl) & (lk == lokasi) & (d["adjust"] == "ya")).any())
    ubah, baru, sebelum, sesudah = [], [], [], []
    waktu = datetime.now(data.WIB).strftime("%H:%M:%S.%f")
    for i, (lb, a) in enumerate(sorted(perubahan.items())):
        m = (d["tgl"] == tgl) & (lk == lokasi) & (d["label"] == lb)
        if m.any():
            lama = _int(d[m].sort_values("waktu").iloc[-1]["aktual"])
            belum = sudah and (d[m].sort_values("waktu").iloc[-1]["adjust"] != "ya")
            if lama == a and not belum:
                continue
            x = d[m].copy()
            x["aktual"] = str(a)
            if sudah:
                x["adjust"] = "ya"
            ubah.append(x)
            sebelum.append(f"{lb}={lama}")
        else:
            sx = sistem_pagi(lokasi, tgl).get(lb, 0)
            baru.append({"tgl": tgl, "waktu": f"{waktu}-{i:02d}", "label": lb, "aktual": str(a), "sistem": str(sx),
                         "adjust": "ya" if sudah else "", "oleh": oleh, "lokasi": lokasi})
            sebelum.append(f"{lb}=(belum ada)")
        sesudah.append(f"{lb}={a}")
    if not sesudah:
        return "Tidak ada jumlah yang berubah."
    kol = list(d.columns)
    bagian = ubah + ([pd.DataFrame(baru, columns=kol)] if baru else [])
    data.upsert("label_hitung", pd.concat(bagian, ignore_index=True)[kol], ["tgl", "waktu", "label", "lokasi"])
    catat_riwayat("koreksi stok opname", f"{tgl}|{lokasi}", ", ".join(sebelum)[:300], ", ".join(sesudah)[:300], oleh, tgl)
    data.catat_update("STOK LABEL")
    _bersih()
    return None


# ---------------------------------------------------------------- label diterima dari meja lain (input karyawan) + laporan stok tidak sesuai
def stok_di_meja_lain(lb, tgl, kecuali):
    """Meja QC (bukan Foreman, bukan meja `kecuali`=(pabrik, meja)) yang punya stok type lb: [(lokasi, stok)] dari stok terbanyak."""
    sal, _ = saldo(tgl)
    ex = lok(kecuali[0], str(kecuali[1]))
    return sorted(((lk, int(n)) for (lk, b), n in sal.items() if b == lb and n > 0 and lk != ex and not adalah_foreman(lk) and dept_lokasi(lk) == "QC"),
                  key=lambda x: (-x[1], x[0]))


def terima_dari_meja_lain(tgl, prn, ke, ambil, oleh):
    """ke=(pabrik, meja) meja karyawan. ambil = [(lokasi_asal, label, jumlah)]. Setiap meja asal dicatat sebagai Pindah Label ke meja ini. Return galat (str) atau None."""
    ambil = [(lk, lb, _int(n)) for lk, lb, n in ambil if lk and lb and _int(n) > 0]
    if not ambil:
        return "Isi kolom DIAMBIL minimal satu baris."
    per = {}
    for lk, lb, n in ambil:
        per.setdefault(lk, []).append((lb, n))
    sal, _ = saldo(tgl)
    for lk, brs in per.items():  # periksa semua dulu agar tidak tersimpan setengah-setengah
        for lb, n in brs:
            if n > sal.get((lk, lb), 0):
                return f"{lb} di {lok_nama(lk)}: diambil {n} melebihi stok {max(sal.get((lk, lb), 0), 0)}."
    for lk, brs in per.items():
        ap, am = _lok_pisah(lk)
        g = pindah_simpan(tgl, ap, am, (ke[0], str(ke[1])), brs, oleh, prn)
        if g:
            return g
    return None


def lapor_simpan(tgl, prn, nama, pabrik, meja, lb, sistem, aktual, catatan=""):
    """Karyawan melaporkan stok meja tidak sama dengan sistem. Tidak mengubah stok; hanya notifikasi untuk foreman."""
    if not pabrik or not meja or not lb:
        return "Pilih pabrik, meja, dan type yang dilaporkan."
    if _int(aktual) < 0:
        return "Jumlah yang ada tidak boleh negatif."
    d = pd.DataFrame([{"id": _id(), "tgl": tgl, "waktu": _waktu(), "prn": prn, "nama": nama, "pabrik": pabrik, "meja": str(meja), "label": lb,
                       "sistem": _int(sistem), "aktual": _int(aktual), "catatan": str(catatan or "")[:200], "status": "buka", "oleh": "", "waktu_selesai": ""}],
                     columns=["id", "tgl", "waktu", "prn", "nama", "pabrik", "meja", "label", "sistem", "aktual", "catatan", "status", "oleh", "waktu_selesai"])
    data.upsert("label_lapor", d, ["id"])
    data.catat_update("STOK LABEL")
    return None


def lapor_buka():
    """Laporan karyawan yang belum diselesaikan foreman: list dict, terbaru dulu."""
    d = data.baca("label_lapor")
    if d.empty:
        return []
    d = d[d["status"] == "buka"].sort_values(["tgl", "waktu"], ascending=False)
    return [dict(r) for _i, r in d.iterrows()]


def lapor_selesai(id_, oleh, aktual=None):
    """Tutup laporan. aktual (int) = foreman mengoreksi stok meja itu menjadi sejumlah itu (hitung ulang + ADJUST hari ini); None = hanya selesai."""
    d = data.baca("label_lapor")
    x = d[d["id"] == id_]
    if x.empty:
        return "Laporan tidak ditemukan."
    r = x.iloc[0].copy()
    if r["status"] != "buka":
        return None
    if aktual is not None:
        lk, tg = lok(r["pabrik"], str(r["meja"])), hari_ini()
        sudah = opname_status(tg).get(lk)
        dasar = {lb: a for lb, (a, _s) in opname_baris(tg, lk).items()} if sudah is not None else dict(stok_lokasi(lk, tg))
        dasar[r["label"]] = _int(aktual)
        opname_simpan(tg, lk, dasar, oleh)
        opname_adjust(tg, oleh, [lk])
        catat_riwayat("koreksi dari laporan", f"{r['tgl']}|{lk}|{r['label']}", str(_int(r["sistem"])), str(_int(aktual)), oleh, tg)
    r["status"] = "selesai" if aktual is None else "dikoreksi"
    r["oleh"] = oleh
    r["waktu_selesai"] = datetime.now(data.WIB).strftime("%Y-%m-%d %H:%M:%S")
    data.upsert("label_lapor", pd.DataFrame([r]), ["id"])
    data.catat_update("STOK LABEL")
    _bersih()
    return None


# ---------------------------------------------------------------- notifikasi stok minus (butuh persetujuan foreman)
def _id_notif(tgl, lk, lb, prn=""):
    return f"{tgl}|{lk}|{lb}"


def notif_stok(sampai=None):
    """Meja QC yang saldo type labelnya MINUS di akhir hari karena pemakaian (pcs bagus SAP + afkir) hari itu, setelah ADJUST opname hari itu.
    'ambil_meja'  = ada meja QC lain yang masih punya type itu (diambil dari meja lain tanpa Pindah Label);
    'dari_foreman'= tidak ada meja yang punya stok (diambil dari Foreman tanpa tercatat).
    Return daftar dict(id, tgl, jenis, lokasi, label, prn, nama, kurang, sumber[(lokasi, stok)], foreman). Yang sudah diputuskan foreman tidak ikut."""
    sampai = sampai or hari_ini()
    ev, _t = _ledger_c(sampai)
    sudah = data.baca("label_notif")
    putus = set(sudah["id"]) if len(sudah) else set()
    sal, out, pakai = defaultdict(int), [], {}
    i, n = 0, len(ev)
    while i < n and ev[i][0] <= sampai:
        tgl = ev[i][0]
        pakai = defaultdict(lambda: [0, {}])  # (lokasi, label) -> [pemakaian hari itu, {(prn, nama): pcs SAP}]
        while i < n and ev[i][0] == tgl:
            _t0, o, jenis, lk, lb, v, *k = ev[i]
            i += 1
            if o == 4:  # sapu SK: bukan urusan notifikasi QC
                _terap(sal, jenis, lk, lb, v)
                continue
            if jenis == "tambah" and k and v < 0 and k[0][0] in ("SAP", "AFKIR", "PM_PAKAI") and not adalah_foreman(lk) and dept_lokasi(lk) == "QC":
                pk = pakai[(lk, lb)]
                pk[0] += -v
                if k[0][0] == "SAP":
                    kk = (k[0][3] if len(k[0]) > 3 else "", k[0][1])
                    pk[1][kk] = pk[1].get(kk, 0) + -v
            _terap(sal, jenis, lk, lb, v)
        for (lk, lb), (tot, siapa) in pakai.items():
            bal = sal.get((lk, lb), 0)
            kurang = min(-bal, tot) if bal < 0 else 0
            nid = _id_notif(tgl, lk, lb)
            if kurang <= 0 or nid in putus:
                continue
            prn, nama = max(siapa, key=siapa.get) if siapa else ("", "")
            sumber = sorted(((l2, s_) for (l2, b2), s_ in sal.items() if b2 == lb and s_ > 0 and l2 != lk and not adalah_foreman(l2) and dept_lokasi(l2) == "QC"),
                            key=lambda x: -x[1])
            out.append({"id": nid, "tgl": tgl, "jenis": "ambil_meja" if sumber else "dari_foreman", "lokasi": lk, "label": lb, "prn": prn,
                        "nama": nama, "kurang": int(kurang), "sumber": sumber, "foreman": int(sal.get((FOREMAN, lb), 0))})
    return out


def notif_putuskan(nid, status, oleh):
    """Catat keputusan foreman (abaikan) supaya notifikasi itu tidak muncul lagi."""
    tgl = nid.split("|", 1)[0]
    d = pd.DataFrame([{"id": nid, "tgl": tgl, "oleh": oleh, "waktu": datetime.now(data.WIB).strftime("%Y-%m-%d %H:%M:%S"), "status": status}],
                     columns=["id", "tgl", "oleh", "waktu", "status"])
    data.upsert("label_notif", d, ["id"])
    data.catat_update("STOK LABEL")
    _bersih()


def notif_setujui(n, jumlah, asal, oleh):
    """Setujui notifikasi n (dict dari notif_stok). ambil_meja: catat pemindahan meja asal -> meja ini sejumlah `jumlah` (sisa tetap di meja ini).
    dari_foreman: catat label diterima meja ini dari Foreman sejumlah `jumlah`. Return galat (str) atau None."""
    jumlah = _int(jumlah)
    if jumlah <= 0:
        return "Jumlah harus lebih dari 0."
    pabrik, meja = n["lokasi"].split("|", 1)
    if n["jenis"] == "ambil_meja":
        if not asal or "|" not in asal:
            return "Pilih meja asal label."
        ap, am = asal.split("|", 1)
        g = pindah_simpan(n["tgl"], ap, am, (pabrik, meja), [(n["label"], jumlah)], oleh, n["prn"])
    else:
        g = meja_terima_simpan(n["tgl"], n["prn"] or PRN_FOREMAN, n["nama"], pabrik, meja, [(n["label"], jumlah)], oleh)
    if g:
        return g
    catat_riwayat("setujui notifikasi stok", n["id"], "", f"{n['jenis']} {n['label']} {jumlah}" + (f" dari {asal}" if asal else ""), oleh, n["tgl"])
    return None


def adjust_terakhir(dept=None):
    """Adjust stok opname terakhir untuk dept (QC | SK | None): {'tgl': tanggal hitung, 'waktu': kapan diproses, 'oleh', 'lokasi': [..]} atau None."""
    r = data.baca("label_riwayat")
    if r.empty:
        return None
    r = r[r["jenis"] == "adjust stok opname"].copy()
    if r.empty:
        return None
    r["lk"] = r["kunci"].astype(str).str.split("|", n=1).str[1].fillna("")
    r = r[[dept_cocok(lk, dept) for lk in r["lk"]]]
    if r.empty:
        return None
    t = r.sort_values(["tgl", "waktu"]).iloc[-1]["tgl"]
    r = r[r["tgl"] == t]
    w = r["waktu"].max()
    x = r[r["waktu"].str[:16] == w[:16]]
    return {"tgl": t, "waktu": w, "oleh": x.iloc[0]["oleh"], "lokasi": list(x["lk"])}


def adjust_cek(dept):
    """Cek apakah hasil ADJUST terakhir sudah jadi stok sistem. -> (info, DataFrame[label, aktual, sistem, ok], belum_adjust[lokasi]) atau (None, None, [])."""
    info = adjust_terakhir(dept)
    if not info:
        return None, None, []
    tgl = info["tgl"]
    sal, _ = saldo(tgl)
    akt = defaultdict(int)
    sis = defaultdict(int)
    for lk in info["lokasi"]:
        for lb, (a, _sx) in opname_baris(tgl, lk).items():
            akt[lb] += a
        for (l2, lb), nn in sal.items():
            if l2 == lk:
                sis[lb] += nn
    baris = [{"label": lb, "aktual": akt.get(lb, 0), "sistem": sis.get(lb, 0), "ok": akt.get(lb, 0) == sis.get(lb, 0)}
             for lb in urut_label(set(akt) | {k for k, v in sis.items() if v})]
    belum = [lk for lk, sdh in opname_status(tgl).items() if dept_cocok(lk, dept) and not sdh]
    return info, pd.DataFrame(baris, columns=["label", "aktual", "sistem", "ok"]), belum


def opname_tanggal():
    """Tanggal-tanggal opname yang ada (terbaru dulu)."""
    d = data.baca("label_hitung")
    return sorted(set(d["tgl"]), reverse=True) if len(d) else []


# ---------------------------------------------------------------- hitung saldo
_PEM_MEMO = {}


def _pemakaian(sampai):
    """Pcs bagus SAP harian (memo 20 detik per tanggal + versi data: dipakai ulang oleh tiap pembentukan ledger)."""
    import time
    k = (sampai, data.versi())
    t = _PEM_MEMO.get(k)
    if t and time.time() - t[0] < 20:
        return t[1]
    d = _pemakaian_hitung(sampai)
    if len(_PEM_MEMO) > 8:
        _PEM_MEMO.clear()
    _PEM_MEMO[k] = (time.time(), d)
    return d


def _pemakaian_hitung(sampai):
    """Pcs bagus SAP harian: DataFrame[tgl, prn, label, bagus, nama] (mulai MULAI s/d sampai)."""
    out = []
    for b in pd.period_range(MULAI[:7], sampai[:7], freq="M"):
        t = laporan.tabel(str(b), op100=True)
        if t.empty:
            continue
        t = t[(t["tgl"] >= MULAI) & (t["tgl"] <= sampai)]
        if t.empty:
            continue
        t = t.copy()
        sp = laporan.sore_peta(str(b))
        kk = [(p_, t_, (i_ or l_)) for p_, t_, l_, i_ in zip(t["prn"], t["tgl"], t["label"], t["induk"])]
        t["bagus_c"] = [sp.get(k_, (0, 0))[0] for k_ in kk]
        t["proses_c"] = [sp.get(k_, (0, 0))[1] for k_ in kk]
        out.append(t[["tgl", "prn", "label", "bagus", "nama", "proses", "bagus_c", "proses_c"]])
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame(columns=["tgl", "prn", "label", "bagus", "nama", "proses", "bagus_c", "proses_c"])


def _peta_meja():
    """(prn, tgl) -> lokasi meja tempat operator bekerja hari itu."""
    peta = {}
    a = data.baca("label_afkir")
    if len(a):
        for r in a.sort_values(["tgl", "waktu"]).itertuples():
            peta[(r.prn, r.tgl)] = lok(r.pabrik, str(r.meja))
    ev = []  # alamat eksplisit: label diterima di meja, atau operator pindah meja (yang terakhir menang)
    m = data.baca("label_meja")
    if len(m):
        ev += [(r.tgl, r.waktu, r.prn, lok(r.pabrik, str(r.meja))) for r in m.itertuples()]
    p = data.baca("label_pindahmeja")
    if len(p):
        ev += [(r.tgl, r.waktu, r.prn, lok(r.ke_pabrik, str(r.ke_meja))) for r in p.itertuples()]
    for tgl, _w, prn, lokasi in sorted(ev, key=lambda e: (e[0], e[1])):
        peta[(prn, tgl)] = lokasi
    return peta


def _meja_operator(peta, idx, prn, tgl, mundur=14):
    """Meja operator pada tgl: alamat eksplisit hari itu; bila tidak ada, alamat terakhirnya (maks `mundur` hari ke belakang) — sama dengan PIC meja.
    Dengan begitu pemakaian SAP operator yang hari itu tidak input apa pun tetap memotong stok mejanya."""
    lk = peta.get((prn, tgl))
    if lk:
        return lk
    batas = (date.fromisoformat(tgl) - timedelta(days=mundur)).isoformat()
    for t, lk in reversed(idx.get(prn, [])):
        if t < tgl:
            return lk if t >= batas else None
    return None


def _peta_meja_label():
    """(prn, tgl, label) -> lokasi: meja tempat operator MENERIMA label itu hari itu (yang terakhir menang).
    Operator yang menerima beberapa type di meja berbeda dalam sehari: pemakaian tiap type harus memotong meja type itu, bukan meja terakhir yang ia input."""
    out = {}
    m = data.baca("label_meja")
    if len(m):
        for r in m.sort_values("waktu").itertuples():
            out[(str(r.prn), r.tgl, r.label)] = lok(r.pabrik, str(r.meja))
    return out


def _idx_meja(peta):
    idx = defaultdict(list)
    for (prn, t), lk in peta.items():
        idx[prn].append((t, lk))
    for v in idx.values():
        v.sort()
    return idx


def _ledger(sampai, abaikan=None):
    """Daftar kejadian stok terurut (tgl, urutan, jenis, lokasi, label, nilai) dan pemakaian SAP yang belum terpetakan ke meja."""
    data.muat(["label_terima", "label_distribusi", "label_meja", "label_pindah", "label_kosong", "label_hitung", "label_afkir", "label_pindahmeja", "label_pakaimeja", "label_bagimeja",
               "karyawan", "alias"] + [f"hasil_{b}" for b in pd.period_range(MULAI[:7], sampai[:7], freq="M")])
    ev = []  # (tgl, urutan, jenis, lokasi, label, nilai)
    wkt = defaultdict(list)  # (tgl, lokasi, label) -> [(jam, +/-n)] label masuk/keluar meja dengan jamnya (untuk menghitung stok saat operator pindah meja)
    sore_ = set()  # (prn, tgl) karyawan shift C: label yang masuk / pindah di hari itu terjadi SETELAH hasil hitung aktual (stok akhir shift B)
    for b_ in pd.period_range(MULAI[:7], sampai[:7], freq="M"):
        sore_ |= laporan.shift_sore(str(b_))
    o1 = lambda prn, tgl: SORE if (str(prn), tgl) in sore_ else 1
    adj_ = {}  # tgl -> {lokasi yang di-ADJUST}: type yang tidak dihitung di lokasi itu otomatis jadi 0
    for r in data.baca("label_terima").itertuples():
        ev.append((r.tgl, 1, "tambah", foreman_dept(getattr(r, "dept", "") or "QC"), r.label, _int(r.jumlah), ("TERIMA", r.oleh, ((str(getattr(r, "sumber", "") or "Packing") + ((" · " + str(r.catatan)) if str(getattr(r, "catatan", "") or "") else "")) if str(getattr(r, "sumber", "") or "") else "label diterima dari packing"), _jm(r.waktu))))
    for r in data.baca("label_distribusi").itertuples():
        n = _int(r.jumlah)
        ev.append((r.tgl, 1, "tambah", foreman_dept(r.dari), r.label, -n, ("DISTR_KELUAR", r.oleh, f"distribusi ke {r.ke}", _jm(r.waktu))))
        ev.append((r.tgl, 1, "tambah", foreman_dept(r.ke), r.label, n, ("DISTR_MASUK", r.oleh, f"distribusi dari {r.dari}", _jm(r.waktu))))
    for r in data.baca("label_meja").itertuples():
        n = _int(r.jumlah)
        u = o1(r.prn, r.tgl)
        ev.append((r.tgl, u, "tambah", foreman_dept(dept_pabrik(r.pabrik)), r.label, -n, ("KIRIM_MEJA", r.oleh, f"keluar ke {lok_nama(lok(r.pabrik, str(r.meja)))} ({r.nama})", _jm(r.waktu))))
        ev.append((r.tgl, u, "tambah", lok(r.pabrik, str(r.meja)), r.label, n, ("TERIMA_MEJA", r.nama or r.oleh, "label diterima di meja", _jm(r.waktu))))
        wkt[(r.tgl, lok(r.pabrik, str(r.meja)), r.label)].append((str(r.waktu)[-8:], n))
    for r in data.baca("label_pindah").itertuples():
        n = _int(r.jumlah)
        ke = foreman_dept(dept_pabrik(r.dari_pabrik)) if not r.ke_pabrik else lok(r.ke_pabrik, str(r.ke_meja))
        u = o1(getattr(r, "prn", ""), r.tgl)
        ev.append((r.tgl, u, "tambah", lok(r.dari_pabrik, str(r.dari_meja)), r.label, -n, ("PINDAH_KELUAR", r.oleh, f"dipindah ke {lok_nama(ke)}", _jm(r.waktu))))
        ev.append((r.tgl, u, "tambah", ke, r.label, n, ("PINDAH_MASUK", r.oleh, f"dipindah dari {lok_nama(lok(r.dari_pabrik, str(r.dari_meja)))}", _jm(r.waktu))))
        wkt[(r.tgl, lok(r.dari_pabrik, str(r.dari_meja)), r.label)].append((str(r.waktu)[-8:], -n))
        wkt[(r.tgl, ke, r.label)].append((str(r.waktu)[-8:], n))
    for r in data.baca("label_kosong").itertuples():
        ev.append((r.tgl, 0, "reset", r.pabrik, "", 0, ("RESET", getattr(r, "oleh", ""), "meja dikosongkan")))
    h = data.baca("label_hitung")
    if len(h):
        h = h[h["adjust"] == "ya"].copy()
        if "lokasi" not in h.columns:
            h["lokasi"] = ""
        for r in h.sort_values(["tgl", "waktu"]).itertuples():
            lk_ = r.lokasi or FOREMAN
            adj_.setdefault(r.tgl, set()).add(lk_)
            if r.label != KOSONG:
                ev.append((r.tgl, 3, "set", lk_, r.label, _int(r.aktual), ("SET", r.oleh, "hasil hitung aktual (ADJUST)", _jm(r.waktu))))
    pem = _pemakaian(sampai)
    peta = _peta_meja()
    peta_lb = _peta_meja_label()
    idx = _idx_meja(peta)
    # afkir: dibebankan ke meja tempat afkir itu diinput (setiap baris input foreman punya pabrik dan meja sendiri)
    a = data.baca("label_afkir")
    if len(a):
        for r in a.itertuples():
            n = sum(_int(getattr(r, j)) for j in laporan.JENIS)
            tg = r.tgl
            if n and MULAI <= tg <= sampai:
                ev.append((tg, SORE if str(getattr(r, "shift", "")) == "Sore" else 2, "tambah", lok(r.pabrik, str(r.meja)), r.type, -n, ("AFKIR", r.nama, f"label afkir (input {r.oleh})")))
    # Pindah meja: pemakaian di meja lama (hasil isian sisa fisik), koreksi bila sisa fisik > stok sistem, dan label yang dibawa
    pakai = defaultdict(int)  # (prn, tgl, label) -> pemakaian yang sudah dibebankan ke meja lama
    for r in data.baca("label_pindahmeja").itertuples():
        if not r.label:
            continue
        dari = lok(r.dari_pabrik, str(r.dari_meja))
        ke = lok(r.ke_pabrik, str(r.ke_meja))
        u2 = SORE if (str(r.prn), r.tgl) in sore_ else 2
        used, bawa, kor = _int(r.bagus), _int(getattr(r, "bawa", 0)), _int(getattr(r, "koreksi", 0))
        if used:
            ev.append((r.tgl, u2, "tambah", dari, r.label, -used, ("PM_PAKAI", r.nama, "pcs bagus di meja lama (pindah meja)", str(r.prn))))
            pakai[(r.prn, r.tgl, r.label)] += used
        # koreksi dihitung ULANG di _selesaikan_pm (stok sistem saat itu bisa sudah berubah sejak operator mengisi); di sini hanya penanda dengan sisa fisik & jam
        ev.append((r.tgl, u2, "tambah", dari, r.label, 0, ("PM_KOREKSI", r.nama, "koreksi sisa fisik saat pindah meja", str(r.prn), _int(getattr(r, "sisa", 0)), str(r.waktu)[-8:])))
        if bawa:
            wkt[(r.tgl, dari, r.label)].append((str(r.waktu)[-8:], -bawa))
            wkt[(r.tgl, ke, r.label)].append((str(r.waktu)[-8:], bawa))
            ev.append((r.tgl, u2, "tambah", dari, r.label, -bawa, ("PM_KELUAR", r.nama, f"dibawa ke {lok_nama(ke)}", _jm(r.waktu))))
            ev.append((r.tgl, u2, "tambah", ke, r.label, bawa, ("PM_MASUK", r.nama, f"dibawa dari {lok_nama(dari)}", _jm(r.waktu))))
    # Pemakaian SAP (pcs bagus + afkir proses) per (operator, hari, type): meja ditentukan berurutan —
    # 1) keputusan foreman/admin (label_pakaimeja), 2) alamat operator hari itu (input label / pindah meja), 3) otomatis lewat stok meja (_tentukan_meja).
    putus = {}  # (prn, tgl, label) -> [(lokasi, jumlah pcs bagus | None = semua)]
    _bagi_k = set()
    pk = data.baca("label_pakaimeja")
    if len(pk):
        for r in pk.sort_values("waktu").itertuples():
            n_ = _int(getattr(r, "jumlah", 0))
            putus.setdefault((str(r.prn), r.tgl, r.label), []).append((lok(r.pabrik, str(r.meja)), n_ if n_ > 0 else None))
    bm_ = data.baca("label_bagimeja")  # pembagian karyawan: satu type dipakai di beberapa meja (jumlah pcs bagus; baris terakhir = sisa)
    if len(bm_):
        for r in bm_.assign(_no=pd.to_numeric(bm_["no"], errors="coerce").fillna(0)).sort_values(["tgl", "prn", "label", "_no"]).itertuples():
            k_ = (str(r.prn), r.tgl, r.label)
            if k_ in putus and k_ not in _bagi_k:
                continue  # keputusan foreman lebih tinggi
            _bagi_k.add(k_)
            n_ = _int(r.jumlah)
            putus.setdefault(k_, []).append((lok(r.pabrik, str(r.meja)), n_ if n_ > 0 else None))
    pm_ = data.baca("label_periksameja")  # isian karyawan (di bawah keputusan foreman, di atas alamat input label)
    if len(pm_):
        for r in pm_.sort_values("waktu").itertuples():
            k_ = (str(r.prn), r.tgl, r.label)
            if k_ not in putus:
                putus[k_] = [(lok(r.pabrik, str(r.meja)), None)]
    if putus:
        bg_pem = {(str(r.prn), r.tgl, r.label): _int(r.bagus) for r in pem.itertuples()}
        for (p_, t_, l_), dec in list(putus.items()):  # pasangan label (SNI, CE7) ikut dipotong dari meja yang sama dengan label induknya
            for q_ in laporan.pasangan(l_)[1:]:
                for lk_, n_ in dec:
                    putus.setdefault(("~" + p_, t_, q_), []).append((lk_, n_ if n_ is not None else bg_pem.get((p_, t_, l_), 0)))
        for (p_, t_, l_), dec in [(k_, v_) for k_, v_ in putus.items() if k_[0].startswith("~")]:
            del putus[(p_, t_, l_)]
            gab = {}
            for lk_, n_ in dec:
                gab[lk_] = gab.get(lk_, 0) + n_
            lama_ = putus.get((p_[1:], t_, l_), [])
            putus[(p_[1:], t_, l_)] = lama_ + [(lk_, n_) for lk_, n_ in gab.items()]
    sudah_input = {(r.prn, r.tgl, r.type) for r in a.itertuples()} if len(a) else set()
    antri = {}
    for r in pem.itertuples():
        if abaikan == (r.prn, r.tgl):
            continue
        pr = _int(getattr(r, "proses", 0)) if (r.prn, r.tgl, r.label) not in sudah_input else 0
        bagus = _int(r.bagus) - pakai.get((r.prn, r.tgl, r.label), 0)
        if pr <= 0 and bagus <= 0:
            continue
        pr, bagus = max(pr, 0), max(bagus, 0)
        bc, pc = min(bagus, _int(getattr(r, "bagus_c", 0))), min(pr, _int(getattr(r, "proses_c", 0)))
        dec = putus.get((str(r.prn), r.tgl, r.label))
        if dec:  # keputusan foreman / admin: boleh dipecah ke beberapa meja (jumlah pcs bagus per meja)
            sisa_b, parts = bagus, []
            for lk_, n_ in dec:
                ambil = sisa_b if n_ is None else min(n_, sisa_b)
                if ambil > 0:
                    parts.append([lk_, ambil, 0])
                    sisa_b -= ambil
            sisa_c = bc
            for pt in reversed(parts):  # pemakaian sore dialokasikan ke meja paling akhir dulu
                pt[2] = min(pt[1], sisa_c)
                sisa_c -= pt[2]
            bagian = [(pt[0], True, pt[1], pt[2], pr if i == 0 else 0, pc if i == 0 else 0) for i, pt in enumerate(parts)]
            if sisa_b > 0 or not parts:
                bagian.append((None, False, sisa_b, max(sisa_c, 0) if parts else bc, 0 if parts else pr, 0 if parts else pc))
        else:
            bagian = [(None, False, bagus, bc, pr, pc)]
        for lk, tetap, bagus_, bc_, pr_, pc_ in bagian:
            lk = lk or peta_lb.get((str(r.prn), r.tgl, r.label)) or peta.get((r.prn, r.tgl))
            if lk and not tetap:
                for urut, prx, bgx in ((2, pr_ - pc_, bagus_ - bc_), (SORE, pc_, bc_)):
                    if prx:
                        ev.append((r.tgl, urut, "tambah", lk, r.label, -prx, ("AFKIR", r.nama, "afkir proses dari SAP (belum ada input afkir foreman)", r.prn)))
                    if bgx:
                        ev.append((r.tgl, urut, "tambah", lk, r.label, -int(bgx), ("SAP", r.nama, "pcs bagus SAP", r.prn)))
                continue
            k = (r.prn, r.tgl, r.label, lk if tetap else None)
            q = antri.setdefault(k, {"tgl": r.tgl, "prn": r.prn, "nama": r.nama, "label": r.label, "bagus": 0, "proses": 0, "bagus_c": 0, "proses_c": 0, "tetap": lk if tetap else None})
            q["bagus"] += bagus_
            q["proses"] += pr_
            q["bagus_c"] += bc_
            q["proses_c"] += pc_
    ev = [e for e in ev if e[0] >= MULAI]  # catatan uji sebelum tanggal mulai tidak ikut dihitung
    ev, tanpa, auto = _tentukan_meja(ev, list(antri.values()), idx, adj_)
    ev, tanpa, auto = _pasangan_ikut_induk(ev, tanpa, auto)
    tanpa = pd.DataFrame(tanpa, columns=["tgl", "prn", "nama", "label", "n"])
    tanpa.attrs["auto"] = auto
    ev.sort(key=lambda e: (e[0], e[1]))
    ev = _selesaikan_pm(ev, wkt)
    ev = _sapu_sk(ev)
    return ev, tanpa


def _pasangan_ikut_induk(ev, tanpa, auto):
    """Label pasangan (SNI untuk type CW, CE7 untuk label warna) dipakai bersama label induknya, jadi harus dipotong dari MEJA YANG SAMA dengan induknya.
    Tanpa ini SNI mencari mejanya sendiri lewat stok dan bisa jatuh ke meja lain (atau 'tanpa meja') padahal CW-nya jelas di meja ini.
    Per (hari, operator, jenis kejadian, urutan): pcs pasangan dibagi mengikuti sebaran pcs induk per meja."""
    from core import laporan
    hitung = lambda e: e[2] == "tambah" and e[6:] and len(e[6]) > 3 and e[6][0] in ("SAP", "PM_PAKAI") or (
        e[2] == "tambah" and e[6:] and len(e[6]) > 3 and e[6][0] == "AFKIR" and str(e[6][2]).startswith("afkir proses dari SAP"))
    PAIR = (label.SNI, "CE7")
    ind = defaultdict(lambda: defaultdict(int))  # (tgl,prn,pair,urut,kat) -> lokasi -> pcs induk
    adapair = defaultdict(list)
    for i, e in enumerate(ev):
        if not hitung(e) or e[5] >= 0:
            continue
        lb, tp, pr = e[4], e[0], str(e[6][3])
        if lb in PAIR:
            adapair[(tp, pr, lb)].append(i)
            continue
        for pl in laporan.pasangan(lb)[1:]:
            ind[(tp, pr, pl, e[1], "SAP" if e[6][0] == "PM_PAKAI" else e[6][0])][e[3]] += -e[5]
    ganti, baru = set(), []
    for (tp, pr, pl), idxs in adapair.items():
        grup = defaultdict(list)
        for i in idxs:
            grup[(ev[i][1], "SAP" if ev[i][6][0] == "PM_PAKAI" else ev[i][6][0])].append(i)
        for (urut, kat), ii in grup.items():
            dist = ind.get((tp, pr, pl, urut, kat))
            tot = sum(-ev[i][5] for i in ii)
            sd = sum(dist.values()) if dist else 0
            if not sd or not tot or sd != tot:
                continue  # hanya bila pasangan MURNI hasil induknya (SNI = jumlah type CW). CE7 yang juga label sendiri (warna putih) bercampur: jangan disentuh
            ganti.update(ii)
            contoh = ev[ii[0]]
            sisa, lks = tot, sorted(dist, key=lambda l_: -dist[l_])
            for j, l_ in enumerate(lks):
                v = sisa if j == len(lks) - 1 else int(round(tot * dist[l_] / sd))
                v = min(v, sisa)
                sisa -= v
                if v:
                    baru.append((tp, urut, "tambah", l_, pl, -v, contoh[6]))
    if not ganti:
        return ev, tanpa, auto
    dipetakan = {(e[0], str(e[6][3]), e[4]) for e in baru}
    ev = [e for i, e in enumerate(ev) if i not in ganti] + baru
    tanpa = [t_ for t_ in tanpa if (t_["tgl"], str(t_["prn"]), t_["label"]) not in dipetakan]
    auto = [a_ for a_ in auto if (a_["tgl"], str(a_["prn"]), a_["label"]) not in dipetakan or a_["status"] == "putus"]
    return ev, tanpa, auto


def _selesaikan_pm(ev, wkt):
    """Koreksi pindah meja = sisa fisik yang diisi operator - (stok meja itu saat ia pindah + pergerakannya sendiri di meja itu).
    Stok saat pindah = saldo awal hari + label masuk/keluar yang jamnya <= jam pindah (label yang datang SESUDAH operator pergi tidak dihitung).
    Dihitung ulang tiap kali, jadi koreksi/stok yang diubah foreman setelah operator mengisi tetap konsisten. Bisa plus (fisik lebih banyak) atau minus."""
    if not any(e[2] == "tambah" and e[6:] and e[6][0] == "PM_KOREKSI" and e[5] == 0 and len(e[6]) >= 6 for e in ev):
        return ev
    sendiri = defaultdict(int)  # (tgl, lokasi, label, prn) -> pemakaian operator itu di meja tsb (SAP + pcs bagus pindah meja)
    for e in ev:
        if e[2] == "tambah" and e[6:] and e[6][0] in ("SAP", "PM_PAKAI") and len(e[6]) > 3:
            sendiri[(e[0], e[3], e[4], str(e[6][3]))] += e[5]
    sal, sal0, tgl_, out = defaultdict(int), {}, None, []
    for e in ev:
        if e[0] != tgl_:
            tgl_, sal0 = e[0], dict(sal)
        if e[2] == "tambah" and e[6:] and e[6][0] == "PM_KOREKSI" and e[5] == 0 and len(e[6]) >= 6:
            _tg, o, _j, lk, lb, _v, k = e[:7]
            _kat, nm, info, prn, sisa, jam = k[:6]
            pre = sal0.get((lk, lb), 0) + sum(n for w, n in wkt.get((_tg, lk, lb), []) if w <= jam)
            kor = int(sisa - pre - sendiri.get((_tg, lk, lb, prn), 0))
            if kor:
                e = (_tg, o, "tambah", lk, lb, kor, ("PM_KOREKSI", nm, info, _jm(jam)))
            else:
                continue
        out.append(e)
        _terap(sal, e[2], e[3], e[4], e[5])
    return out


SORE = 3.5  # urutan kejadian shift sore: SETELAH hasil hitung aktual (ADJUST = stok akhir shift B / pagi)


def _terakhir(idx, prn, tgl):
    """Meja terakhir operator sebelum tgl (tanpa batas hari)."""
    for t, lk in reversed(idx.get(prn, [])):
        if t < tgl:
            return lk
    return None


def _tentukan_meja(ev, antri, idx, adj_=None):
    """Tentukan meja untuk pemakaian SAP yang operatornya tidak punya alamat hari itu, lewat stok meja (sambil menelusuri saldo hari demi hari).
    Urutan pilihan: meja terakhir operator bila stok type itu cukup; satu-satunya meja yang cukup; (butuh dicek foreman:) beberapa meja cukup -> stok terbanyak;
    tidak ada yang cukup -> meja terakhir operator / stok terbanyak. Tanpa stok dan tanpa meja terakhir -> 'tanpa meja'.
    Return (ev baru, tanpa meja, auto) ; auto = [dict(id,tgl,prn,nama,label,n,lokasi,status,perlu,kurang,alasan,kandidat)]."""
    per_hari = defaultdict(list)
    for q in antri:
        per_hari[q["tgl"]].append(q)
    ev = sorted(ev, key=lambda e: (e[0], e[1]))
    sal, out, auto, tanpa = defaultdict(int), [], [], []
    i, n = 0, len(ev)
    for tgl in sorted({e[0] for e in ev} | set(per_hari)):
        hari = []
        while i < n and ev[i][0] == tgl:
            hari.append(ev[i])
            i += 1
        for e in hari:
            if e[1] <= 2:
                _terap(sal, e[2], e[3], e[4], e[5])
        sore_, auto_hari = [], []
        for q in sorted(per_hari.get(tgl, []), key=lambda q: (str(q["prn"]), q["label"])):
            lb, tot = q["label"], q["bagus"] + q["proses"]
            terakhir = _terakhir(idx, q["prn"], tgl)
            kand = {l_: v for (l_, b_), v in sal.items() if b_ == lb and v > 0 and not adalah_foreman(l_) and dept_lokasi(l_) == "QC"}
            perlu, alasan, lk = False, "", q["tetap"]
            if lk:
                pass
            elif terakhir and dept_lokasi(terakhir) == "SK":
                lk = terakhir
            else:
                cukup = {l_: v for l_, v in kand.items() if v >= tot}
                if terakhir in cukup:
                    lk = terakhir
                elif len(cukup) == 1:
                    lk = next(iter(cukup))
                elif cukup:
                    lk, perlu, alasan = max(cukup, key=cukup.get), True, "Beberapa meja punya stok type ini; sistem memilih yang stoknya terbanyak."
                elif kand:
                    lk = terakhir if terakhir in kand else max(kand, key=kand.get)
                    perlu, alasan = True, "Stok type ini di meja mana pun tidak mencukupi pemakaian."
                elif terakhir:
                    lk, perlu, alasan = terakhir, True, "Tidak ada meja yang punya stok type ini; dipakai meja terakhir operator."
            if not lk:
                tanpa.append({"tgl": tgl, "prn": q["prn"], "nama": q["nama"], "label": lb, "n": int(tot)})
                continue
            nm_, pn_ = q["nama"], q["prn"]
            for urut, pr_, bg_ in ((2, q["proses"] - q["proses_c"], q["bagus"] - q["bagus_c"]), (SORE, q["proses_c"], q["bagus_c"])):
                for v_, kt_ in ((pr_, ("AFKIR", nm_, "afkir proses dari SAP (belum ada input afkir foreman)", pn_)), (int(bg_), ("SAP", nm_, "pcs bagus SAP", pn_))):
                    if v_:
                        e_ = (tgl, urut, "tambah", lk, lb, -v_, kt_)
                        out.append(e_)
                        if urut == 2:
                            _terap(sal, "tambah", lk, lb, -v_)
                        else:
                            sore_.append(e_)
            auto.append({"id": f"{tgl}|{q['prn']}|{lb}" + (f"|{q['tetap']}" if q["tetap"] else ""), "tgl": tgl, "prn": q["prn"], "nama": q["nama"], "label": lb, "n": int(tot), "lokasi": lk,
                         "status": "putus" if q["tetap"] else "otomatis", "perlu": perlu and not q["tetap"], "kurang": False,
                         "sisa": 0, "alasan": alasan,
                         "kandidat": sorted(((l_, int(v)) for l_, v in kand.items()), key=lambda x: -x[1])})
            auto_hari.append(auto[-1])
        for e in hari:
            if 3 <= e[1] < SORE:
                _terap(sal, e[2], e[3], e[4], e[5])
        ada_ = {(e[3], e[4]) for e in hari if e[2] == "set" and e[1] == 3}
        for lk_ in (adj_ or {}).get(tgl, ()):  # lokasi di-ADJUST: type yang tidak dihitung = 0
            for (l2, b2), v2 in list(sal.items()):
                if l2 == lk_ and v2 and (l2, b2) not in ada_:
                    _terap(sal, "set", l2, b2, 0)
                    hari.append((tgl, 3, "set", l2, b2, 0, ("SET", "sistem", "tidak dihitung saat opname = 0")))
        for e in hari:
            if e[1] >= SORE:
                _terap(sal, e[2], e[3], e[4], e[5])
        for e in sore_:  # pemakaian sore dari SAP: setelah hasil hitung aktual (stok akhir shift B)
            _terap(sal, e[2], e[3], e[4], e[5])
        for x in auto_hari:  # saldo akhir hari (sudah memuat hasil hitung aktual) -> peringatan stok kurang
            x["sisa"] = int(sal.get((x["lokasi"], x["label"]), 0))
            x["kurang"] = x["sisa"] < 0 and dept_lokasi(x["lokasi"]) == "QC"
        hari.sort(key=lambda e: e[1])
        out += hari
    return out, tanpa, auto


def pakai_auto(sampai=None):
    """Semua pemakaian SAP yang mejanya ditentukan sistem / diputuskan foreman (bukan dari alamat input operator), terbaru dulu."""
    _ev, t = _ledger_c(sampai or hari_ini())
    return sorted(t.attrs.get("auto", []), key=lambda a: (a["tgl"], a["nama"]), reverse=True)


def pakai_buka(sampai=None):
    """Yang perlu ditinjau foreman (lonceng NOTIFIKASI STOK): SEMUA pemakaian SAP karyawan yang hari itu tidak punya alamat meja (tidak input label / afkir / pindah meja,
    tidak mengisi meja sendiri) — mejanya hanya tebakan sistem sampai foreman menentukan — dan keputusan foreman yang stok mejanya tidak cukup (kurang)."""
    return [a for a in pakai_auto(sampai) if a["status"] == "otomatis" or a["perlu"] or (a["status"] == "putus" and a["kurang"])]


_KOL_PAKAI = ["tgl", "prn", "label", "pabrik", "meja", "jumlah", "oleh", "waktu"]


def pakai_bagi(tgl, prn, label_, segmen, oleh):
    """Foreman / admin menetapkan meja pemakaian SAP untuk (operator, hari, type). segmen = [(lokasi, jumlah pcs bagus | None = semua)];
    beberapa segmen = operator pindah meja dengan type yang sama (pecahan). Keputusan lama untuk (operator, hari, type) diganti. Return galat (str) atau None."""
    seg = {}
    for lokasi, n in segmen:
        if not lokasi or "|" not in lokasi:
            return "Pilih meja untuk setiap baris."
        if n is not None and _int(n) <= 0:
            return "Jumlah tiap meja harus lebih dari 0 (hapus barisnya bila tidak dipakai)."
        seg[lokasi] = None if (n is None or seg.get(lokasi, 0) is None) else seg.get(lokasi, 0) + _int(n)
    if not seg:
        return "Pilih meja."
    if len(seg) > 1 and any(v is None for v in seg.values()):
        return "Jumlah tiap meja wajib diisi bila memakai lebih dari satu meja."
    lama = data.baca("label_pakaimeja")
    kunci = ["tgl", "prn", "label", "pabrik", "meja"]
    hapus = lama[(lama["tgl"] == tgl) & (lama["prn"].astype(str) == str(prn)) & (lama["label"] == label_)][kunci] if len(lama) else None
    waktu = _waktu()
    baris = []
    for lokasi, n in seg.items():
        pabrik, meja = _lok_pisah(lokasi)
        baris.append({"tgl": tgl, "prn": str(prn), "label": label_, "pabrik": pabrik, "meja": str(meja), "jumlah": "" if n is None else str(n), "oleh": oleh, "waktu": waktu})
    data.upsert("label_pakaimeja", pd.DataFrame(baris, columns=_KOL_PAKAI), kunci, hapus=hapus)
    ket = " + ".join(f"{lok_nama(l_)}" + ("" if n is None else f" {n}") for l_, n in seg.items())
    catat_riwayat("tetapkan meja pemakaian SAP", f"{tgl}|{prn}|{label_}", "", ket, oleh, tgl)
    data.catat_update("STOK LABEL")
    _bersih()
    return None


def pakai_putus(tgl, prn, label_, lokasi, oleh):
    """Satu meja untuk seluruh pemakaian (operator, hari, type)."""
    return pakai_bagi(tgl, prn, label_, [(lokasi, None)], oleh)


def pakai_hapus(tgl, prn, label_, oleh):
    """Kembalikan ke otomatis: hapus keputusan meja untuk (operator, hari, type)."""
    lama = data.baca("label_pakaimeja")
    if lama.empty:
        return
    kunci = ["tgl", "prn", "label", "pabrik", "meja"]
    x = lama[(lama["tgl"] == tgl) & (lama["prn"].astype(str) == str(prn)) & (lama["label"] == label_)]
    if x.empty:
        return
    data.upsert("label_pakaimeja", pd.DataFrame(columns=list(lama.columns)), kunci, hapus=x[kunci])
    catat_riwayat("hapus keputusan meja pemakaian SAP", f"{tgl}|{prn}|{label_}", "", "otomatis", oleh, tgl)
    data.catat_update("STOK LABEL")
    _bersih()


MULAI_PERIKSA = os.environ.get("QC_MULAI_PERIKSA", "2026-12-01")  # sejak tanggal ini karyawan wajib mengisi meja pemeriksaan per type
HARI_PERIKSA = 7  # karyawan boleh mengisi / mengubah sampai sekian hari ke belakang (admin: bebas)


def periksa_meja(prn, tgl):
    """{label: (pabrik, meja)} isian karyawan untuk satu hari."""
    d = data.baca("label_periksameja")
    if d.empty:
        return {}
    d = d[(d["prn"].astype(str) == str(prn)) & (d["tgl"] == tgl)]
    return {r.label: (r.pabrik, str(r.meja)) for r in d.sort_values("waktu").itertuples()}


def meja_otomatis(prn, tgl):
    """{label: (pabrik, meja)} dari INPUT LABEL operator hari itu (yang terakhir menang); kunci "" = alamat hari itu bila ada, untuk label lain."""
    out = {}
    m = data.baca("label_meja")
    if len(m):
        m = m[(m["prn"].astype(str) == str(prn)) & (m["tgl"] == tgl)]
        for r in m.sort_values("waktu").itertuples():
            out[r.label] = (r.pabrik, str(r.meja))
            if r.label == "SNI" or r.label.startswith("SNI "):
                continue
            out[""] = (r.pabrik, str(r.meja))
    return out


def bagi_meja(prn, tgl):
    """{label: [(pabrik, meja, jumlah)]} pembagian pemakaian label oleh karyawan untuk satu hari (jumlah 0 = sisa)."""
    d = data.baca("label_bagimeja")
    if d.empty:
        return {}
    d = d[(d["prn"].astype(str) == str(prn)) & (d["tgl"] == tgl)]
    out = {}
    for r in d.assign(_no=pd.to_numeric(d["no"], errors="coerce").fillna(0)).sort_values(["label", "_no"]).itertuples():
        out.setdefault(r.label, []).append((r.pabrik, str(r.meja), _int(r.jumlah)))
    return out


def bagi_simpan(tgl, prn, label_, baris, total, oleh):
    """baris = [(pabrik, meja, jumlah)], jumlah baris terakhir diabaikan (= sisa). total = pcs bagus SAP type itu (untuk validasi). Return galat atau None."""
    baris = [(p, str(m), _int(n)) for p, m, n in baris]
    if len(baris) < 2:
        return "Pembagian minimal 2 baris. Untuk satu meja cukup klik kotak PABRIK/MEJA."
    for p, m, _n in baris:
        if not p or not m:
            return "Lengkapi pabrik dan meja di setiap baris."
    if len({(p, m) for p, m, _n in baris}) < len(baris):
        return "Ada meja yang dipilih dua kali."
    isi = sum(n for _p, _m, n in baris[:-1])
    if any(n <= 0 for _p, _m, n in baris[:-1]):
        return "Jumlah tiap baris (selain terakhir) harus lebih dari 0."
    if total and isi >= total:
        return f"Jumlah baris sebelum terakhir ({isi}) sudah menghabiskan pcs bagus ({total}); baris terakhir tidak kebagian."
    lama = bagi_meja(prn, tgl).get(label_, [])
    waktu = _waktu()
    rows = [{"tgl": tgl, "prn": str(prn), "label": label_, "no": i + 1, "pabrik": p, "meja": m, "jumlah": (n if i < len(baris) - 1 else 0), "oleh": oleh, "waktu": waktu}
            for i, (p, m, n) in enumerate(baris)]
    kol = ["tgl", "prn", "label", "no", "pabrik", "meja", "jumlah", "oleh", "waktu"]
    hapus = pd.DataFrame([{"tgl": tgl, "prn": str(prn), "label": label_, "no": i + 1} for i in range(len(lama)) if i >= len(baris)], columns=["tgl", "prn", "label", "no"])
    data.upsert("label_bagimeja", pd.DataFrame(rows, columns=kol), ["tgl", "prn", "label", "no"], hapus=hapus if len(hapus) else None)
    catat_riwayat("bagi meja pemakaian label", f"{tgl}|{prn}|{label_}", "; ".join(f"{lok(p, m)}:{n}" for p, m, n in lama) or "-",
                  "; ".join(f"{lok(p, m)}:{n or 'sisa'}" for p, m, n in rows_ket(rows)), oleh, tgl)
    data.catat_update("STOK LABEL")
    _bersih()
    return None


def rows_ket(rows):
    return [(r["pabrik"], r["meja"], r["jumlah"]) for r in rows]


def bagi_hapus(tgl, prn, label_, oleh):
    lama = bagi_meja(prn, tgl).get(label_, [])
    if not lama:
        return
    hapus = pd.DataFrame([{"tgl": tgl, "prn": str(prn), "label": label_, "no": i + 1} for i in range(len(lama))])
    data.upsert("label_bagimeja", pd.DataFrame(columns=["tgl", "prn", "label", "no", "pabrik", "meja", "jumlah", "oleh", "waktu"]), ["tgl", "prn", "label", "no"], hapus=hapus)
    catat_riwayat("hapus bagi meja", f"{tgl}|{prn}|{label_}", "; ".join(f"{lok(p, m)}:{n}" for p, m, n in lama), "dihapus", oleh, tgl)
    data.catat_update("STOK LABEL")
    _bersih()


def periksa_simpan(tgl, prn, isi, oleh):
    """isi = {label: (pabrik, meja)}. Menggantikan isian sebelumnya untuk label yang sama. Perubahan tercatat di riwayat."""
    if not isi:
        return "Tidak ada yang disimpan."
    for lb, (pb, mj) in isi.items():
        if not pb or not mj:
            return f"Lengkapi pabrik dan meja untuk {lb}."
    lama = periksa_meja(prn, tgl)
    waktu = _waktu()
    baris = [{"tgl": tgl, "prn": str(prn), "label": lb, "pabrik": pb, "meja": str(mj), "oleh": oleh, "waktu": waktu} for lb, (pb, mj) in isi.items()]
    data.upsert("label_periksameja", pd.DataFrame(baris, columns=["tgl", "prn", "label", "pabrik", "meja", "oleh", "waktu"]), ["tgl", "prn", "label"])
    for lb, (pb, mj) in isi.items():
        if lama.get(lb) and lama[lb] != (pb, str(mj)):
            catat_riwayat("ubah meja pemeriksaan", f"{tgl}|{prn}|{lb}", lok(*lama[lb]), lok(pb, str(mj)), oleh, tgl)
    data.catat_update("STOK LABEL")
    _bersih()
    return None


def pakai_matriks(bulan):
    """Pcs bagus SAP (OP100) per karyawan x tanggal untuk satu bulan (mulai MULAI) + penanda sel: {(prn, tgl): 'perlu' | 'kurang' | 'putus'}.
    Return (DataFrame[prn, nama, bagian, tgl, bagus], penanda)."""
    b = laporan.pcs_bagus(bulan, True)
    if b.empty:
        return pd.DataFrame(columns=["prn", "nama", "bagian", "tgl", "bagus"]), {}
    b = b[b["tgl"] >= MULAI]
    g = b.groupby(["prn", "nama", "bagian", "tgl"], as_index=False)["bagus"].sum()
    g["prn"] = g["prn"].astype(str)
    g["bagus"] = g["bagus"].astype(int)
    pen = {}
    urut = {"perlu": 3, "kurang": 2, "putus": 1}
    for a in pakai_auto():
        s_ = "perlu" if (a["perlu"] or a["status"] == "otomatis") else ("kurang" if a["status"] == "putus" and a["kurang"] else ("putus" if a["status"] == "putus" else ""))
        k = (str(a["prn"]), a["tgl"])
        if s_ and urut[s_] > urut.get(pen.get(k, ""), 0):
            pen[k] = s_
    if bulan + "-31" >= MULAI_PERIKSA:  # meja pemeriksaan wajib diisi karyawan: tandai hari yang belum
        pk_ = data.baca("label_periksameja")
        ada = {(str(r.prn), r.tgl, r.label) for r in pk_.itertuples()} if len(pk_) else set()
        bm__ = data.baca("label_bagimeja")
        ada |= {(str(r.prn), r.tgl, r.label) for r in bm__.itertuples()} if len(bm__) else set()
        pt_ = _peta_meja()  # operator sudah menginput label / alamat di hari itu: meja terisi otomatis
        for r in b[b["tgl"] >= MULAI_PERIKSA].itertuples():
            k = (str(r.prn), r.tgl)
            if (str(r.prn), r.tgl, r.label) not in ada and not pen.get(k) and (str(r.prn), r.tgl) not in pt_:
                pen[k] = "belum"
    return g, pen


def pindahmeja_set(bulan):
    """{(prn, tgl)} karyawan yang mencatat Pindah Meja sendiri (ada pemakaian / label dibawa) pada bulan itu."""
    p = pindahmeja_daftar(None, None)
    if p.empty:
        return set()
    p = p[p["tgl"].astype(str).str[:7] == bulan]
    return {(str(r.prn), r.tgl) for r in p.itertuples() if _int(r.bagus) > 0 or _int(r.bawa) > 0 or _int(r.sisa) > 0}


def meja_lain_belum_pindah(prn, tgl, pabrik, meja):
    """Meja lain yang sudah dipakai karyawan itu pada hari yang sama (input label / afkir) tetapi belum dicatat lewat Pindah Meja: [lokasi]."""
    sekarang = lok(pabrik, str(meja))
    pakai = []
    for tb, kp, km in (("label_afkir", "pabrik", "meja"), ("label_meja", "pabrik", "meja")):
        d = data.baca(tb)
        if len(d):
            d = d[(d["prn"].astype(str) == str(prn)) & (d["tgl"] == tgl)]
            pakai += [lok(r[kp], str(r[km])) for r in d.to_dict("records") if r.get(kp) and r.get(km)]
    sudah = set()
    p = data.baca("label_pindahmeja")
    if len(p):
        p = p[(p["prn"].astype(str) == str(prn)) & (p["tgl"] == tgl)]
        sudah = {lok(r["dari_pabrik"], str(r["dari_meja"])) for r in p.to_dict("records")}
    return [l_ for l_ in dict.fromkeys(pakai) if l_ != sekarang and l_ not in sudah]


def pemakaian_meja(pabrik, meja, tgl, label_):
    """Siapa saja yang memotong stok `label_` di satu meja pada satu hari (pemakaian SAP / pindah meja / afkir), dari ledger yang sama dengan Check Label & laporan.
    Return list dict(prn, nama, kategori, pcs, shift, putus, bisa_atur): bisa_atur = pemakaian SAP (meja bisa dipindahkan); afkir input foreman hanya bisa diubah di input afkir."""
    lk = lok(pabrik, str(meja))
    ev, _t = _ledger_c(hari_ini())
    agg = {}
    for e in ev:
        if e[0] != tgl:
            continue
        if e[0] > tgl:
            break
        k_ = e[6]
        if e[3] != lk or e[4] != label_ or not k_ or k_[0] not in ("SAP", "PM_PAKAI", "AFKIR") or int(e[5]) >= 0:
            continue
        prn = str(k_[3]) if len(k_) > 3 and k_[3] not in (None, "") else ""
        nama = k_[1] if len(k_) > 1 else ""
        sh = "C" if e[1] >= SORE else "B"
        g = agg.setdefault((k_[0], prn, nama, sh), 0)
        agg[(k_[0], prn, nama, sh)] = g - int(e[5])
    pk = data.baca("label_pakaimeja")
    putus = set()
    if len(pk):
        x = pk[(pk["tgl"] == tgl) & (pk["label"] == label_)]
        putus = set(x["prn"].astype(str))
    out = []
    for (kat, prn, nama, sh), n in agg.items():
        out.append(dict(prn=prn, nama=nama, kategori=kat, pcs=n, shift=sh, putus=prn in putus, bisa_atur=kat in ("SAP", "PM_PAKAI") and bool(prn)))
    return sorted(out, key=lambda a: (a["shift"], a["nama"], a["kategori"]))


def pakai_keputusan(prn, tgl):
    """Keputusan foreman/admin (label_pakaimeja) untuk satu operator & hari: {label: [(lokasi, jumlah|None)]} — dipakai halaman utama supaya status operator sama dengan stok."""
    pk = data.baca("label_pakaimeja")
    out = {}
    if len(pk):
        for r in pk[(pk["tgl"] == tgl) & (pk["prn"].astype(str) == str(prn))].itertuples():
            out.setdefault(r.label, []).append((lok(r.pabrik, str(r.meja)), None if str(r.jumlah).strip() == "" else _int(r.jumlah)))
    return out


def pakai_pindah_sebagian(tgl, prn, label_, dari, ke, n, oleh):
    """Pindahkan n pcs pemakaian (operator, hari, type) dari meja `dari` ke meja `ke` (boleh sebagian). Return galat atau None."""
    a = next((x for x in pakai_rinci(prn, tgl) if x["label"] == label_), None)
    if not a:
        return "Pemakaian tidak ditemukan."
    seg = {}
    for l_, v in a["segmen"]:
        seg[l_] = seg.get(l_, 0) + v
    n = _int(n)
    if dari == ke:
        return "Meja tujuan sama dengan meja asal."
    if n <= 0 or n > seg.get(dari, 0):
        return f"Jumlah harus 1 sampai {seg.get(dari, 0)}."
    seg[dari] -= n
    seg[ke] = seg.get(ke, 0) + n
    daftar = [(l_, v) for l_, v in seg.items() if v > 0]
    g = pakai_bagi(tgl, prn, label_, daftar if len(daftar) > 1 else [(daftar[0][0], None)], oleh)
    if not g:
        catat_riwayat("pindah pemakaian dari meja", f"{tgl}|{prn}|{label_}", dari, ke, oleh, tgl)  # asal dicatat supaya muncul di daftar Kembalikan meja asal
    return g


def pakai_kunci(tgl, prn, label_, oleh):
    """Kunci pemakaian (operator, hari, type) di meja yang sekarang (tanpa memindahkan) supaya tidak bergeser lagi saat data berubah."""
    a = next((x for x in pakai_rinci(prn, tgl) if x["label"] == label_), None)
    if not a or not a["segmen"]:
        return "Pemakaian tidak ditemukan."
    seg = {}
    for l_, v in a["segmen"]:
        seg[l_] = seg.get(l_, 0) + v
    daftar = list(seg.items())
    return pakai_bagi(tgl, prn, label_, daftar if len(daftar) > 1 else [(daftar[0][0], None)], oleh)


def pakai_riwayat(pabrik, meja, tgl):
    """Keputusan foreman/admin (label_pakaimeja) hari itu yang menyangkut meja ini (sebagai asal maupun tujuan), per (operator, type):
    list dict(prn, nama, label, segmen[(lokasi, pcs)], oleh, waktu). Dipakai untuk daftar 'Kembalikan'."""
    pk = data.baca("label_pakaimeja")
    if pk.empty:
        return []
    x = pk[pk["tgl"] == tgl]
    lk = lok(pabrik, str(meja))
    nm = logic.peta_nama_prn()
    asal = set()
    rw = data.baca("label_riwayat")
    if len(rw):
        r_ = rw[(rw["jenis"] == "pindah pemakaian dari meja") & (rw["tgl"] == tgl) & (rw["sebelum"] == lk)]
        asal = {tuple(str(k_).split("|")[1:3]) for k_ in r_["kunci"]}
    out = []
    for (prn, lb), g in x.groupby([x["prn"].astype(str), "label"]):
        seg = [(lok(r.pabrik, str(r.meja)), None if str(r.jumlah).strip() == "" else _int(r.jumlah)) for r in g.itertuples()]
        if lk not in [l_ for l_, _n in seg] and (prn, lb) not in asal:
            continue
        out.append(dict(prn=prn, nama=nm.get(prn, prn), label=lb, segmen=seg, oleh=str(g["oleh"].iloc[0]), waktu=str(g["waktu"].max())))
    return sorted(out, key=lambda a: a["waktu"], reverse=True)


def pakai_rinci(prn, tgl):
    """Rincian pemakaian SAP (OP100) satu karyawan pada satu hari, per type label: [dict(label, tipe, warna, pabrik, forming, op, bagus, pm, segmen, sumber)].
    segmen = [(lokasi, pcs bagus)] meja yang sekarang dipotong (keputusan foreman, alamat input karyawan, atau otomatis sistem);
    pm = [(lokasi, pcs bagus)] yang sudah dicatat karyawan lewat Pindah Meja (tidak diubah di sini); bagus = total pcs bagus SAP type itu."""
    prn = str(prn)
    h = logic.hasil_bulan(tgl[:7])
    if h.empty or "prn" not in h.columns:
        return []
    h = h[(h["prn"].astype(str) == prn) & (h["tgl"] == tgl) & (h["op"].astype(str).str.strip() == "100")]
    if h.empty:
        return []
    tabel = label.jenis_tabel()
    grup = {}
    for r in h.to_dict("records"):
        lb, _ada = label.label_untuk_sap(r.get("type", ""), r.get("SAP | Warna", ""), tabel)
        if not lb:
            continue
        g = grup.setdefault(lb, {"label": lb, "tipe": [], "warna": [], "pabrik": [], "forming": [], "op": "OP100", "bagus": 0})
        for k_, c_ in (("tipe", "type"), ("warna", "SAP | Warna"), ("pabrik", "SAP | Kode Pabrik"), ("forming", "SAP | Jenis Forming")):
            v_ = str(r.get(c_, "") or "").strip()
            if v_ and v_ not in g[k_]:
                g[k_].append(v_)
        g["bagus"] += _int(pd.to_numeric(r.get("SAP | Total", 0), errors="coerce") or 0)
    pm = defaultdict(list)
    p = data.baca("label_pindahmeja")
    if len(p):
        for r in p[(p["prn"].astype(str) == prn) & (p["tgl"] == tgl)].itertuples():
            if _int(r.bagus) > 0:
                pm[r.label].append((lok(r.dari_pabrik, str(r.dari_meja)), _int(r.bagus)))
    ev, _t = _ledger_c(tgl)
    pakai = defaultdict(lambda: defaultdict(int))
    for e in ev:
        k_ = e[6]
        if e[0] == tgl and k_ and k_[0] == "SAP" and len(k_) > 3 and str(k_[3]) == prn:
            pakai[e[4]][e[3]] += -int(e[5])
    pk = data.baca("label_pakaimeja")
    putus = set()
    if len(pk):
        putus = set(pk[(pk["tgl"] == tgl) & (pk["prn"].astype(str) == prn)]["label"])
    emp = periksa_meja(prn, tgl)
    bagi = bagi_meja(prn, tgl)
    peta = _peta_meja()
    out = []
    for lb, g in grup.items():
        seg = [(l_, n_) for l_, n_ in pakai.get(lb, {}).items() if n_]
        sumber = "keputusan foreman" if lb in putus else "pembagian karyawan" if lb in bagi else "isian karyawan" if lb in emp else ("input karyawan" if peta.get((prn, tgl)) and all(l_ == peta.get((prn, tgl)) for l_, _n in seg) else "otomatis sistem")
        out.append({**g, "tipe": ", ".join(g["tipe"]), "warna": ", ".join(g["warna"]), "pabrik": ", ".join(g["pabrik"]), "forming": ", ".join(g["forming"]),
                    "pm": pm.get(lb, []), "segmen": seg, "sumber": sumber, "putus": lb in putus})
    return sorted(out, key=lambda x: x["label"])


def _sapu_sk(ev):
    """SK tidak punya stok sisa di meja: selesai kerja, sisa label (atau kekurangannya) tiap meja SK otomatis kembali ke Foreman SK.
    Disisipkan sebagai kejadian di akhir tiap hari yang ada kejadiannya (urutan 4). QC tidak disentuh."""
    sal, out, i, n = defaultdict(int), list(ev), 0, len(ev)
    while i < n:
        tgl = ev[i][0]
        while i < n and ev[i][0] == tgl:
            e = ev[i]
            _terap(sal, e[2], e[3], e[4], e[5])
            i += 1
        for (lk, lb), v in sorted(sal.items()):
            if v and not adalah_foreman(lk) and dept_lokasi(lk) == "SK":
                out.append((tgl, 4, "tambah", lk, lb, -v, ("SAPU_KELUAR", "sistem", "sisa meja SK kembali ke Foreman SK")))
                out.append((tgl, 4, "tambah", FOREMAN_SK, lb, v, ("SAPU_MASUK", "sistem", f"sisa dari {lok_nama(lk)} (SK)")))
                sal[(lk, lb)] = 0
                sal[(FOREMAN_SK, lb)] += v
    out.sort(key=lambda e: (e[0], e[1]))
    return out


def _ledger_c(sampai):
    """_ledger yang di-memo 20 detik (dipakai tampilan harian dan rincian)."""
    if time.time() - _memo["t"] > 20:
        _memo["d"] = {}
        _memo["t"] = time.time()
    k = ("ledger", sampai)
    if k not in _memo["d"]:
        _memo["d"][k] = _ledger(sampai)
    return _memo["d"][k]


def _terap(sal, jenis, lk, lb, v):
    if jenis == "reset":
        for k in [k for k in sal if k[0].startswith(lk + "|")]:
            sal[k] = 0
    elif jenis == "set":
        sal[(lk, lb)] = v
    else:
        sal[(lk, lb)] += v


def saldo(sampai=None, abaikan=None):
    """({(lokasi, label): saldo}, DataFrame pemakaian tanpa meja) sampai akhir hari `sampai`."""
    sampai = sampai or hari_ini()
    if time.time() - _memo["t"] > 20:
        _memo["d"] = {}
        _memo["t"] = time.time()
    if abaikan is None and sampai in _memo["d"]:
        return _memo["d"][sampai]
    ev, tanpa = _ledger(sampai, abaikan)
    sal = defaultdict(int)
    for tgl, _o, jenis, lk, lb, v, *_k in ev:
        if tgl > sampai:
            break
        _terap(sal, jenis, lk, lb, v)
    hasil = (dict(sal), pd.DataFrame(tanpa, columns=["tgl", "prn", "nama", "label", "n"]))
    if abaikan is None:
        _memo["d"][sampai] = hasil
    return hasil


def harian(bulan):
    """Stok akhir TIAP HARI (setelah pemakaian) dalam bulan 'YYYY-MM' sampai hari ini, dari satu kali penelusuran kejadian.
    Return (saldo {tgl: {(lokasi, label): n}}, adjust {tgl: {(lokasi, label): (sistem_sebelum, aktual)}}, aktif {tgl yang ada pemakaian SAP/afkir})."""
    kunci = ("harian", bulan)
    if time.time() - _memo["t"] > 20:
        _memo["d"] = {}
        _memo["t"] = time.time()
    if kunci in _memo["d"]:
        return _memo["d"][kunci]
    p = pd.Period(bulan, freq="M")
    akhir = min(p.end_time.date().isoformat(), hari_ini())
    hari = [d.date().isoformat() for d in pd.date_range(p.start_time.date(), akhir)]
    hasil, adj, aktif = {}, defaultdict(dict), set()
    if hari:
        ev, tanpa = _ledger_c(hari_ini())
        aktif |= set(tanpa["tgl"]) if len(tanpa) else set()
        sal, i = defaultdict(int), 0
        for tgl, _o, jenis, lk, lb, v, *k in ev:
            if tgl > akhir:
                break
            while i < len(hari) and hari[i] < tgl:
                hasil[hari[i]] = dict(sal)
                i += 1
            if jenis == "set":
                adj[tgl][(lk, lb)] = (sal.get((lk, lb), 0), v)
            if k and k[0][0] in ("SAP", "AFKIR", "PM_PAKAI", "SET"):
                aktif.add(tgl)
            _terap(sal, jenis, lk, lb, v)
        while i < len(hari):
            hasil[hari[i]] = dict(sal)
            i += 1
    out = (hasil, dict(adj), aktif)
    _memo["d"][kunci] = out
    return out


def aktivitas_bulan(bulan):
    """{(tgl, lokasi, label)} yang punya pergerakan (masuk/keluar/SAP/afkir/koreksi) pada bulan 'YYYY-MM' (untuk menampilkan baris laporan per meja)."""
    ev, _t = _ledger_c(hari_ini())
    return {(tgl, lk, lb) for tgl, _o, jenis, lk, lb, v, *k in ev if tgl[:7] == bulan and jenis in ("tambah", "set") and (v or jenis == "set")}


_KOSONG_RINGKAS = {"terima": 0, "foreman": 0, "meja_lain": 0, "keluar": 0, "pakai": 0, "sap": 0, "afkir": 0, "kor": 0}
_GRUP = {"TERIMA": "MASUK", "TERIMA_MEJA": "MASUK", "PINDAH_MASUK": "MASUK", "DISTR_MASUK": "MASUK", "PM_MASUK": "MASUK",
         "KIRIM_MEJA": "KELUAR", "PINDAH_KELUAR": "KELUAR", "DISTR_KELUAR": "KELUAR", "PM_KELUAR": "KELUAR",
         "SAPU_MASUK": "MASUK", "SAPU_KELUAR": "KELUAR",
         "SAP": "SAP", "PM_PAKAI": "SAP", "AFKIR": "AFKIR", "SET": "KOREKSI", "PM_KOREKSI": "KOREKSI", "RESET": "KOREKSI"}
GRUP = ["MASUK", "KELUAR", "SAP", "AFKIR", "KOREKSI"]


def rincian(tgl, lb):
    """Telusur satu type label pada satu hari: stok awal (akhir hari sebelumnya) per lokasi, kejadian hari itu (masuk, keluar, pemakaian SAP,
    afkir, koreksi/ADJUST) beserta karyawannya, dan stok akhir. Return dict(awal, akhir, kejadian[(lokasi, grup, nama, info, jumlah)], tanpa)."""
    ev, tanpa = _ledger_c(hari_ini())
    sal, awal, kej = defaultdict(int), None, []
    for tg, _o, jenis, lk, l2, v, *k in ev:
        if tg > tgl:
            break
        if tg == tgl and awal is None:
            awal = {kk: vv for kk, vv in sal.items() if kk[1] == lb}
        if tg == tgl:
            kat, nama, info = k[0][:3] if k else ("", "", "")
            if jenis == "reset":
                for kk in [kk for kk in sal if kk[0].startswith(lk + "|") and kk[1] == lb and sal[kk]]:
                    kej.append((kk[0], "KOREKSI", nama, info, -sal[kk]))
            elif l2 == lb:
                kej.append((lk, _GRUP.get(kat, "KOREKSI"), nama, info, (v - sal.get((lk, l2), 0)) if jenis == "set" else v))
        _terap(sal, jenis, lk, l2, v)
    akhir = {kk: vv for kk, vv in sal.items() if kk[1] == lb}
    if awal is None:
        awal = dict(akhir)
    tp = tanpa[(tanpa["tgl"] == tgl) & (tanpa["label"] == lb)] if len(tanpa) else tanpa
    return {"awal": awal, "akhir": akhir, "kejadian": kej, "tanpa": tp}


def pic_meja(tgl, hari_mundur=14):
    """{lokasi meja: [nama operator]}: operator yang memegang meja itu pada tanggal tgl = alamat terakhirnya (maks hari_mundur hari ke belakang).
    Bila alamat itu bukan dari tanggal tgl sendiri, nama diberi tanggalnya, mis. 'BUDI (21/11)'."""
    nama = {}
    for tb in ("label_afkir", "label_meja", "label_pindahmeja"):
        d = data.baca(tb)
        if len(d) and "nama" in d.columns:
            for p_, n_ in zip(d["prn"], d["nama"]):
                if n_:
                    nama[p_] = n_
    batas = (date.fromisoformat(tgl) - timedelta(days=hari_mundur)).isoformat()
    terakhir = {}  # prn -> (tanggal, lokasi)
    for (prn, t), lk in _peta_meja().items():
        if batas <= t <= tgl and (prn not in terakhir or t > terakhir[prn][0]):
            terakhir[prn] = (t, lk)
    out = defaultdict(list)
    for prn, (t, lk) in sorted(terakhir.items(), key=lambda x: nama.get(x[0], x[0])):
        n_ = nama.get(prn) or prn
        out[lk].append(n_ if t == tgl else f"{n_} ({t[8:]}/{t[5:7]})")
    return dict(out)


def stok_lokasi(lokasi, sampai=None, abaikan=None):
    """{label: saldo} satu lokasi (foreman atau meja); hanya label yang saldonya bukan 0. abaikan=(prn, tgl): tanpa pcs bagus SAP operator itu hari itu."""
    sal, _ = saldo(sampai, abaikan)
    return {lb: n for (lk, lb), n in sal.items() if lk == lokasi and n != 0}


def stok_meja(pabrik, meja, sampai=None):
    return stok_lokasi(lok(pabrik, str(meja)), sampai)


def _blok_kosong():
    return dict(_KOSONG_RINGKAS, orang=[], dari_meja=[], pic_pindah=[])


def meja_ringkas(pabrik, meja, tgl):
    """Per type di satu meja pada tanggal tgl, dipisah shift B (pagi) dan C (sore):
    {label: dict(awal=sisa kemarin, <total hari: terima, foreman, meja_lain, keluar, pakai, sap, afkir, kor, orang, dari_meja, pic_pindah>, sisa=stok akhir hari,
                 p=blok pagi, s=blok sore, akhir_pagi=stok akhir shift B (= hasil hitung aktual bila di-ADJUST), aktual=hasil hitung aktual atau None, sistem_pagi=stok sistem sebelum hitung)}.
    Hari pertama lembar stok (MULAI): stok awal dihitung mundur dari hasil hitung aktual. Satu kali penelusuran kejadian (memo)."""
    lk = lok(pabrik, str(meja))
    ev, _t = _ledger_c(hari_ini())
    sal, awal, out = defaultdict(int), None, {}
    akhir_pagi, aktual, sistem_pagi = {}, {}, {}
    for tg, o, jenis, lk2, lb, v, *k in ev:
        if tg > tgl:
            break
        if tg == tgl and awal is None:
            awal = {kk[1]: vv for kk, vv in sal.items() if kk[0] == lk}
        if tg == tgl and lk2 == lk and lb and jenis in ("tambah", "set"):
            sore = o >= SORE
            g = _GRUP.get(k[0][0], "KOREKSI") if k else "KOREKSI"
            bl = out.setdefault(lb, {"p": _blok_kosong(), "s": _blok_kosong()})
            d = bl["s" if sore else "p"]
            dv = (v - sal.get((lk2, lb), 0)) if jenis == "set" else v
            if jenis == "set":
                aktual[lb] = v
                sistem_pagi[lb] = sal.get((lk2, lb), 0)
                akhir_pagi[lb] = v
            kat_ = k[0][0] if k else ""
            nm_ = k[0][1] if k and len(k[0]) > 1 else ""
            pindah_ = kat_ in ("PINDAH_MASUK", "PM_MASUK")
            if nm_ and g in ("MASUK", "SAP", "AFKIR"):
                tujuan_ = d["orang"] if g != "MASUK" else d["pic_pindah"]  # orang = PIC memakai (SAP/afkir); pic_pindah = PIC menerima (dari Foreman / meja lain)
                if nm_ not in tujuan_:
                    tujuan_.append(nm_)
            if g == "MASUK":
                d["terima"] += dv
                if pindah_:
                    d["meja_lain"] += dv
                    asal_ = str(k[0][2]).split(" dari ")[-1] if len(k[0]) > 2 else "?"
                    d["dari_meja"].append((asal_, dv))
                elif kat_ in ("TERIMA_MEJA", "TERIMA"):
                    d["foreman"] += dv
            elif g == "KELUAR":
                d["keluar"] += dv
            elif g in ("SAP", "AFKIR"):
                d["pakai"] += dv
                d["sap" if g == "SAP" else "afkir"] += dv
            elif jenis != "set":
                d["kor"] += dv
        _terap(sal, jenis, lk2, lb, v)
        if tg == tgl and lk2 == lk and lb and o < SORE and jenis == "tambah":
            akhir_pagi[lb] = sal.get((lk2, lb), 0)
    akhir = {kk[1]: vv for kk, vv in sal.items() if kk[0] == lk}
    if awal is None:
        awal = dict(akhir)
    hasil = {}
    for lb in set(awal) | set(akhir) | set(out):
        bl = out.get(lb) or {"p": _blok_kosong(), "s": _blok_kosong()}
        pg, sr = bl["p"], bl["s"]
        a0 = awal.get(lb, 0)
        if lb in aktual:
            gerak = pg["terima"] + pg["keluar"] + pg["pakai"] + pg["kor"]
            if tgl == MULAI:  # lembar baru: belum ada sisa kemarin -> stok awal dihitung mundur dari hasil hitung; selisih negatif tampil sebagai koreksi
                hit = aktual[lb] - gerak
                a0, kor_ = (hit, 0) if hit >= 0 else (0, hit)
                sistem_pagi[lb] = a0 + gerak
            else:
                kor_ = aktual[lb] - sistem_pagi[lb]
            pg["kor"] += kor_
            ap = aktual[lb]
        else:
            ap = akhir_pagi.get(lb, a0 + pg["terima"] + pg["keluar"] + pg["pakai"] + pg["kor"])
        tot = {k_: pg[k_] + sr[k_] for k_ in _KOSONG_RINGKAS}
        tot["orang"] = list(dict.fromkeys(pg["orang"] + sr["orang"]))
        tot["pic_pindah"] = list(dict.fromkeys(pg["pic_pindah"] + sr["pic_pindah"]))
        tot["dari_meja"] = pg["dari_meja"] + sr["dari_meja"]
        if a0 or akhir.get(lb, 0) or any(tot[k_] for k_ in _KOSONG_RINGKAS) or lb in aktual:
            hasil[lb] = {"awal": a0, **tot, "sisa": akhir.get(lb, 0), "p": pg, "s": sr, "akhir_pagi": ap, "aktual": aktual.get(lb),
                         "sistem_pagi": sistem_pagi.get(lb, ap)}
    return hasil


def kejadian_meja(pabrik, meja, tgl):
    """Semua kejadian stok di satu meja pada satu tanggal, urut waktu, dengan saldo berjalan per type — untuk menelusuri angka yang tampak janggal.
    Return list dict(shift, label, grup, kategori, nama, info, jumlah, saldo). Reset (nol-kan meja) dicatat per type yang ikut nol."""
    lk = lok(pabrik, str(meja))
    ev, _t = _ledger_c(hari_ini())
    sal, out = defaultdict(int), []
    for tg, o, jenis, lk2, lb, v, *k in ev:
        if tg > tgl:
            break
        if tg == tgl and lk2 == lk:
            kat, nama, info = (list(k[0][:3]) + ["", "", ""])[:3] if k else ("", "", "")
            jam = str(k[0][3]) if k and len(k[0]) > 3 and re.match(r"^\d{2}:\d{2}", str(k[0][3])) else ""
            sh = "C" if o >= SORE else "B"
            if jenis == "reset":
                for kk in [kk for kk in sal if kk[0] == lk and sal[kk]]:
                    out.append(dict(shift=sh, label=kk[1], grup="KOREKSI", kategori=kat, nama=nama, info=info, jumlah=-sal[kk], saldo=0))
            elif lb:
                dv = (v - sal.get((lk2, lb), 0)) if jenis == "set" else v
                sal_baru = v if jenis == "set" else sal.get((lk2, lb), 0) + v
                out.append(dict(shift=sh, label=lb, grup=_GRUP.get(kat, "KOREKSI"), kategori=kat, nama=nama, info=info, jumlah=dv, saldo=sal_baru, jam=jam))
        _terap(sal, jenis, lk2, lb, v)
    return out


_KAT_TEKS = {"TERIMA": "Stok masuk Foreman", "TERIMA_MEJA": "Diterima operator dari Foreman", "KIRIM_MEJA": "Dikirim ke meja", "PINDAH_MASUK": "Pindah label masuk",
             "PINDAH_KELUAR": "Pindah label keluar", "DISTR_MASUK": "Distribusi masuk (QC/SK)", "DISTR_KELUAR": "Distribusi keluar (QC/SK)", "PM_MASUK": "Dibawa operator (pindah meja) masuk",
             "PM_KELUAR": "Dibawa operator (pindah meja) keluar", "SAP": "Dipakai SAP (pcs bagus)", "PM_PAKAI": "Dipakai SAP di meja lama (pindah meja)", "AFKIR": "Afkir label kotor",
             "SET": "Hasil hitung aktual (ADJUST)", "PM_KOREKSI": "Koreksi sisa fisik (pindah meja)", "RESET": "Reset", "SAPU_MASUK": "Kembali ke Foreman SK", "SAPU_KELUAR": "Sisa meja SK kembali"}


def foreman_minus(sampai=None):
    """Stok Foreman (QC / SK) yang MINUS sekarang: operator menerima / memakai lebih banyak dari stok Foreman yang tercatat.
    Return list dict(lokasi, dept, label, minus, sejak, penerima[(tgl, nama, lokasi, jumlah)]) — penerima = label yang diterima operator sejak mulai minus."""
    sampai = sampai or hari_ini()
    ev, _t = _ledger_c(sampai)
    sal, sejak, terima = defaultdict(int), {}, defaultdict(list)
    for tg, _o, jenis, lk, lb, v, *k in ev:
        if tg > sampai:
            break
        sebelum = sal.get((lk, lb), 0)
        _terap(sal, jenis, lk, lb, v)
        if adalah_foreman(lk) and lb:
            sesudah = sal.get((lk, lb), 0)
            if sesudah < 0 and sebelum >= 0:
                sejak[(lk, lb)] = tg
            elif sesudah >= 0:
                sejak.pop((lk, lb), None)
        if k and k[0][0] == "TERIMA_MEJA" and v > 0 and not adalah_foreman(lk):
            terima[(dept_lokasi(lk), lb)].append((tg, k[0][1], lk, int(v)))
    out = []
    for (lk, lb), tg0 in sejak.items():
        n = sal.get((lk, lb), 0)
        if n >= 0:
            continue
        d = dept_lokasi(lk)
        out.append({"lokasi": lk, "dept": d, "label": lb, "minus": int(-n), "sejak": tg0,
                    "penerima": [x for x in terima.get((d, lb), []) if x[0] >= tg0][-6:]})
    return sorted(out, key=lambda x: (-x["minus"], x["label"]))


def telusur(label_, wilayah, sejak=None, sampai=None):
    """Telusur satu type label: wilayah = "QC (P1+P2)" | "Pabrik 1" | "Pabrik 2" | "QC SK". Foreman = Foreman departemennya; meja = meja di wilayah itu.
    Return dict(rows, harian, awal, akhir_foreman, akhir_meja, per_meja, habis). rows urut waktu dengan saldo Foreman / saldo meja setelah tiap kejadian."""
    sampai = sampai or hari_ini()
    sejak = sejak or MULAI
    dept = "SK" if wilayah == "QC SK" else "QC"
    fm = foreman_dept(dept)

    def di_wilayah(lk):
        if adalah_foreman(lk):
            return lk == fm
        if dept_lokasi(lk) != dept:
            return False
        return wilayah in ("QC (P1+P2)", "QC SK") or lk.startswith(wilayah + "|")

    ev, _t = _ledger_c(sampai)
    sal, rows = defaultdict(int), []
    for tg, o, jenis, lk, lb, v, *k in ev:
        if tg > sampai:
            break
        if jenis == "reset":
            for kk in [kk for kk in sal if kk[0] == lk and kk[1] == label_ and sal[kk]]:
                if di_wilayah(lk):
                    kat, nama, info = (list(k[0][:3]) + ["", "", ""])[:3] if k else ("", "", "")
                    dv = -sal[kk]
                    _terap(sal, "tambah", lk, label_, dv)
                    rows.append(dict(tgl=tg, shift="C" if o >= SORE else "B", lokasi=lk, kategori="RESET", nama=nama, info=info, jumlah=dv))
            _terap(sal, jenis, lk, lb, v)
            continue
        if lb == label_ and di_wilayah(lk):
            kat, nama, info = (list(k[0][:3]) + ["", "", ""])[:3] if k else ("", "", "")
            dv = (v - sal.get((lk, lb), 0)) if jenis == "set" else v
            rows.append(dict(tgl=tg, shift="C" if o >= SORE else "B", lokasi=lk, kategori=kat, nama=nama, info=info, jumlah=dv))
        _terap(sal, jenis, lk, lb, v)
    # saldo berjalan: hitung ulang dari awal agar tiap baris membawa saldo setelah kejadian itu
    run = defaultdict(int)
    # saldo SEBELUM `sejak` (semua kejadian label ini di wilayah)
    for r in rows:
        run[r["lokasi"]] += r["jumlah"]
        r["saldo_foreman"] = run.get(fm, 0)
        r["saldo_meja"] = sum(n for l_, n in run.items() if l_ != fm)
    awal_fm = awal_mj = 0
    for r in rows:
        if r["tgl"] < sejak:
            awal_fm, awal_mj = r["saldo_foreman"], r["saldo_meja"]
    tampil = [r for r in rows if r["tgl"] >= sejak]
    per_hari = {}
    f_, m_ = awal_fm, awal_mj
    for r in tampil:
        d = per_hari.setdefault(r["tgl"], {"tgl": r["tgl"], "awal_foreman": f_, "masuk": 0, "keluar": 0, "akhir_foreman": f_,
                                           "awal_meja": m_, "ke_meja": 0, "sap": 0, "afkir": 0, "akhir_meja": m_})
        g = _GRUP.get(r["kategori"], "KOREKSI")
        if adalah_foreman(r["lokasi"]):
            d["masuk" if r["jumlah"] > 0 else "keluar"] += r["jumlah"]
        elif g == "SAP":
            d["sap"] += r["jumlah"]
        elif g == "AFKIR":
            d["afkir"] += r["jumlah"]
        else:
            d["ke_meja"] += r["jumlah"]
        d["akhir_foreman"], d["akhir_meja"] = r["saldo_foreman"], r["saldo_meja"]
        f_, m_ = r["saldo_foreman"], r["saldo_meja"]
    harian = [per_hari[t] for t in sorted(per_hari)]
    habis = next((h["tgl"] for h in harian if h["akhir_foreman"] < 0 or (h["akhir_foreman"] == 0 and h["awal_foreman"] > 0)), None)
    per_meja = sorted(((lk.split("|", 1)[1] if "|" in lk else lk, n) for (lk, lb), n in sal.items() if lb == label_ and not adalah_foreman(lk) and di_wilayah(lk) and n),
                      key=lambda x: (len(x[0]), x[0]))
    return {"rows": tampil, "harian": harian, "awal": (awal_fm, awal_mj), "akhir_foreman": sal.get((fm, label_), 0),
            "akhir_meja": sum(n for (lk, lb), n in sal.items() if lb == label_ and not adalah_foreman(lk) and di_wilayah(lk)), "per_meja": per_meja, "habis": habis, "foreman": fm}


_RE_MEJA = re.compile(r"Meja (\S+) · (Pabrik \d+|QC SK)")


def _meja_pendek(lk):
    """'Pabrik 2|14' -> 'M.14/P2'; 'QC SK|3' -> 'M.3/SK'."""
    if not lk or "|" not in lk:
        return lk or ""
    p, m = lk.split("|", 1)
    return f"M.{m}/" + ("SK" if p == "QC SK" else "P" + p.replace("Pabrik", "").strip())


def _jam_ket(k):
    for x in (k[0] if k else ()):
        if isinstance(x, str) and len(x) == 6 and x[0] == "@":
            return x[1:]
    return ""


def telusur_tabel(label_, wilayah, sejak=None, sampai=None):
    """Tabel Telusuri (satu baris per transaksi / per meja per shift, urut JAM dalam sehari).
    Return dict(rows, awal_total, akhir_foreman, akhir_meja, minus_meja[(meja,tgl)], minus_foreman(tgl_mulai,jam_mulai,tgl_selesai,jam_selesai) | None, habis, foreman).
    rows: dict(tgl,jam,perkiraan,fb,src,inn,kel,meja,awal,sap,afkir,lain,sisa,tot,shift,op,ket,mm,fm)."""
    sampai = sampai or hari_ini()
    sejak = sejak or MULAI
    dept = "SK" if wilayah == "QC SK" else "QC"
    fm = foreman_dept(dept)

    def di_wilayah(lk):
        if adalah_foreman(lk):
            return lk == fm
        if dept_lokasi(lk) != dept:
            return False
        return wilayah in ("QC (P1+P2)", "QC SK") or lk.startswith(wilayah + "|")

    def _tujuan(info):
        m = _RE_MEJA.search(info or "")
        return lok(m.group(2), m.group(1)) if m else None

    ev, _t = _ledger_c(sampai)
    sal, items, sq = defaultdict(int), [], 0
    for tg, o, jenis, lk, lb, v, *k in ev:
        if tg > sampai:
            break
        kat, nama, info = (list(k[0][:3]) + ["", "", ""])[:3] if k else ("", "", "")
        sh = "C" if o >= SORE else "B"
        if jenis == "reset":
            for kk in [kk for kk in sal if kk[0] == lk and kk[1] == label_ and sal[kk]]:
                if di_wilayah(lk):
                    sq += 1
                    items.append(dict(tgl=tg, lokasi=lk, kat="RESET", nama=nama, info=info, dv=-sal[kk], jam="", shift=sh, seq=sq))
            _terap(sal, jenis, lk, lb, v)
            continue
        if lb == label_ and di_wilayah(lk):
            dv = (v - sal.get((lk, lb), 0)) if jenis == "set" else v
            sq += 1
            items.append(dict(tgl=tg, lokasi=lk, kat=kat, nama=nama, info=info, dv=dv, jam=_jam_ket(k), shift=sh, seq=sq))
        _terap(sal, jenis, lk, lb, v)
    # unit baris: meja digabung per (tanggal, meja, shift); sisi Foreman dari kirim / pindah-masuk yang berpasangan dengan meja di wilayah ikut ke baris meja
    unit, gm = [], {}

    def _grup(tg, lk, sh):
        g = gm.get((tg, lk, sh))
        if g is None:
            g = dict(tipe="meja", tgl=tg, lokasi=lk, shift=sh, jam=[], kirim=0, sap=0, afkir=0, ret=0, lain=0, ops=[], kets=[], f_dv=0, items=[], seq=0)
            gm[(tg, lk, sh)] = g
            unit.append(g)
        return g
    nm_fm = lok_nama(fm)
    for it in items:
        lk, kat, dv = it["lokasi"], it["kat"], it["dv"]
        if adalah_foreman(lk):
            dest = _tujuan(it["info"]) if kat in ("KIRIM_MEJA", "PINDAH_MASUK", "SAPU_MASUK") else None
            if kat == "PINDAH_MASUK":
                m_ = _RE_MEJA.search(it["info"] or "")
                dest = lok(m_.group(2), m_.group(1)) if m_ else None
            if kat in ("KIRIM_MEJA", "PINDAH_MASUK") and dest and di_wilayah(dest):
                g = _grup(it["tgl"], dest, it["shift"])
                g["f_dv"] += dv
                g["items"].append(it)
                if kat == "PINDAH_MASUK":
                    g["ret"] += dv
                if it["jam"]:
                    g["jam"].append(it["jam"])
                g["seq"] = g["seq"] or it["seq"]
                continue
            unit.append(dict(tipe="foreman", seq=it["seq"], items=[it], **{k_: it[k_] for k_ in ("tgl", "kat", "nama", "info", "jam", "shift", "dv")}, dest=dest))
        else:
            g = _grup(it["tgl"], lk, it["shift"])
            g["items"].append(it)
            g["seq"] = g["seq"] or it["seq"]
            if it["jam"] and kat != "AFKIR":
                g["jam"].append(it["jam"])
            if kat == "TERIMA_MEJA":
                g["kirim"] += dv
                g["ops"].append(it["nama"])
            elif kat in ("SAP", "PM_PAKAI"):
                g["sap"] += -dv
                g["ops"].append(it["nama"])
            elif kat == "AFKIR":
                g["afkir"] += -dv
                g["ops"].append(it["nama"])
            elif kat == "PINDAH_KELUAR" and nm_fm in (it["info"] or ""):
                g["lain"] += 0  # sisi meja dari "kembali ke Foreman" (tampil sebagai kolom IN, sumber Meja)
                g["ret_meja"] = g.get("ret_meja", 0) + dv
            else:
                g["lain"] += dv
                g["kets"].append(f"{_KAT_TEKS.get(kat, kat)} {dv:+d}" + (f" ({it['nama']})" if kat in ("SET", "RESET", "PINDAH_KELUAR", "PINDAH_MASUK") and it["nama"] else ""))
                if kat in ("PM_KELUAR", "PM_MASUK", "PM_KOREKSI"):
                    g["ops"].append(it["nama"])
    DEF = {"B": "07:00", "C": "13:00"}
    for u in unit:
        if u["tipe"] == "meja":
            u["jam_s"] = min(u["jam"]) if u["jam"] else ""
        else:
            u["jam_s"] = u["jam"] if isinstance(u["jam"], str) else ""
        u["perkiraan"] = not u["jam_s"]
        u["jam_s"] = u["jam_s"] or DEF.get(u["shift"], "07:00")
    unit.sort(key=lambda u: (u["tgl"], u["jam_s"], u["seq"]))
    bal = defaultdict(int)
    rows, hist = [], []
    SRC = {"TERIMA": None, "DISTR_MASUK": None, "PINDAH_MASUK": "Meja", "SAPU_MASUK": "Meja"}
    for u in unit:
        tot_sebelum = sum(bal.values())
        fb = bal[fm]
        its = u["items"]
        if u["tipe"] == "meja":
            lk = u["lokasi"]
            awal = bal[lk]
            for it in its:
                bal[it["lokasi"]] += it["dv"]
            sisa = bal[lk]
            op = ", ".join(dict.fromkeys(x for x in u["ops"] if x)) or ", ".join(dict.fromkeys(x["nama"] for x in its if x["nama"]))
            ket = "; ".join(u["kets"])
            ret = u["ret"]
            row = dict(src="Meja" if ret else "", inn=ret or 0, kel=u["kirim"] if u["kirim"] else 0, meja=_meja_pendek(lk), awal=awal, sap=u["sap"], afkir=u["afkir"], lain=u["lain"], sisa=sisa, op=op, ket=ket)
            if ret:
                row["ket"] = ("dikembalikan ke stok utama" + ("; " + ket if ket else ""))
            elif u["kirim"] and not ket and u["sap"] == 0 and u["afkir"] == 0:
                row["ket"] = "label diterima di meja, belum ada pemakaian SAP"
        else:
            it = its[0]
            for x in its:
                bal[x["lokasi"]] += x["dv"]
            kat, info, dv = u["kat"], u["info"] or "", u["dv"]
            src, meja, ket = "", "", ""
            if kat == "TERIMA":
                src = "Gudang konsumen" if "Gudang" in info else "Packing"
                ket = info if not info.startswith("label diterima") else "Packing input label bagus"
            elif kat == "DISTR_MASUK":
                src = info.split("dari ")[-1] or "SK"
                ket = f"Distribusi label dari {src}"
            elif kat == "DISTR_KELUAR":
                meja = "→ " + (info.split("ke ")[-1] or "SK")
                ket = f"diambil {info.split('ke ')[-1]}" if dv < 0 else info
            elif kat in ("PINDAH_MASUK", "SAPU_MASUK"):
                src = "Meja"
                m_ = _RE_MEJA.search(info)
                meja = _meja_pendek(lok(m_.group(2), m_.group(1))) if m_ else ""
                ket = info
            elif kat == "KIRIM_MEJA":
                d_ = u.get("dest")
                meja = "→ " + (_meja_pendek(d_) if d_ else "")
                ket = info
            elif kat in ("SET", "RESET"):
                src = "Koreksi" if dv > 0 else ""
                ket = f"{_KAT_TEKS.get(kat, kat)} {dv:+d}"
            else:
                ket = info
            row = dict(src=src, inn=dv if dv > 0 else 0, kel=-dv if dv < 0 else 0, meja=meja, awal=None, sap=None, afkir=0, lain=0, sisa=None, op=it["nama"], ket=ket)
        row.update(tgl=u["tgl"], jam=u["jam_s"], perkiraan=u["perkiraan"], fb=fb, shift=u["shift"], tot=sum(bal.values()), fa=bal[fm])
        row["mm"] = row["sisa"] is not None and row["sisa"] < 0
        row["fm"] = row["fa"] < 0 and row["fa"] < fb
        hist.append(row)
        if u["tgl"] >= sejak:
            rows.append(row)
    # ringkasan
    awal_tot = 0
    for r in hist:
        if r["tgl"] < sejak:
            awal_tot = r["tot"]
    minus_meja, vu = [], set()
    for r in rows:
        if r["mm"] and r["meja"] not in vu:
            vu.add(r["meja"])
            minus_meja.append((r["meja"], r["tgl"]))
    mf = None
    for r in rows:
        if r["fa"] < 0 and (mf is None or mf[2] is not None):
            mf = [r["tgl"], r["jam"], None, None]
        elif r["fa"] >= 0 and mf is not None and mf[2] is None:
            mf[2], mf[3] = r["tgl"], r["jam"]
    habis, pernah = None, False
    for r in rows:
        if r["tot"] > 0:
            pernah = True
        elif pernah and r["tot"] <= 0:
            habis = r["tgl"]
            break
    akhir_f = bal[fm]
    return {"rows": rows, "awal_total": awal_tot, "akhir_foreman": akhir_f, "akhir_meja": sum(n for l_, n in bal.items() if l_ != fm), "minus_meja": minus_meja,
            "minus_foreman": mf, "habis": habis, "foreman": fm}


def _ket_baris(kat, info, nama, dv=0):
    """Keterangan satu transaksi dalam kalimat tegas (tujuan / asal ditulis lengkap: Meja N · Pabrik N)."""
    info = re.sub(r"\s*\([^)]*\)\s*$", "", info or "")  # buang "(nama operator)" di ujung; nama sudah di kolom PIC
    if kat == "KIRIM_MEJA":  # jumlah input label negatif = label kembali ke Foreman dari meja itu
        return re.sub(r"^keluar ke", "Diterima dari" if dv > 0 else "Dipindah ke", info)
    if kat == "TERIMA_MEJA":
        return "Label dikembalikan ke Foreman" if dv < 0 else "Label diterima di meja (dari Foreman)"
    if kat in ("PINDAH_KELUAR", "PINDAH_MASUK", "PM_KELUAR", "PM_MASUK", "DISTR_KELUAR", "DISTR_MASUK"):
        t = re.sub(r"^dibawa ke", "Dibawa operator ke", info)
        t = re.sub(r"^dibawa dari", "Dibawa operator dari", t)
        return t[:1].upper() + t[1:]
    if kat == "TERIMA":
        return "Diterima dari " + (info[0].lower() + info[1:] if info and not info.startswith("label diterima") else "Packing")
    if kat in ("SET", "PM_KOREKSI", "RESET", "SAPU_MASUK", "SAPU_KELUAR"):
        return _KAT_TEKS.get(kat, kat)
    return (info[:1].upper() + info[1:]) if info else _KAT_TEKS.get(kat, kat)


def transaksi_baris(lb, sejak, sampai, lokasi_ok=None):
    """Satu type label, satu baris = satu transaksi (pemakaian SAP / afkir digabung ke baris operator yang sama di posisi itu).
    Dipakai halaman laporan QC (rincian satu hari) dan Telusuri stok foreman (rentang tanggal), jadi angkanya pasti sama.
    Return (rows, base, bal): rows urut (tanggal, waktu kejadian) tiap dict(tgl, lk, jam, perkiraan, pic, awal, masuk, keluar, sap, afkir, koreksi, sisa, tot, ket, kat);
    base = {lokasi: saldo sebelum `sejak`}; bal = {lokasi: saldo akhir `sampai`}; awal / sisa = saldo posisi itu sebelum / sesudah baris; tot = total semua posisi sesudah baris."""
    lokasi_ok = lokasi_ok or (lambda lk: True)
    ev, _t = _ledger_c(sampai)
    sal, base, items, sq = defaultdict(int), None, [], 0
    for tg, o, jenis, lk, l2, v, *k in ev:
        if tg > sampai:
            break
        if tg >= sejak and base is None:
            base = {kk[0]: n for kk, n in sal.items() if kk[1] == lb and n and lokasi_ok(kk[0])}
        if tg >= sejak:
            kat, nama, info = (list(k[0][:3]) + ["", "", ""])[:3] if k else ("", "", "")
            sisi = 0 if o < 3 else (1 if o == 3 else 2)
            if jenis == "reset":
                for kk in [kk for kk in sal if kk[0].startswith(lk + "|") and kk[1] == lb and sal[kk] and lokasi_ok(kk[0])]:
                    sq += 1
                    items.append(dict(tgl=tg, lk=kk[0], kat="RESET", nama=nama, info=info, dv=-sal[kk], jam="", sisi=sisi, seq=sq, o=o))
            elif l2 == lb and lokasi_ok(lk):
                sq += 1
                items.append(dict(tgl=tg, lk=lk, kat=kat, nama=nama, info=info, dv=(v - sal.get((lk, l2), 0)) if jenis == "set" else v, jam=_jam_ket(k), sisi=sisi, seq=sq, o=o))
        _terap(sal, jenis, lk, l2, v)
    if base is None:
        base = {kk[0]: n for kk, n in sal.items() if kk[1] == lb and n and lokasi_ok(kk[0])}
    rows, per = [], defaultdict(list)
    for it in items:
        kat, dv = it["kat"], it["dv"]
        grup = _GRUP.get(kat, "KOREKSI")
        if grup in ("SAP", "AFKIR"):
            tujuan = next((r for r in reversed(per[(it["tgl"], it["lk"])]) if r["pic"] == it["nama"] and r["sisi"] == it["sisi"] and r["grup"] in ("MASUK", "KELUAR", "SAP", "AFKIR")), None)
            if tujuan is not None:
                tujuan["sap" if grup == "SAP" else "afkir"] += -dv
                tambah = " · pakai SAP pcs bagus" if grup == "SAP" else " · afkir"
                if tambah not in tujuan["ket"]:
                    tujuan["ket"] += tambah
                continue
        r = dict(tgl=it["tgl"], lk=it["lk"], jam=it["jam"], pic=it["nama"], masuk=max(dv, 0) if grup in ("MASUK", "KELUAR") else 0, keluar=max(-dv, 0) if grup in ("MASUK", "KELUAR") else 0,
                 sap=-dv if grup == "SAP" else 0, afkir=-dv if grup == "AFKIR" else 0, koreksi=dv if grup == "KOREKSI" else 0, ket=_ket_baris(kat, it["info"], it["nama"], dv),
                 kat=kat, grup=grup, sisi=it["sisi"], seq=it["seq"], o=it["o"])
        if grup in ("SAP", "AFKIR"):
            r["ket"] = _KAT_TEKS.get(kat, kat) + (" (belum ada input afkir foreman)" if "belum ada input" in (it["info"] or "") else "")
        rows.append(r)
        per[(it["tgl"], it["lk"])].append(r)
    DEF = {0: "07:00", 1: "13:00", 2: "13:00"}
    for r in rows:
        r["perkiraan"] = not r["jam"]
        r["jam"] = r["jam"] or DEF[r["sisi"]]
    rows.sort(key=lambda r: (r["tgl"], r["sisi"], r["jam"], r["seq"]))
    bal = defaultdict(int, base)
    for r in rows:
        r["awal"] = bal[r["lk"]]
        bal[r["lk"]] += r["masuk"] - r["keluar"] - r["sap"] - r["afkir"] + r["koreksi"]
        r["sisa"] = bal[r["lk"]]
        r["tot"] = sum(bal.values())
    return rows, base, dict(bal)


def tindakan_daftar(tgl, lb):
    """Semua tindakan yang diinput pada satu tanggal untuk satu type (label diterima operator, pindah label, stok masuk Foreman, distribusi, pindah meja, afkir), urut jam.
    Return list dict(kunci, jenis, jam, posisi, lokasi[], pic, jumlah, ket, delta{lokasi: perubahan stok bila DIHAPUS} | None, ref). Dipakai tab 'Hapus tindakan'."""
    data.muat(["label_terima", "label_distribusi", "label_meja", "label_pindah", "label_afkir", "label_pindahmeja"])
    out = []

    def _pic(x):
        return str(x or "").split(" (")[0].strip()

    def _jm5(w):
        return str(w or "")[:5]
    d = data.baca("label_meja")
    if len(d):
        for r in d[(d["tgl"] == tgl) & (d["label"] == lb)].itertuples():
            n, lk = _int(r.jumlah), lok(r.pabrik, str(r.meja))
            fm = foreman_dept(dept_pabrik(r.pabrik))
            out.append(dict(kunci=f"meja|{r.id}", jenis="Label diterima", jam=_jm5(r.waktu), posisi=lok_nama(lk), lokasi=[lk, fm], pic=r.nama or _pic(r.oleh), jumlah=n,
                            ket="Label dikembalikan ke Foreman (jumlah minus / koreksi)" if n < 0 else f"Label diterima di meja (dari {lok_nama(fm)})", delta={lk: -n, fm: n}, ref={"kind": "meja", "id": r.id}))
    d = data.baca("label_pindah")
    if len(d):
        for r in d[(d["tgl"] == tgl) & (d["label"] == lb)].itertuples():
            n = _int(r.jumlah)
            dari = lok(r.dari_pabrik, str(r.dari_meja))
            ke = foreman_dept(dept_pabrik(r.dari_pabrik)) if not r.ke_pabrik else lok(r.ke_pabrik, str(r.ke_meja))
            out.append(dict(kunci=f"pindah|{r.id}", jenis="Pindah label", jam=_jm5(r.waktu), posisi=f"{lok_nama(dari)} → {lok_nama(ke)}", lokasi=[dari, ke], pic=_pic(r.oleh), jumlah=n,
                            ket=f"Dipindah dari {lok_nama(dari)} ke {lok_nama(ke)}", delta={dari: n, ke: -n}, ref={"kind": "pindah", "id": r.id}))
    d = data.baca("label_terima")
    if len(d):
        for r in d[(d["tgl"].astype(str) == tgl) & (d["label"] == lb)].itertuples():
            n = _int(r.jumlah)
            fm = foreman_dept(getattr(r, "dept", "") or "QC")
            sumber = str(getattr(r, "sumber", "") or "Packing")
            cat = str(getattr(r, "catatan", "") or "")
            out.append(dict(kunci=f"terima|{r.waktu}", jenis="Stok masuk", jam=_jm5(r.waktu), posisi=lok_nama(fm), lokasi=[fm], pic=_pic(r.oleh), jumlah=n,
                            ket="Diterima dari " + sumber + (f" · {cat}" if cat else ""), delta={fm: -n}, ref={"kind": "terima", "waktu": str(r.waktu)}))
    d = data.baca("label_distribusi")
    if len(d):
        for r in d[(d["tgl"] == tgl) & (d["label"] == lb)].itertuples():
            n = _int(r.jumlah)
            a, b = foreman_dept(r.dari), foreman_dept(r.ke)
            out.append(dict(kunci=f"distribusi|{r.id}", jenis="Distribusi", jam=_jm5(r.waktu), posisi=f"{lok_nama(a)} → {lok_nama(b)}", lokasi=[a, b], pic=_pic(r.oleh), jumlah=n,
                            ket=f"Distribusi dari {lok_nama(a)} ke {lok_nama(b)}", delta={a: n, b: -n}, ref={"kind": "distribusi", "id": r.id}))
    d = data.baca("label_pindahmeja")
    if len(d):
        for r in d[(d["tgl"] == tgl) & (d["label"] == lb)].itertuples():
            dari, ke = lok(r.dari_pabrik, str(r.dari_meja)), lok(r.ke_pabrik, str(r.ke_meja))
            bawa, bagus, sisa = _int(getattr(r, "bawa", 0)), _int(r.bagus), _int(getattr(r, "sisa", 0))
            out.append(dict(kunci=f"pindahmeja|{r.id}", jenis="Pindah meja", jam=_jm5(r.waktu), posisi=f"{lok_nama(dari)} → {lok_nama(ke)}", lokasi=[dari, ke], pic=r.nama or _pic(r.oleh), jumlah=bawa,
                            ket=f"Operator pindah meja: dibawa {bawa}, pakai di meja lama {bagus}, sisa fisik {sisa}", delta=None, ref={"kind": "pindahmeja", "waktu": str(r.waktu), "prn": str(r.prn)}))
    d = data.baca("label_afkir")
    if len(d):
        for r in d[(d["tgl"] == tgl) & (d["type"] == lb)].itertuples():
            n = sum(_int(getattr(r, j)) for j in laporan.JENIS)
            if not n:
                continue
            lk = lok(r.pabrik, str(r.meja))
            out.append(dict(kunci=f"afkir|{r.shift}|{r.prn}|{r.pabrik}|{r.meja}", jenis="Afkir", jam=_jm5(getattr(r, "waktu", "")), posisi=lok_nama(lk), lokasi=[lk], pic=r.nama or _pic(r.oleh), jumlah=n,
                            ket=f"Label afkir shift {r.shift} (input {_pic(r.oleh)})", delta={lk: n},
                            ref={"kind": "afkir", "shift": str(r.shift), "prn": str(r.prn), "pabrik": r.pabrik, "meja": str(r.meja), "type": lb}))
    return sorted(out, key=lambda x: (x["jam"], x["kunci"]))


def tindakan_hapus(ref, tgl, lb, oleh):
    """Hapus satu tindakan hasil tindakan_daftar. Return galat (str) atau None."""
    k = ref["kind"]
    if k == "meja":
        meja_terima_hapus(ref["id"], oleh)
    elif k == "pindah":
        pindah_hapus(ref["id"], oleh)
    elif k == "terima":
        terima_hapus(tgl, ref["waktu"], lb, oleh)
    elif k == "distribusi":
        distribusi_hapus(ref["id"], oleh)
    elif k == "pindahmeja":
        pindahmeja_hapus(ref["waktu"], tgl, ref["prn"], oleh)
    elif k == "afkir":
        label.hapus_baris(tgl, ref["shift"], ref["prn"], ref["pabrik"], ref["meja"], ref["type"], oleh)
    else:
        return "Jenis tindakan tidak dikenal."
    data.catat_update("STOK LABEL")
    _bersih()
    return None


def stok_masuk_simpan(tgl, dept, sumber, baris, catatan, oleh):
    """Tambah stok masuk ke Foreman dept (QC | SK). sumber: Packing | Gudang konsumen (tambah baru) | Dari SK / Dari QC (distribusi dari Foreman lawan). Return galat atau None."""
    baris = [(lb, _int(n)) for lb, n in baris if lb and _int(n) > 0]
    if not baris:
        return "Isi minimal satu type dengan jumlah lebih dari 0."
    if str(tgl) > hari_ini():
        return "Tanggal tidak boleh lebih dari hari ini."
    ket = f"{sumber}" + (f" · {catatan}" if catatan else "")
    if sumber in ("Dari SK", "Dari QC"):
        dari, ke = (FOREMAN_SK, FOREMAN) if dept == "QC" else (FOREMAN, FOREMAN_SK)
        distribusi_simpan(tgl, dari, ke, baris, oleh, ket)
        return None
    waktu = _waktu()
    d = pd.DataFrame([{"tgl": tgl, "waktu": f"{waktu}.{i}", "label": lb, "jumlah": n, "oleh": oleh, "dept": dept, "sumber": sumber, "catatan": catatan} for i, (lb, n) in enumerate(baris)],
                     columns=["tgl", "waktu", "label", "jumlah", "oleh", "dept", "sumber", "catatan"])
    data.upsert("label_terima", d, ["tgl", "waktu", "label", "dept"])
    catat_riwayat("stok masuk", f"{tgl}|{dept}", "", ket, oleh, tgl)
    data.catat_update("STOK LABEL")
    _bersih()
    return None


def keluar_rinci(pabrik, meja, tgl):
    """Label yang diambil / dibawa KELUAR dari satu meja pada satu tanggal: [dict(jam, label, jumlah, siapa, ke, jenis)] urut jam.
    jenis 'diambil' = Pindah Label (termasuk 'diterima dari meja lain' / Perbaikan), 'dibawa' = Pindah Meja operator. siapa = yang mengambil/membawa."""
    kar = data.baca("karyawan")
    nama = dict(zip(kar["prn"].astype(str), kar["nama_web"])) if len(kar) else {}
    lk_, out = str(meja), []

    def _tujuan(p, m):
        return "Foreman" if not p else label.nama_meja(p, m)
    d = pindah_daftar(None, tgl)
    if len(d):
        d = d[(d["dari_pabrik"] == pabrik) & (d["dari_meja"].astype(str) == lk_)]
        for r in d.itertuples():
            siapa = nama.get(str(r.prn)) or str(r.oleh).split(" (")[0] or "-"
            out.append({"jam": str(r.waktu)[:5], "label": r.label, "jumlah": int(r.jumlah), "siapa": siapa, "ke": _tujuan(r.ke_pabrik, r.ke_meja), "jenis": "diambil"})
    p = pindahmeja_daftar(None, tgl)
    if len(p):
        p = p[(p["dari_pabrik"] == pabrik) & (p["dari_meja"].astype(str) == lk_) & (p["bawa"] > 0)]
        for r in p.itertuples():
            out.append({"jam": str(r.waktu)[:5], "label": r.label, "jumlah": int(r.bawa), "siapa": (r.nama or nama.get(str(r.prn)) or "-"),
                        "ke": _tujuan(r.ke_pabrik, r.ke_meja), "jenis": "dibawa"})
    return sorted(out, key=lambda x: (x["jam"], x["label"]))


def stok_foreman(sampai=None, dept="QC"):
    return stok_lokasi(foreman_dept(dept), sampai)


def urut_label(daftar):
    ur = {lb: i for i, lb in enumerate(semua_label())}
    return sorted(daftar, key=lambda x: (ur.get(x, 9999), x))


def stok_semua(sampai=None, dept=None):
    """DataFrame[label, foreman, meja, total] — total stok per label. dept = QC | SK | None (gabungan)."""
    sal, _ = saldo(sampai)
    fm, mj = defaultdict(int), defaultdict(int)
    for (lk, lb), n in sal.items():
        if not dept_cocok(lk, dept):
            continue
        (fm if adalah_foreman(lk) else mj)[lb] += n
    semua = {lb for lb in set(fm) | set(mj) if fm.get(lb, 0) or mj.get(lb, 0)}
    baris = [{"label": lb, "foreman": fm.get(lb, 0), "meja": mj.get(lb, 0), "total": fm.get(lb, 0) + mj.get(lb, 0)} for lb in urut_label(semua)]
    return pd.DataFrame(baris, columns=["label", "foreman", "meja", "total"])


def stok_per_meja(sampai=None, dept=None):
    """DataFrame[pabrik, meja, label, stok] untuk semua meja yang punya saldo."""
    sal, _ = saldo(sampai)
    baris = []
    for (lk, lb), n in sal.items():
        if adalah_foreman(lk) or n == 0 or not dept_cocok(lk, dept):
            continue
        p, m = _lok_pisah(lk)
        baris.append({"pabrik": p, "meja": int(m) if str(m).isdigit() else m, "label": lb, "stok": n})
    d = pd.DataFrame(baris, columns=["pabrik", "meja", "label", "stok"])
    if d.empty:
        return d
    po = {p: i for i, p in enumerate(label.PABRIK)}
    d["_p"] = d["pabrik"].map(po)
    d["_l"] = d["label"].map({lb: i for i, lb in enumerate(semua_label())}).fillna(9999)
    return d.sort_values(["_p", "meja", "_l"]).drop(columns=["_p", "_l"]).reset_index(drop=True)


def stok_sebaran(sampai=None, dept=None):
    """DataFrame[label, lokasi, nama, stok, dept]: satu baris per (label, lokasi) — untuk 'CW53J ada di mana saja'. Foreman di urutan pertama."""
    sal, _ = saldo(sampai)
    baris = []
    for (lk, lb), n in sal.items():
        if n == 0 or not dept_cocok(lk, dept):
            continue
        baris.append({"label": lb, "lokasi": lk, "nama": lok_nama(lk), "stok": n, "dept": dept_lokasi(lk)})
    d = pd.DataFrame(baris, columns=["label", "lokasi", "nama", "stok", "dept"])
    if d.empty:
        return d
    po = {p: i for i, p in enumerate(label.PABRIK)}

    def _u(lk):
        if adalah_foreman(lk):
            return (0 if lk == FOREMAN else 1, 0, 0)
        p, m = _lok_pisah(lk)
        return (2, po.get(p, 99), int(m) if str(m).isdigit() else 999)
    d["_u"] = d["lokasi"].map(_u)
    d["_l"] = d["label"].map({lb: i for i, lb in enumerate(semua_label())}).fillna(9999)
    return d.sort_values(["_l", "_u"]).drop(columns=["_u", "_l"]).reset_index(drop=True)


def excel_stok(total, per_meja, sampai, sebaran=None):
    """Excel stok: total per label (kolom Total = Foreman + Meja, rumus) dan detail per meja."""
    import io

    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    sisi = Side(style="thin", color="B8C7DD")
    gar = Border(left=sisi, right=sisi, top=sisi, bottom=sisi)

    def kepala(ws, baris, judul, lebar):
        for i, t in enumerate(judul, 1):
            c = ws.cell(baris, i, t)
            c.font = Font(name="Arial", bold=True, color="FFFFFF", size=10)
            c.fill = PatternFill("solid", fgColor="1A5FC8")
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            c.border = gar
            ws.column_dimensions[chr(64 + i)].width = lebar[i - 1]
        ws.row_dimensions[baris].height = 30

    wb = Workbook()
    ws = wb.active
    ws.title = "Stok label"
    ws["A1"] = f"MONITORING STOK LABEL — per {sampai}"
    ws["A1"].font = Font(name="Arial", bold=True, size=13, color="0B3D91")
    ws["A2"] = "Total = stok foreman + stok di meja. Stok meja = diterima operator − pcs bagus SAP − label afkir (semua kategori) ± pemindahan."
    ws["A2"].font = Font(name="Arial", italic=True, size=9, color="5B7399")
    kepala(ws, 4, ["LABEL", "STOK FOREMAN", "STOK DI MEJA", "TOTAL"], [20, 16, 16, 16])
    for r, x in enumerate(total.itertuples(), 5):
        for i, v in enumerate([x.label, x.foreman, x.meja, f"=B{r}+C{r}"], 1):
            c = ws.cell(r, i, v)
            c.font = Font(name="Arial", size=10)
            c.border = gar
            if i > 1:
                c.number_format = "#,##0;[Red]-#,##0"
    ws.freeze_panes = "B5"
    w2 = wb.create_sheet("Per meja")
    kepala(w2, 1, ["PABRIK", "MEJA", "LABEL", "STOK"], [14, 10, 20, 14])
    for r, x in enumerate(per_meja.itertuples(), 2):
        for i, v in enumerate([x.pabrik, x.meja, x.label, x.stok], 1):
            c = w2.cell(r, i, v)
            c.font = Font(name="Arial", size=10)
            c.border = gar
            if i == 4:
                c.number_format = "#,##0;[Red]-#,##0"
    w2.freeze_panes = "A2"
    if sebaran is not None and len(sebaran):
        w3 = wb.create_sheet("Di mana saja")
        kepala(w3, 1, ["LABEL", "LOKASI", "DEPARTEMEN", "STOK"], [20, 26, 14, 14])
        for r, x in enumerate(sebaran.itertuples(), 2):
            for i, v in enumerate([x.label, x.nama, x.dept, x.stok], 1):
                c = w3.cell(r, i, v)
                c.font = Font(name="Arial", size=10)
                c.border = gar
                if i == 4:
                    c.number_format = "#,##0;[Red]-#,##0"
        w3.freeze_panes = "A2"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


# ---------------------------------------------------------------- Telusuri stok format "kelompok per posisi" (seperti Book1) + Check label Foreman
def _kunci_lok(lk):
    """Foreman dulu, lalu meja berurutan (pabrik, nomor)."""
    if adalah_foreman(lk):
        return (0, lk, 0)
    p, m = lk.split("|", 1)
    try:
        return (1, p, int(m))
    except ValueError:
        return (1, p, 9999)


def telusur_kelompok(rows):
    """rows = hasil transaksi_baris. Per tanggal: baris dikelompokkan per POSISI (Foreman, lalu tiap meja); di dalam posisi urut jam.
    Baris pertama posisi memuat STOK AWAL (0 tetap ditampilkan), baris berikutnya BALANCING (= sisa baris sebelumnya), STOK SISTEM hanya di baris TERAKHIR posisi.
    Posisi tanpa transaksi pada hari itu tidak tampil. SUMMARY per tanggal: IN = hanya masuk dari Packing / gudang konsumen (kat TERIMA);
    KOREKSI = koreksi/ADJUST + semua masuk-keluar lain yang tidak saling meniadakan (distribusi QC<->SK). Balance: awal + in - sap - afkir + koreksi = sistem.
    Return list dict(jenis 'baris'|'summary', tgl, lk, pertama, terakhir, awal, bal, masuk, keluar, sap, afkir, koreksi, sisa, sistem, pic, ket, jam, perkiraan, minus, fm)."""
    out = []
    for tg in sorted({r["tgl"] for r in rows}):
        g = [r for r in rows if r["tgl"] == tg]
        per = defaultdict(list)
        for r in g:
            per[r["lk"]].append(r)
        s_awal = s_in = s_sap = s_afk = s_kor = s_sis = 0
        for lk in sorted(per, key=_kunci_lok):
            rs = per[lk]
            for i, r in enumerate(rs):
                pertama, terakhir = i == 0, i == len(rs) - 1
                out.append(dict(jenis="baris", tgl=tg, lk=lk, pertama=pertama, terakhir=terakhir, awal=r["awal"] if pertama else None, bal=None if pertama else r["awal"],
                                masuk=r["masuk"], keluar=r["keluar"], sap=r["sap"], afkir=r["afkir"], koreksi=r["koreksi"], sisa=r["sisa"],
                                sistem=r["sisa"] if terakhir else None, pic=r["pic"], ket=r["ket"], jam=r["jam"], perkiraan=r["perkiraan"],
                                minus=r["sisa"] < 0, fm=adalah_foreman(lk)))
            s_awal += rs[0]["awal"]
            s_sis += rs[-1]["sisa"]
            for r in rs:
                if r["kat"] == "TERIMA":
                    s_in += r["masuk"] - r["keluar"]
                else:
                    s_kor += r["masuk"] - r["keluar"]
                s_sap += r["sap"]
                s_afk += r["afkir"]
                s_kor += r["koreksi"]
        out.append(dict(jenis="summary", tgl=tg, lk="SUMMARY", awal=s_awal, bal=None, masuk=s_in, keluar=None, sap=s_sap, afkir=s_afk, koreksi=s_kor, sisa=None, sistem=s_sis,
                        pic="", ket=f"{s_awal} + {s_in} − {s_sap} − {s_afk}" + (f" {'+' if s_kor >= 0 else '−'} {abs(s_kor)}" if s_kor else "") + f" = {s_sis}" + (" ✔" if s_awal + s_in - s_sap - s_afk + s_kor == s_sis else " ✘"),
                        jam="", perkiraan=False, minus=False, fm=False))
    return out


def foreman_hari(lb, tgl, dept):
    """Ringkasan Foreman (QC | SK) satu type pada satu tanggal: stok awal, in dari Packing/gudang, diterima/diberikan ke dept lain, kembali dari meja, keluar ke meja, koreksi, stok sistem + rincian transaksi."""
    fm = foreman_dept(dept)
    rows, base, bal = transaksi_baris(lb, tgl, tgl, lambda lk: lk == fm)
    o = dict(awal=int(base.get(fm, 0)), packing=0, distr_in=0, distr_out=0, kembali=0, keluar=0, koreksi=0, rows=rows)
    for r in rows:
        k = r["kat"]
        if k == "TERIMA":
            o["packing"] += r["masuk"] - r["keluar"]
        elif k == "DISTR_MASUK":
            o["distr_in"] += r["masuk"]
        elif k == "DISTR_KELUAR":
            o["distr_out"] += r["keluar"]
        elif r["grup"] == "KOREKSI":
            o["koreksi"] += r["koreksi"]
        elif r["masuk"] or r["keluar"]:
            o["kembali"] += r["masuk"]
            o["keluar"] += r["keluar"]
    o["sistem"] = int(bal.get(fm, o["awal"]))
    return o


def ekspor_xlsx(lb=None):
    """Excel untuk penelusuran: semua tabel stok mentah (hasil hitung/opname, diterima, distribusi, pindah, ke meja, riwayat, ...) sejak MULAI, plus
    sheet LEDGER (transaksi_baris per posisi) untuk type lb bila diberikan. Dipakai untuk melacak selisih stok."""
    import io
    out = io.BytesIO()
    tabel = ["label_hitung", "label_terima", "label_distribusi", "label_pindah", "label_meja", "label_pindahmeja", "label_pakaimeja", "label_bagimeja", "label_kosong", "label_riwayat"]
    with pd.ExcelWriter(out, engine="openpyxl") as w:
        for n in tabel:
            try:
                d = data.baca(n)
            except Exception as e:  # tabel belum ada
                d = pd.DataFrame({"galat": [str(e)]})
            if "tgl" in d.columns and len(d):
                d = d[d["tgl"].astype(str) >= MULAI]
            d.to_excel(w, sheet_name=n[:31], index=False)
        if lb:
            rows, base, bal = transaksi_baris(lb, MULAI, hari_ini())
            pd.DataFrame([{k: v for k, v in r.items() if k != "perkiraan"} for r in rows]).to_excel(w, sheet_name=f"LEDGER {lb}"[:31], index=False)
    return out.getvalue()
