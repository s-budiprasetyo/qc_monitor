"""Laporan AFKIR LABEL (pcs): type label x tanggal. Pilihan pabrik dan jenis afkir; klik angka -> siapa yang mengafkirkan."""
import calendar
import io

import pandas as pd
import streamlit as st

from core import akses, laporan, stok
from core.ui import gaya_global

akses.butuh(akses.ADMIN, akses.FOREMAN)
gaya_global()
akses.bilah(tautan=akses.tautan_luar("laporan"))

NAMA_BULAN = ["", "Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September", "Oktober", "November", "Desember"]
st.markdown("""
<style>
.block-container{max-width:1240px}
.lp-judul{font-size:2rem;font-weight:800;color:#0b3d91;letter-spacing:.5px;margin:.2rem 0 0}
.lp-sub{color:#5b7399;font-size:14px;margin-bottom:.9rem}
[data-testid="stElementToolbar"] button[aria-label*="ownload"]{display:none!important}
@media (max-width:700px){.lp-judul{font-size:1.5rem}}
</style>
""", unsafe_allow_html=True)
st.markdown("<div class='lp-judul'>AFKIR LABEL</div><div class='lp-sub'>Jumlah label yang diafkirkan per type label dan tanggal kerja, dalam pcs. "
            "Klik angka untuk melihat siapa yang mengafkirkan.</div>", unsafe_allow_html=True)

hari = pd.Timestamp.now(tz="Asia/Jakarta")
daftar = [str(b) for b in pd.period_range("2026-11", hari.strftime("%Y-%m"), freq="M")][::-1]
bulan = st.selectbox("Bulan", daftar, format_func=lambda k: f"{NAMA_BULAN[int(k[5:])]} {k[:4]}", key="kt_bln")
PAB = ["Pabrik 1", "Pabrik 2", "SK", "Gabungan"]
pab = st.segmented_control("Pabrik", PAB, default="Gabungan", key="kt_pab", label_visibility="collapsed") or "Gabungan"
LIHAT = st.segmented_control("Kolom pertama", ["Type label", "Karyawan"], default="Type label", key="kt_lihat", label_visibility="collapsed") or "Type label"
JN = {"Label Kotor": "kotor", "Label Lengket": "lengket", "Label Garis": "garis", "Proses": "proses", "Total": "total"}
pil = st.segmented_control("Tampilkan", list(JN), default="Label Kotor", key="kt_jenis", label_visibility="collapsed") or "Label Kotor"
kol = JN[pil]
NJ = {"lengket": "Lengket", "garis": "Garis", "kotor": "Kotor", "proses": "Proses"}
URUT_BAGIAN = ["QC", "QC SK"]


def _f(v):
    return f"{int(v):,}".replace(",", ".")


@st.cache_data(ttl=60, show_spinner=False)
def _muat(b):
    t = laporan.tabel(b)
    if t.empty:
        return t
    peta = stok._peta_meja()
    idx = stok._idx_meja(peta)

    def _p(r):
        lk = stok._meja_operator(peta, idx, r.prn, r.tgl, 3650)
        if lk:
            return stok._lok_pisah(lk)[0]
        return "QC SK" if r.bagian == "QC SK" else ""
    t = t.copy()
    t["pabrik"] = [_p(r) for r in t.itertuples()]
    t["total"] = t[["lengket", "garis", "kotor", "proses"]].sum(axis=1)
    return t[t["total"] > 0]


@st.cache_data(ttl=60, show_spinner=False)
def _type_utama(b):
    """Type label yang paling banyak diperiksa tiap karyawan (pcs bagus SAP, tanpa SNI): hanya acuan urutan baris, tidak ditampilkan."""
    x = laporan.pcs_bagus(b, True)
    if x.empty:
        return {}
    x = x[x["label"] != "SNI"].groupby(["prn", "label"])["bagus"].sum().reset_index().sort_values(["prn", "bagus"], ascending=[True, False]).drop_duplicates("prn")
    return {str(p_): str(l_) for p_, l_ in zip(x["prn"], x["label"])}


df = _muat(bulan)
if pab != "Gabungan":
    df = df[df["pabrik"] == ("QC SK" if pab == "SK" else pab)] if len(df) else df
if df.empty or int(df[kol].sum()) == 0:
    st.info("Belum ada afkir untuk pilihan ini.")
    st.stop()
d = df[df[kol] > 0]
jml = calendar.monthrange(int(bulan[:4]), int(bulan[5:]))[1]
KARY = LIHAT == "Karyawan"


NAMA_BAGIAN = {"QC": "QC", "QC SK": "SK"}


def _susun_blok(x, urut_tipe):
    """x = baris afkir (kolom proses > 0). Satu baris per (bagian, karyawan): orang yang punya afkir di QC dan di SK muncul di kedua kelompok."""
    x = x.assign(prn=x["prn"].astype(str))
    g = x.groupby(["bagian", "prn", "nama"], as_index=False)[kol].sum()
    g["_b"] = g["bagian"].map(lambda b_: URUT_BAGIAN.index(b_) if b_ in URUT_BAGIAN else len(URUT_BAGIAN))
    if urut_tipe is not None:
        g["_t"] = g["prn"].map(lambda p_: urut_tipe.get(p_, "~"))
        g = g.sort_values(["_b", "_t", "nama"])
    else:
        g = g.sort_values(["_b", kol, "nama"], ascending=[True, False, True])
    pv = x.pivot_table(index=["bagian", "prn"], columns="tgl", values=kol, aggfunc="sum", fill_value=0)
    kunci, nama, a = [], [], {}
    hari_ = [f"{bulan}-{i:02d}" for i in range(1, jml + 1)]
    for b_ in [b_ for b_ in dict.fromkeys(g["bagian"].tolist() if len(g) else []) if True]:
        gb = g[g["bagian"] == b_]
        isi = []
        for r in gb.itertuples():
            k_ = f"{b_}|{r.prn}"
            a[k_] = [int(pv.loc[(b_, r.prn)].get(t, 0)) for t in hari_]
            kunci.append(k_)
            nama.append(r.nama)
            isi.append(k_)
        k_ = f"SUB|{b_}"
        a[k_] = [sum(a[i_][j] for i_ in isi) for j in range(jml)]
        kunci.append(k_)
        nama.append(f"TOTAL {NAMA_BAGIAN.get(b_, b_)}")
    sub = [k_ for k_ in kunci if k_.startswith("SUB|")]
    a["TOTAL"] = [sum(a[k_][j] for k_ in sub) for j in range(jml)]
    kunci.append("TOTAL")
    nama.append("TOTAL")
    ang = pd.DataFrame({str(i + 1): [a[k_][i] for k_ in kunci] for i in range(jml)}, index=kunci)
    ang["TOTAL"] = ang.sum(axis=1)
    return kunci, nama, ang


def _grid_blok(judul, kunci, nama, ang, kunci_widget):
    st.markdown(f"<div style='margin:14px 0 4px;font-weight:800;font-size:15px;color:#0b3d91;letter-spacing:.02em'>{judul}</div>", unsafe_allow_html=True)
    tam = ang.map(lambda v: "" if v == 0 else _f(v))
    tam.insert(0, "KARYAWAN", nama)

    def gaya(x):
        g_ = pd.DataFrame("", index=x.index, columns=x.columns)
        g_["KARYAWAN"] = "font-weight:800;color:#0b3d91"
        g_["TOTAL"] = "font-weight:800;background-color:#eef4ff"
        for i_, k_ in enumerate(kunci):
            if k_ == "TOTAL" or k_.startswith("SUB|"):
                g_.iloc[i_, :] = "font-weight:800;background-color:#eef4ff"
        return g_
    return st.dataframe(tam.style.apply(gaya, axis=None), hide_index=True, width="stretch", height=min(48 + 35 * len(tam), 560),
                        on_select="rerun", selection_mode="single-cell", key=kunci_widget,
                        column_config={"KARYAWAN": st.column_config.TextColumn("KARYAWAN", pinned=True, width="medium"),
                                       **{str(i): st.column_config.TextColumn(str(i), alignment="right", width=52) for i in range(1, jml + 1)},
                                       "TOTAL": st.column_config.TextColumn("TOTAL", alignment="right", width="small")})


@st.dialog("RINCIAN AFKIR LABEL", width="large")
def _rinci_proses(blok, kn, tg, nama):
    sub = d[d["label"] == "SNI"] if blok == "SNI" else d[d["label"] != "SNI"]
    sub = sub.assign(prn=sub["prn"].astype(str))
    if kn.startswith("SUB|"):
        sub = sub[sub["bagian"] == kn[4:]]
        nm = f"Semua karyawan {NAMA_BAGIAN.get(kn[4:], kn[4:])}"
    elif kn == "TOTAL":
        nm = "Semua karyawan"
    else:
        b_, pr_ = kn.split("|", 1)
        sub = sub[(sub["bagian"] == b_) & (sub["prn"] == pr_)]
        nm = f"{nama} · {NAMA_BAGIAN.get(b_, b_)}"
    judul = f"{nm} · " + (f"{tg[8:]}-{tg[5:7]}-{tg[:4]}" if tg else f"{NAMA_BULAN[int(bulan[5:])]} {bulan[:4]}")
    st.markdown(f"<div style='font-size:1.25rem;font-weight:800;color:#0b3d91'>{judul}</div><div style='color:#5b7399'>{pil} ({'SNI' if blok == 'SNI' else 'type'}) · {pab}</div>", unsafe_allow_html=True)
    if tg:
        sub = sub[sub["tgl"] == tg]
    if kol == "total":
        j = pd.DataFrame({"JENIS AFKIR": [NJ[k] for k in NJ], "PCS": [int(sub[k].sum()) for k in NJ]})
        j = j[j["PCS"] > 0]
        j.loc[len(j)] = ["TOTAL", int(j["PCS"].sum())]
        st.dataframe(j.assign(PCS=j["PCS"].map(_f)), hide_index=True, width="stretch", column_config={"PCS": st.column_config.TextColumn("PCS", alignment="right")})
        st.caption("Untuk rincian per type, pilih jenis afkirnya (Label Kotor / Lengket / Garis / Proses).")
        return
    grup = ["label"] + (["nama", "bagian"] if kn == "TOTAL" or kn.startswith("SUB|") else []) + (["tgl"] if not tg else [])
    g = sub.groupby(grup)[kol].sum().reset_index()
    g = g[g[kol] > 0].sort_values(kol, ascending=False).rename(columns={"label": "TYPE", "nama": "KARYAWAN", "bagian": "BAGIAN", "tgl": "TANGGAL", kol: "PCS"})
    if "TANGGAL" in g:
        g["TANGGAL"] = g["TANGGAL"].str[8:] + "-" + g["TANGGAL"].str[5:7]
    tot = int(g["PCS"].sum())
    g["PCS"] = g["PCS"].map(_f)
    st.dataframe(g, hide_index=True, width="stretch", height=min(62 + 36 * len(g), 480),
                 column_config={"PCS": st.column_config.TextColumn("PCS", alignment="right", width="small")})
    st.caption(f"Total {_f(tot)} pcs ({len(g)} baris).")


def _excel_proses(blok_data):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    wb = Workbook()
    ws = wb.active
    ws.title = "Afkir per karyawan"
    kolom = ["KARYAWAN"] + [str(i) for i in range(1, jml + 1)] + ["TOTAL"]
    biru, abu = PatternFill("solid", fgColor="1A5FC8"), PatternFill("solid", fgColor="EEF4FF")
    _t = Side(style="thin")
    baris = 0
    for judul, kunci, nama, ang in blok_data:
        baris += 1
        ws.append([f"LAPORAN LABEL AFKIR {pil.upper().replace('LABEL ', '')} ({judul})\nBULAN {NAMA_BULAN[int(bulan[5:])].upper()} {bulan[:4]}" + ("" if str(pab).lower() == "gabungan" else f" · {pab.upper()}")])
        ws.merge_cells(start_row=baris, start_column=1, end_row=baris, end_column=len(kolom))
        ws.cell(baris, 1).font = Font(name="Calibri", size=18)
        ws.cell(baris, 1).alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.row_dimensions[baris].height = 52
        for c in range(1, len(kolom) + 1):
            ws.cell(baris, c).border = Border(left=_t if c == 1 else None, right=_t if c == len(kolom) else None, top=_t, bottom=_t)
        ws.append(kolom)
        baris += 1
        for c in ws[baris]:
            c.font, c.fill, c.alignment = Font(bold=True, color="FFFFFF", name="Arial"), biru, Alignment(horizontal="center")
        for k_, n_ in zip(kunci, nama):
            ws.append([n_] + [None if int(ang.loc[k_, c]) == 0 else int(ang.loc[k_, c]) for c in kolom[1:]])
            baris += 1
            tebal = k_ == "TOTAL" or k_.startswith("SUB|")
            for c in ws[baris]:
                c.font = Font(bold=tebal or c.column == 1 or c.column == len(kolom), name="Arial")
                if tebal or c.column == len(kolom):
                    c.fill = abu
                if c.column > 1:
                    c.alignment = Alignment(horizontal="right")
        ws.append([])
        baris += 1
    ws.column_dimensions["A"].width = 30
    for i in range(2, len(kolom) + 1):
        ws.column_dimensions[ws.cell(2, i).column_letter].width = 7 if i < len(kolom) else 9
    ws.freeze_panes = "B1"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


if KARY:
    utama = _type_utama(bulan)
    NAMA_JN = pil.upper().replace("LABEL ", "")
    blok_data = []
    for judul, mask, urut, wk in (("TYPE", d["label"] != "SNI", utama, "kt_grid_p_type"), ("SNI", d["label"] == "SNI", utama, "kt_grid_p_sni")):
        x = d[mask]
        if x.empty:
            st.markdown(f"<div style='margin:14px 0 4px;font-weight:800;font-size:15px;color:#0b3d91'>LAPORAN LABEL AFKIR {NAMA_JN} ({judul})</div>", unsafe_allow_html=True)
            st.info(f"Tidak ada afkir {pil.lower()} " + ("label type" if judul == "TYPE" else "label SNI") + " pada pilihan ini.")
            continue
        kunci, nama, ang = _susun_blok(x, urut)
        blok_data.append((judul, kunci, nama, ang))
        ev_ = _grid_blok(f"LAPORAN LABEL AFKIR {NAMA_JN} ({judul})", kunci, nama, ang, wk)
        sel_ = (ev_.selection.cells if ev_ and ev_.selection else None) or []
        if sel_:
            bar, nm = sel_[0]
            if nm != "KARYAWAN" and bar is not None and int(bar) < len(kunci) and int(ang.loc[kunci[int(bar)], nm]) > 0:
                kn = kunci[int(bar)]
                tg = None if nm == "TOTAL" else f"{bulan}-{int(nm):02d}"
                tanda = (bulan, pab, judul, kn, tg)
                if st.session_state.get("kt_buka_p") != tanda:
                    st.session_state["kt_buka_p"] = tanda
                    _rinci_proses(judul, kn, tg, nama[int(bar)])
                elif st.button("🔍 Buka rincian pilihan ini", key=f"kt_lagi_{judul}"):
                    _rinci_proses(judul, kn, tg, nama[int(bar)])
    st.caption("Kolom = tanggal kerja. Angka bisa diklik. Urutan: QC dulu lalu SK; karyawan yang mengafkirkan di QC dan di SK tampil di kedua kelompok. "
               "Afkir proses: bila foreman sudah menginput/memperbaiki datanya, yang tampil angka dari foreman; bila belum, diambil dari SAP (M + LA + LB + F, OP100). "
               + ("Pada tabel Total, rincian menampilkan jenis afkirnya. " if kol == "total" else "") + "Label SNI dipisah di blok bawah. Karyawan tanpa alamat meja tidak masuk tabel Pabrik 1/2/SK, hanya Gabungan.")
    if blok_data:
        st.download_button("⬇ Unduh Excel", _excel_proses(blok_data), file_name=f"afkir_label_karyawan_{kol}_{pab}_{bulan}.xlsx",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    st.stop()

if not KARY:
    tipe = sorted(d["label"].unique(), key=lambda x: (str(x) == "SNI", str(x)))
    kunci, nama_baris, judul_kol = list(tipe), list(tipe), "TYPE"
    pv = d.pivot_table(index="label", columns="tgl", values=kol, aggfunc="sum", fill_value=0).reindex(tipe, fill_value=0)
else:
    utama = _type_utama(bulan)
    orang = d.assign(prn=d["prn"].astype(str)).drop_duplicates("prn")[["prn", "nama", "bagian"]]
    orang["_b"] = orang["bagian"].map(lambda x: URUT_BAGIAN.index(x) if x in URUT_BAGIAN else len(URUT_BAGIAN))
    orang["_t"] = orang["prn"].map(lambda x: utama.get(x, "~"))
    orang = orang.sort_values(["_b", "_t", "nama"])
    pv = d.assign(prn=d["prn"].astype(str)).pivot_table(index="prn", columns="tgl", values=kol, aggfunc="sum", fill_value=0)
    kunci, nama_baris, judul_kol = [], [], "KARYAWAN"
    for bg_, grp in orang.groupby("_b", sort=True):
        for r in grp.itertuples():
            kunci.append(r.prn)
            nama_baris.append(r.nama)
    pv = pv.reindex(kunci, fill_value=0)
bagian_baris = {r.prn: r.bagian for r in orang.itertuples()} if KARY else {}
angka = pd.DataFrame({str(i): [int(pv.loc[t].get(f"{bulan}-{i:02d}", 0)) for t in kunci] for i in range(1, jml + 1)}, index=kunci)
angka["TOTAL"] = angka.sum(axis=1)
sub_baris = []
if KARY:  # subtotal per bagian bila ada lebih dari satu bagian
    bg_ada = [b_ for b_ in URUT_BAGIAN if b_ in set(bagian_baris.values())]
    if len(bg_ada) > 1:
        for b_ in bg_ada:
            ks = [k_ for k_ in kunci if bagian_baris[k_] == b_]
            sub_baris.append((b_, angka.loc[ks].sum()))
        # sisipkan subtotal setelah baris terakhir tiap bagian
        k2, n2, a2 = [], [], []
        for b_ in bg_ada:
            for k_, n_ in zip(kunci, nama_baris):
                if bagian_baris[k_] == b_:
                    k2.append(k_)
                    n2.append(n_)
            k2.append(f"SUB|{b_}")
            n2.append(f"TOTAL {b_}")
        for b_, tot_ in sub_baris:
            angka.loc[f"SUB|{b_}"] = tot_
        angka = angka.loc[k2]
        kunci, nama_baris = k2, n2
angka.loc["TOTAL"] = angka.loc[[k_ for k_ in kunci if not str(k_).startswith("SUB|")]].sum()
kunci = kunci + ["TOTAL"]
nama_baris = nama_baris + ["TOTAL"]
tam = angka.map(lambda v: "" if v == 0 else _f(v))
tam.insert(0, judul_kol, nama_baris)
st.caption("Kolom = tanggal kerja. Angka bisa diklik." + (" Pada tabel Total, rincian menampilkan jenis afkirnya." if kol == "total" else "")
           + (" Urutan: QC dulu lalu SK, di tiap bagian dikelompokkan menurut type yang paling banyak diperiksa." if KARY else ""))


def _gaya(x):
    g = pd.DataFrame("", index=x.index, columns=x.columns)
    g[judul_kol] = "font-weight:800;color:#0b3d91"
    g["TOTAL"] = "font-weight:800;background-color:#eef4ff"
    for i, k_ in enumerate(kunci):
        if k_ == "TOTAL" or str(k_).startswith("SUB|"):
            g.iloc[i, :] = "font-weight:800;background-color:#eef4ff"
    return g


ev = st.dataframe(tam.style.apply(_gaya, axis=None), hide_index=True, width="stretch", height=min(48 + 35 * len(tam), 640),
                  on_select="rerun", selection_mode="single-cell", key=f"kt_grid_{'k' if KARY else 't'}",
                  column_config={judul_kol: st.column_config.TextColumn(judul_kol, pinned=True, width="medium" if KARY else "small"),
                                 **{str(i): st.column_config.TextColumn(str(i), alignment="right", width=52) for i in range(1, jml + 1)},
                                 "TOTAL": st.column_config.TextColumn("TOTAL", alignment="right", width="small")})


@st.dialog("RINCIAN AFKIR LABEL", width="large")
def _rinci(kn, tg):
    """kn = type label (mode Type) atau prn / SUB|bagian / TOTAL (mode Karyawan)."""
    sub = d if kol != "total" else df
    if KARY:
        sub = sub.assign(prn=sub["prn"].astype(str))
        if kn.startswith("SUB|"):
            sub = sub[sub["bagian"] == kn[4:]]
            nm = f"Semua karyawan {kn[4:]}"
        elif kn == "TOTAL":
            nm = "Semua karyawan"
        else:
            sub = sub[sub["prn"] == kn]
            nm = sub["nama"].iloc[0] if len(sub) else ""
    else:
        nm = kn if kn != "TOTAL" else "Semua type"
        if kn != "TOTAL":
            sub = sub[sub["label"] == kn]
    judul = f"{nm} · " + (f"{tg[8:]}-{tg[5:7]}-{tg[:4]}" if tg else f"{NAMA_BULAN[int(bulan[5:])]} {bulan[:4]}")
    st.markdown(f"<div style='font-size:1.25rem;font-weight:800;color:#0b3d91'>{judul}</div><div style='color:#5b7399'>{pil} · {pab}</div>", unsafe_allow_html=True)
    if tg:
        sub = sub[sub["tgl"] == tg]
    if kol == "total":
        j = pd.DataFrame({"JENIS AFKIR": [NJ[k] for k in NJ], "PCS": [int(sub[k].sum()) for k in NJ]})
        j = j[j["PCS"] > 0]
        j.loc[len(j)] = ["TOTAL", int(j["PCS"].sum())]
        st.dataframe(j.assign(PCS=j["PCS"].map(_f)), hide_index=True, width="stretch",
                     column_config={"PCS": st.column_config.TextColumn("PCS", alignment="right")})
        st.caption("Untuk melihat rinciannya per type / karyawan, pilih jenis afkirnya (Label Kotor / Lengket / Garis / Proses).")
        return
    if KARY:
        grup = ["label"] + (["nama"] if kn in ("TOTAL",) or kn.startswith("SUB|") else []) + (["tgl"] if not tg else [])
        g = sub.groupby(grup)[kol].sum().reset_index()
        ren = {"label": "TYPE", "nama": "KARYAWAN", "tgl": "TANGGAL", kol: "PCS"}
    else:
        g = sub.groupby(["nama"] + (["label"] if kn == "TOTAL" else []) + (["tgl"] if not tg else []))[kol].sum().reset_index()
        ren = {"nama": "KARYAWAN", "label": "TYPE", "tgl": "TANGGAL", kol: "PCS"}
    g = g[g[kol] > 0].sort_values(kol, ascending=False).rename(columns=ren)
    if "TANGGAL" in g:
        g["TANGGAL"] = g["TANGGAL"].str[8:] + "-" + g["TANGGAL"].str[5:7]
    tot = int(g["PCS"].sum())
    g["PCS"] = g["PCS"].map(_f)
    st.dataframe(g, hide_index=True, width="stretch", height=min(62 + 36 * len(g), 480),
                 column_config={"PCS": st.column_config.TextColumn("PCS", alignment="right", width="small")})
    st.caption(f"Total {_f(tot)} pcs ({len(g)} baris).")


sel = (ev.selection.cells if ev and ev.selection else None) or []
if sel:
    bar, nm = sel[0]
    if nm != judul_kol and bar is not None and int(bar) < len(kunci):
        kn = kunci[int(bar)]
        tg = None if nm == "TOTAL" else f"{bulan}-{int(nm):02d}"
        tanda = (bulan, pab, kol, LIHAT, kn, tg)
        if st.session_state.get("kt_buka") != tanda:
            st.session_state["kt_buka"] = tanda
            _rinci(kn, tg)
        elif st.button("🔍 Buka rincian pilihan ini", key="kt_lagi"):
            _rinci(kn, tg)
st.caption(f"{'Jumlah' if kol == 'total' else 'Total ' + pil.lower()}: {_f(d[kol].sum()) if kol != 'total' else _f(df['total'].sum())} pcs. Label SNI dihitung sebagai type tersendiri. "
           "Afkir proses: bila foreman sudah menginput/memperbaiki datanya, yang tampil angka dari foreman; bila belum, diambil dari SAP (M + LA + LB + F, OP100). Karyawan tanpa alamat meja tidak masuk tabel Pabrik 1/2/SK, hanya Gabungan.")


def _excel_tampilan():
    """Excel sama dengan yang tampil di layar: judul kolom pertama, tanggal, TOTAL; angka kosong bila 0."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    wb = Workbook()
    ws = wb.active
    ws.title = ("Afkir per karyawan" if KARY else "Afkir per type")[:31]
    kolom = [judul_kol] + [str(i) for i in range(1, jml + 1)] + ["TOTAL"]
    ws.append([f"LAPORAN LABEL AFKIR {pil.upper().replace('LABEL ', '')}{'' if KARY else ' PER TYPE'}\nBULAN {NAMA_BULAN[int(bulan[5:])].upper()} {bulan[:4]}" + ("" if str(pab).lower() == "gabungan" else f" · {str(pab).upper()}")])
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(kolom))
    from openpyxl.styles import Border, Side
    _t = Side(style="thin")
    ws["A1"].font = Font(name="Calibri", size=20)
    ws["A1"].alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for c in range(1, len(kolom) + 1):
        ws.cell(1, c).border = Border(left=_t if c == 1 else None, right=_t if c == len(kolom) else None, top=_t, bottom=_t)
    ws.row_dimensions[1].height = 56
    ws.append(kolom)
    for k_, n_ in zip(kunci, nama_baris):
        ws.append([n_] + [None if int(angka.loc[k_, c]) == 0 else int(angka.loc[k_, c]) for c in kolom[1:]])
    biru, abu = PatternFill("solid", fgColor="1A5FC8"), PatternFill("solid", fgColor="EEF4FF")
    for c in ws[2]:
        c.font, c.fill, c.alignment = Font(bold=True, color="FFFFFF", name="Arial"), biru, Alignment(horizontal="center")
    for i, k_ in enumerate(kunci, start=3):
        tebal = k_ == "TOTAL" or str(k_).startswith("SUB|")
        for c in ws[i]:
            c.font = Font(bold=tebal or c.column == 1 or c.column == len(kolom), name="Arial")
            if tebal or c.column == len(kolom):
                c.fill = abu
            if c.column > 1:
                c.alignment = Alignment(horizontal="right")
    ws.column_dimensions["A"].width = 30 if KARY else 14
    for i in range(2, len(kolom) + 1):
        ws.column_dimensions[ws.cell(2, i).column_letter].width = 7 if i < len(kolom) else 9
    ws.freeze_panes = "B3"
    ws.append([])
    ws.append([f"{pil} · {pab} · {NAMA_BULAN[int(bulan[5:])]} {bulan[:4]} · satuan pcs"])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


st.download_button("⬇ Unduh Excel", _excel_tampilan(), file_name=f"afkir_label_{'karyawan' if KARY else 'type'}_{kol}_{pab}_{bulan}.xlsx",
                   mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
