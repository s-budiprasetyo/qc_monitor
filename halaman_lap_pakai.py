"""Laporan bulanan REKAPAN PEMAKAIAN LABEL QC & SK (kolom E–U format file REKAPAN) + unduh Excel (satu bulan / setahun)."""
from datetime import datetime

import pandas as pd
import streamlit as st

from core import akses, data, rekap_pakai as R
from core.ui import gaya_global

akses.butuh(akses.ADMIN, akses.FOREMAN)
gaya_global()
akses.bilah(tautan=akses.tautan_luar("laporan"))

st.markdown("""
<style>
.block-container{max-width:1500px}
.lp-judul{font-size:2rem;font-weight:800;color:#0b3d91;letter-spacing:.5px;margin:.2rem 0 0}
.lp-sub{color:#5b7399;font-size:14px;margin-bottom:.9rem}
.peringatan{background:#fff7e0;border:1px solid #f0d88a;border-radius:12px;padding:10px 14px;font-size:13px;color:#6b5200;margin:.4rem 0}
table.rp{border-collapse:collapse;font-size:12.5px;width:100%}
table.rp th{background:#1a5fc8;color:#fff;padding:6px 7px;border:1px solid #b8c7dd;text-align:center;font-size:11.5px;position:sticky;top:0;z-index:3}
table.rp td{padding:4px 7px;border:1px solid #d6e0ef;text-align:right;white-space:nowrap}
table.rp td.t{text-align:left;font-weight:700;position:sticky;left:0;background:#fff;z-index:1}
table.rp td.n{text-align:center;color:#7b8fb0}
table.rp tr.ce7 td{background:#fff9e5}
table.rp tr.sni td{background:#fff7ec;color:#7a5a1e}
table.rp tr.tot td{background:#eaf3ff;font-weight:800;color:#0b3d91}
table.rp td.m{color:#c00000;font-weight:800}
.bungkus{overflow:auto;max-height:640px;border:1px solid #d6e4f8;border-radius:10px}
@media (max-width:700px){.lp-judul{font-size:1.5rem}}
</style>
""", unsafe_allow_html=True)

hari_ini = datetime.now(data.WIB).date()
st.markdown("<div class='lp-judul'>REKAPAN PEMAKAIAN LABEL</div><div class='lp-sub'>Laporan bulanan pemakaian label QC TK & SK. "
            "Stok sistem = (stok bulan lalu + pengambilan) − (bagus OP100 + afkir proses + lengket + kotor + garis).</div>", unsafe_allow_html=True)

c1, c2, c3 = st.columns([1, 1, 2.2], vertical_alignment="bottom")
tahun = c1.selectbox("Tahun", list(range(hari_ini.year, 2025, -1)), key="rp_th")
bulan_n = c2.selectbox("Bulan", range(1, 13), index=hari_ini.month - 1 if tahun == hari_ini.year else 11, format_func=lambda m: R.NAMA_BULAN[m], key="rp_bl")
dept_pil = c3.segmented_control("Departemen", ["QC", "SK", "Gabungan QC + SK"], default="QC", key="rp_dept", label_visibility="collapsed") or "QC"
dept = {"QC": "QC", "SK": "SK"}.get(dept_pil, "GAB")
bulan = f"{tahun}-{bulan_n:02d}"


@st.cache_data(ttl=60, show_spinner="Menghitung…")
def _muat(b, d, versi, hari=None):
    df, cat = R.data_bulan(b, d, list(hari) if hari else None)
    return R.hitung(df), cat


def _sidik_rencana(b):
    """Tanda data rencana produksi (file + waktu upload) dibaca LANGSUNG dari penyimpanan, agar cache laporan ikut kedaluwarsa begitu ada upload baru."""
    from core import rencana
    try:
        t = data.baca_segar("rencana_qc")
        t = t[t["bulan"] == b] if len(t) else t
        return tuple(sorted({(str(r.pabrik), str(r.dept), str(r.file), str(r.waktu)) for r in t.itertuples()}))
    except Exception:
        return ()


# minggu = Sabtu–Jumat (sama dengan kolom Minggu I–V file rencana produksi); boleh dicentang beberapa, tanpa centang = sebulan penuh
_mg = [n for n in range(1, 6) if R.minggu_hari(n, bulan)]
mc = st.columns([.9] + [1.15] * len(_mg) + [max(.2, 3.4 - 1.15 * len(_mg))], vertical_alignment="center")
mc[0].markdown("**Minggu**")
pilih = []
for i, n in enumerate(_mg):
    hh = R.minggu_hari(n, bulan)
    rng_ = f"{hh[0]}" if len(hh) == 1 else f"{hh[0]}–{hh[-1]}"
    if mc[i + 1].checkbox(f"{n} ({rng_})", key=f"rp_mg{n}_{bulan}"):
        pilih.append(n)
_tv = st.segmented_control("Tampilan", ["Ringkas", "Lengkap"], default="Lengkap", key="rp_tampil", help="Ringkas: tanpa Perbaikan, Gerinda, Cek Ulang, TAP & TAD, Setting CR. Total rusak & % afkir hanya dari afkir proses + lengket + kotor + garis. Excel mengikuti pilihan ini.") or "Lengkap"
ringkas = _tv == "Ringkas"
hari = sorted(d for n in pilih for d in R.minggu_hari(n, bulan)) or None
if hari:
    st.caption("Periode: minggu " + " + ".join(map(str, pilih)) + f". Rencana, pengambilan, bagus, dan afkir = jumlah tanggal yang dicentang. "
               f"STOK AWAL = stok sistem akhir tanggal {hari[0] - 1 if hari[0] > 1 else 'akhir bulan lalu'} (sudah memuat adjust opname), bukan dijumlah. Stok sistem akhir periode (= stok awal + pengambilan − bagus − afkir) dan stok akhir aktual hasil hitung ada di Excel; stok body hanya di laporan sebulan penuh.")
    if len(pilih) > 1 and pilih != list(range(pilih[0], pilih[-1] + 1)):
        st.caption("Minggu yang dicentang tidak berurutan: kolom STOK tetap stok akhir minggu terakhir, sehingga tidak lagi sama dengan stok awal + pengambilan − pemakaian.")

riw = R.riwayat()
if bulan in riw and dept == "GAB":  # bulan sebelum aplikasi berjalan: angka dari file REKAPAN lama
    isi = pd.DataFrame(0, index=R.NAMA + [R.SNI], columns=R.KOLOM_ANGKA, dtype=float)
    for n, v in riw[bulan].items():
        if n in isi.index:
            for c in R.KOLOM_ANGKA:
                isi.loc[n, c] = v.get(c, 0)
    df, cat = R.hitung(isi), ["Angka dari file REKAPAN lama (gabungan QC + SK)."]
elif bulan in riw:
    df, cat = None, ["Bulan ini terjadi sebelum aplikasi dipakai: hanya tersedia sebagai Gabungan QC + SK (dari file REKAPAN lama)."]
else:
    df, cat = _muat(bulan, dept, (data.versi(), _sidik_rencana(bulan)), tuple(hari) if hari else None)
    _sid = _sidik_rencana(bulan)
    _ds = {"QC": ("QC",), "SK": ("SK-FF", "SK-RF"), "GAB": ("QC", "SK-FF", "SK-RF")}[dept]
    _f_ = [x for x in _sid if x[1] in _ds]
    if _f_:
        st.caption("Rencana produksi dipakai: " + " · ".join(f"{x[1]} pabrik {x[0]}: {x[2]} ({x[3]})" for x in _f_))

if cat:
    st.markdown("<div class='peringatan'>" + "<br>".join("• " + t for t in cat) + "</div>", unsafe_allow_html=True)

KOLOM = [("E", "NO"), ("F", "TYPE"), ("G", "RENCANA<br>PRODUKSI"), ("H", f"STOK<br>{R.NAMA_BULAN[int(R.bulan_sebelum(bulan)[5:])].upper()}" if not hari else "STOK AWAL<br>PERIODE"), ("I", "PENGAMBILAN<br>(BKB)"),
         ("J", "BAGUS<br>OP100"), ("K", "AFKIR<br>PROSES"), ("L", "LENGKET"), ("M", "KOTOR"), ("N", "GARIS"), ("O", "PERBAIKAN"), ("P", "GERINDA"),
         ("Q", "CEK<br>ULANG"), ("R", "TAP &<br>TAD"), ("S", "SETTING<br>CR"), ("T", "TOTAL<br>RUSAK"), ("U", "% AFKIR")]


def _f(x):
    return "-" if not x else f"{int(x):,}".replace(",", ".")


def _tabel(d):
    h = "<table class='rp'><tr>" + "".join(f"<th>{t}</th>" for _, t in KOLOM) + "</tr>"

    def baris(n, no, kelas):
        x = d.loc[n]
        sel = f"<td class='n'>{no}</td><td class='t'>{n}</td>"
        for c, _ in KOLOM[2:-1]:
            sel += f"<td>{_f(x[c])}</td>"
        pct = f"{x['U'] * 100:.1f}%".replace(".", ",") if x["J"] else "-"
        return f"<tr class='{kelas}'>{sel}<td>{pct}</td></tr>"
    for i, n in enumerate(R.NAMA):
        h += baris(n, i + 1, "ce7" if n == "CE7" else "")
    t = R.total(d)
    h += ("<tr class='tot'><td class='n' colspan='2'>TOTAL</td>" + "".join(f"<td>{_f(t[c])}</td>" for c, _ in KOLOM[2:-1])
          + f"<td>{(f'{t[chr(85)] * 100:.1f}%'.replace('.', ',') if t['J'] else '-')}</td></tr>")
    h += baris(R.SNI, 47, "sni")
    # total label sebenarnya (type + SNI): inilah angka yang sama dengan TOTAL QC / TOTAL QC SK di laporan Afkir Label per karyawan
    afk = ("K", "L", "M", "N", "O", "P", "Q", "R", "S", "T")
    h += ("<tr class='tot'><td class='n' colspan='2'>TOTAL + SNI</td>"
          + "".join(f"<td>{_f(t[c] + d.loc[R.SNI, c]) if c in afk else ''}</td>" for c, _ in KOLOM[2:-1]) + "<td></td></tr>")
    return h + "</table>"


if df is None:
    st.stop()
if ringkas:
    KOLOM = [k for k in KOLOM if k[0] not in R.KOL_TERSEMBUNYI]
    df = df.copy()
    df["T"] = df[["K", "L", "M", "N"]].sum(axis=1)
    df["U"] = [t / j if j else 0 for t, j in zip(df["T"], df["J"])]


def _tabel_klik(d):
    """Tabel interaktif: klik angka afkir (kolom AFKIR PROSES sampai SETTING CR) membuka rincian tanggal / type / PIC."""
    _pendek = {"RENCANA PRODUKSI": "RENCANA", "PENGAMBILAN (BKB)": "BKB", "TOTAL RUSAK": "TOTAL"}
    kolom = [(c, _pendek.get(t.replace("<br>", " "), t.replace("<br>", " "))) for c, t in KOLOM]
    t = R.total(d)
    pet, baris = [], []  # pet: (kode baris | None, kelas)

    def tambah(n, no, kelas):
        x = d.loc[n]
        r = {"TYPE": n}
        for c, tt in kolom[2:-1]:
            r[tt] = _f(x[c])
        r[kolom[-1][1]] = f"{x['U'] * 100:.1f}%".replace(".", ",") if x["J"] else "-"
        baris.append(r)
        pet.append((n, kelas))
    for i, n in enumerate(R.NAMA):
        tambah(n, i + 1, "ce7" if n == "CE7" else "")
    r = {"TYPE": "TOTAL"}
    for c, tt in kolom[2:-1]:
        r[tt] = _f(t[c])
    r[kolom[-1][1]] = f"{t['U'] * 100:.1f}%".replace(".", ",") if t["J"] else "-"
    baris.append(r)
    pet.append((None, "tot"))
    tambah(R.SNI, 47, "sni")
    afk = ("K", "L", "M", "N", "O", "P", "Q", "R", "S", "T")
    r = {"TYPE": "TOTAL + SNI"}
    for c, tt in kolom[2:-1]:
        r[tt] = _f(t[c] + d.loc[R.SNI, c]) if c in afk else ""
    r[kolom[-1][1]] = ""
    baris.append(r)
    pet.append((None, "tot"))
    tb = pd.DataFrame(baris)
    warna = {"ce7": "background-color:#fff9e5", "sni": "background-color:#fff7ec;color:#7a5a1e", "tot": "background-color:#eaf3ff;font-weight:800;color:#0b3d91"}
    gaya = pd.DataFrame([[warna.get(k, "")] * len(tb.columns) for _, k in pet], columns=tb.columns)
    klik = {tt: c for c, tt in kolom if c in ("K", "L", "M", "N", "O", "P", "Q", "R", "S")}
    for tt in klik:  # angka yang bisa diklik: biru
        for i, (n, _) in enumerate(pet):
            if n and tb.loc[i, tt] != "-":
                gaya.loc[i, tt] += ";color:#1a5fc8;font-weight:700;text-decoration:underline"
    ang = {tt: st.column_config.TextColumn(tt, alignment="right", width=max(58, 8 * len(tt) + 26)) for _, tt in kolom[2:]}
    ev = st.dataframe(tb.style.apply(lambda _: gaya, axis=None), hide_index=True, width="stretch", height=640, row_height=30,
                      on_select="rerun", selection_mode="single-cell", key=f"rp_tb_{st.session_state.get('rp_tbn', 0)}",
                      column_config={"TYPE": st.column_config.TextColumn("TYPE", pinned=True, width=96), **ang})
    cells = list(getattr(ev.selection, "cells", []) or [])
    if cells:
        bi, kn = cells[0]
        if kn in klik and 0 <= bi < len(pet) and pet[bi][0] and tb.loc[bi, kn] != "-":
            st.session_state["rp_tbn"] = st.session_state.get("rp_tbn", 0) + 1  # kosongkan pilihan agar sel yang sama bisa diklik lagi
            _dlg_rincian(klik[kn], kn, pet[bi][0], int(d.loc[pet[bi][0], klik[kn]]))


@st.dialog("RINCIAN AFKIR", width="large")
def _dlg_rincian(kode, judul, nama, nilai):
    jd = judul
    st.markdown(f"**{jd}** · **{nama}** · {dept_pil}" + (f" · minggu {'+'.join(map(str, pilih))}" if hari else f" · {R.NAMA_BULAN[bulan_n]} {tahun}"))
    det = R.rincian(bulan, dept, hari, kode, nama)
    tot = int(det["pcs"].sum()) if len(det) else 0
    if not len(det):
        st.info("Tidak ada rincian kejadian untuk angka ini.")
        return
    st.markdown(f"Total rincian **{tot:,} pcs** dari {len(det)} baris".replace(",", "."))
    if tot != nilai:
        st.caption(f"Angka di tabel {nilai:,} pcs; selisih terjadi bila angka afkir proses dikoreksi foreman (angka foreman dipakai di tabel) atau pembulatan.".replace(",", "."))
    tp = det.copy()
    tp["tgl"] = [f"{str(x)[8:10]}/{str(x)[5:7]}" for x in tp["tgl"]]
    kol_ = {"tgl": "TANGGAL", "dept": "DEPT", "type": "TYPE", "pic": "PIC", "lokasi": "LOKASI", "pcs": "PCS"}
    if dept != "GAB":
        tp = tp.drop(columns=["dept"])
    tp = tp.rename(columns=kol_)
    st.dataframe(tp, hide_index=True, width="stretch", height=min(420, 38 + 35 * len(tp)),
                 column_config={"PCS": st.column_config.NumberColumn("PCS", format="%d", width=70), "TANGGAL": st.column_config.TextColumn("TANGGAL", width=80), "LOKASI": st.column_config.TextColumn("LOKASI", width=90)})
    st.caption("Per tanggal kerja (Transaction Date), type, dan PIC. LOKASI: M2.P1 = Meja 2 Pabrik 1, M2.SK = Meja 2 QC SK (dari input foreman); OP105 dst = operasi SAP (.SK = QC SK); SAP = belum ada input foreman.")


_tabel_klik(df)
st.caption("Klik angka biru (kolom Afkir Proses sampai Setting CR) untuk melihat tanggal, type, dan PIC kejadiannya.")
st.caption("Baris CE7 = CE7 + semua warna. Baris SNI = jumlah semua type CW kecuali CW52J. TOTAL tidak memuat baris SNI; baris TOTAL + SNI = jumlah label afkir sebenarnya (type + label SNI), sama dengan TOTAL QC (atau TOTAL QC SK) pada laporan Afkir Label per karyawan. "
           "Stok sistem dan stok akhir aktual (kolom X, Y) serta stok body (AG–AM) ada di file Excel.")

st.markdown("**Unduh Excel**")
d1, d2 = st.columns([1.2, 2.8], vertical_alignment="bottom")
periode = d1.segmented_control("Periode", ["Bulan ini saja", f"Semua bulan {tahun}"], default="Bulan ini saja", key="rp_per", label_visibility="collapsed") or "Bulan ini saja"
setahun = periode != "Bulan ini saja"
_hx = None if setahun else hari
_per = ("minggu " + "+".join(map(str, pilih))) if (_hx and pilih) else None
kunci = f"rp_x_{bulan}_{dept}_{int(setahun)}_{int(ringkas)}_{'-'.join(map(str, pilih)) if _hx else 'all'}"
if d2.button("Siapkan file Excel", key="rp_siap"):
    from core import rekap_pakai_xlsx as X
    with st.spinner("Menyusun Excel…"):
        st.session_state[kunci] = X.bytes_xlsx(bulan, dept, setahun, _hx, _per, ringkas)
if st.session_state.get(kunci):
    nama = f"REKAPAN_PEMAKAIAN_LABEL_{dept}_{tahun if setahun else bulan}{('_minggu' + '-'.join(map(str, pilih))) if _hx else ''}{'_ringkas' if ringkas else ''}.xlsx"
    st.download_button("⬇ Unduh Excel", st.session_state[kunci], file_name=nama,
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", key="rp_unduh")
    if setahun and dept != "GAB":
        st.caption("Bulan sebelum aplikasi dipakai (Januari–Oktober) hanya tersedia untuk Gabungan QC + SK, jadi tidak ikut di file ini.")
