"""Laporan RIWAYAT AFKIR BODY PROSES: karyawan x tanggal, Operation 105/110/115/120/107. Klik angka -> type, jumlah, jenis afkir."""
import calendar
import io
import re

import pandas as pd
import streamlit as st

from core import akses, logic
from core.ui import gaya_global

akses.butuh(akses.ADMIN, akses.FOREMAN)
gaya_global()
akses.bilah(tautan=akses.tautan_luar("laporan"))

NAMA_BULAN = ["", "Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September", "Oktober", "November", "Desember"]
OPS = [("105", "Perbaikan"), ("110", "Gerinda"), ("115", "Cek Ulang"), ("120", "TAP"), ("107", "Settingan")]  # urutan sesuai permintaan
NOP = dict(OPS)
URUT_BAGIAN = ["QC", "QC SK"]
st.markdown("""
<style>
.block-container{max-width:1240px}
.lp-judul{font-size:2rem;font-weight:800;color:#0b3d91;letter-spacing:.5px;margin:.2rem 0 0}
.lp-sub{color:#5b7399;font-size:14px;margin-bottom:.9rem}
[data-testid="stElementToolbar"] button[aria-label*="ownload"]{display:none!important}
@media (max-width:700px){.lp-judul{font-size:1.5rem}}
</style>
""", unsafe_allow_html=True)
st.markdown("<div class='lp-judul'>RIWAYAT AFKIR BODY PROSES</div><div class='lp-sub'>Jumlah body yang diafkirkan tiap karyawan di proses Perbaikan (105), Gerinda (110), "
            "Cek Ulang (115), TAP (120) dan Settingan (107), per tanggal kerja. Klik angka untuk melihat type dan jenis afkirnya.</div>", unsafe_allow_html=True)

hari = pd.Timestamp.now(tz="Asia/Jakarta")
daftar = [str(b) for b in pd.period_range("2026-11", hari.strftime("%Y-%m"), freq="M")][::-1]
bulan = st.selectbox("Bulan", daftar, format_func=lambda k: f"{NAMA_BULAN[int(k[5:])]} {k[:4]}", key="bp_bln")
PIL = ["Gabungan"] + [f"{o} {n}" for o, n in OPS]
pil = st.segmented_control("Operation", PIL, default="Gabungan", key="bp_op", label_visibility="collapsed") or "Gabungan"
op_pilih = None if pil == "Gabungan" else pil[:3]


def _f(v):
    return f"{int(v):,}".replace(",", ".")


@st.cache_data(ttl=60, show_spinner=False)
def _muat(b):
    """(baris afkir, op_utama, bagian). op_utama = Operation yang paling sering dikerjakan orang itu di SAP bulan itu (menentukan kelompoknya);
    bagian = QC / QC SK menurut file jadwal kerja (tabel bagian); bila belum ada di jadwal, memakai grup SAP."""
    h = logic.hasil_bulan(b)
    kosong = pd.DataFrame(columns=["key", "nama", "tgl", "op", "type", "jenis", "total"])
    if h.empty:
        return kosong, {}, {}
    h = h[h["op"].astype(str).str.strip().isin(NOP)].copy()
    h["op"] = h["op"].astype(str).str.strip()
    h["key"] = h["prn"].where(h["prn"].notna(), h["nama_sap"]).astype(str)
    h["nama"] = h["nama_sap"].astype(str).str.strip()
    kol = {}
    for c in h.columns:
        m = re.match(r"^SAP \| Afkir \(([^)]+)\)", str(c).strip())
        if m and not str(c).strip().endswith("- Total"):
            kol[c] = m.group(1).strip()
    if h.empty or not kol:
        return kosong, {}, {}
    cnt = h.groupby(["key", "op"]).size().reset_index(name="n")
    cnt["_u"] = cnt["op"].map(lambda o: [x for x, _ in OPS].index(o))
    utama = dict(zip(*[cnt.sort_values(["key", "n", "_u"], ascending=[True, False, True]).drop_duplicates("key")[c] for c in ("key", "op")]))
    try:
        ik = logic.info_karyawan()
        jad = {str(p_): bg for p_, bg in zip(ik["prn"], ik["bagian"]) if bg in URUT_BAGIAN}
    except Exception:
        jad = {}
    sap_bg = h.groupby("key")["grup"].agg(lambda x: "QC SK" if (x == "SK").sum() > (x != "SK").sum() else "QC").to_dict()
    bagian = {k_: jad.get(k_, sap_bg.get(k_, "QC")) for k_ in utama}
    num = pd.DataFrame({c: pd.to_numeric(h[c], errors="coerce").fillna(0) for c in kol})
    h["total"] = num.sum(axis=1).astype(int)
    h["jenis"] = [{kol[c]: int(v) for c, v in r.items() if v > 0} for r in num.to_dict("records")]
    h = h[h["total"] > 0]
    return h[["key", "nama", "tgl", "op", "type", "jenis", "total"]].copy(), utama, bagian


def _jenis_teks(daftar):
    t = {}
    for j in daftar:
        for k, v in j.items():
            t[k] = t.get(k, 0) + v
    return ", ".join(f"{k}({v})" for k, v in sorted(t.items(), key=lambda kv: (-kv[1], kv[0])))


df, OP_UTAMA, BAGIAN = _muat(bulan)
df = df.assign(bagian=df["key"].map(BAGIAN).fillna("QC"))
d = df if op_pilih is None else df[df["op"] == op_pilih]
if d.empty:
    st.info("Belum ada afkir body proses untuk pilihan ini.")
    st.stop()
jml = calendar.monthrange(int(bulan[:4]), int(bulan[5:]))[1]
orang = d.drop_duplicates("key")[["key", "nama", "bagian"]].copy()
orang["op_u"] = orang["key"].map(OP_UTAMA).fillna("107")
orang["_b"] = orang["bagian"].map(lambda x: URUT_BAGIAN.index(x) if x in URUT_BAGIAN else 9)
orang["_o"] = orang["op_u"].map(lambda o: [x for x, _ in OPS].index(o))
orang = orang.sort_values(["_b", "_o", "nama"])
pv = d.pivot_table(index="key", columns="tgl", values="total", aggfunc="sum", fill_value=0)
bagian_ada = [b_ for b_ in URUT_BAGIAN if b_ in set(orang["bagian"])]
kunci, nama_baris, rows = [], [], {}
nol = [0] * jml
for b_ in bagian_ada:
    ks = []
    for o_, n_o in OPS:
        grp = orang[(orang["bagian"] == b_) & (orang["op_u"] == o_)]
        if grp.empty:
            continue
        kunci.append(f"HDR|{b_}|{o_}")
        nama_baris.append(f"{b_} · {o_} {n_o.upper()}")
        rows[kunci[-1]] = nol
        for r in grp.itertuples():
            kunci.append(r.key)
            nama_baris.append(r.nama)
            ks.append(r.key)
            rows[r.key] = [int(pv.loc[r.key].get(f"{bulan}-{i:02d}", 0)) if r.key in pv.index else 0 for i in range(1, jml + 1)]
    if len(bagian_ada) > 1:
        kunci.append(f"SUB|{b_}")
        nama_baris.append(f"TOTAL {b_}")
        rows[f"SUB|{b_}"] = [sum(rows[k][i] for k in ks) for i in range(jml)]
kunci.append("TOTAL")
nama_baris.append("TOTAL")
rows["TOTAL"] = [sum(v[i] for k, v in rows.items() if not k.startswith(("SUB|", "HDR|"))) for i in range(jml)]
angka = pd.DataFrame({str(i + 1): [rows[k][i] for k in kunci] for i in range(jml)}, index=kunci)
angka["TOTAL"] = angka.sum(axis=1)
tam = angka.map(lambda v: "" if v == 0 else _f(v))
tam.insert(0, "KARYAWAN", nama_baris)
st.caption("Kolom = tanggal kerja. Angka bisa diklik; kolom TOTAL = jumlah sebulan. Urutan: QC lalu SK; di tiap bagian dikelompokkan menurut Operation utama di SAP (105 Perbaikan, 110 Gerinda, 115 Cek Ulang, 120 TAP, 107 Settingan), nama A-Z. QC/SK menurut jadwal kerja. "
           "Afkir dihitung dari data SAP (jumlah semua jenis afkir pada baris operation tersebut).")


def _gaya(x):
    g = pd.DataFrame("", index=x.index, columns=x.columns)
    g["KARYAWAN"] = "font-weight:800;color:#0b3d91"
    g["TOTAL"] = "font-weight:800;background-color:#eef4ff"
    for i, k_ in enumerate(kunci):
        if k_ == "TOTAL" or k_.startswith("SUB|"):
            g.iloc[i, :] = "font-weight:800;background-color:#eef4ff"
        elif k_.startswith("HDR|"):
            g.iloc[i, :] = "font-weight:800;color:#fff;background-color:#5b7fc7"
    return g


ev = st.dataframe(tam.style.apply(_gaya, axis=None), hide_index=True, width="stretch", height=min(48 + 35 * len(tam), 640),
                  on_select="rerun", selection_mode="single-cell", key="bp_grid",
                  column_config={"KARYAWAN": st.column_config.TextColumn("KARYAWAN", pinned=True, width="medium"),
                                 **{str(i): st.column_config.TextColumn(str(i), alignment="right", width=52) for i in range(1, jml + 1)},
                                 "TOTAL": st.column_config.TextColumn("TOTAL", alignment="right", width="small")})


@st.dialog("RINCIAN AFKIR BODY PROSES", width="large")
def _rinci(kn, tg):
    sub = d
    if kn.startswith("SUB|"):
        sub, nm = sub[sub["bagian"] == kn[4:]], f"Semua karyawan {kn[4:]}"
    elif kn == "TOTAL":
        nm = "Semua karyawan"
    else:
        sub = sub[sub["key"] == kn]
        nm = sub["nama"].iloc[0] if len(sub) else ""
    if tg:
        sub = sub[sub["tgl"] == tg]
    judul = f"{nm} · " + (f"{tg[8:]}-{tg[5:7]}-{tg[:4]}" if tg else f"{NAMA_BULAN[int(bulan[5:])]} {bulan[:4]}")
    st.markdown(f"<div style='font-size:1.25rem;font-weight:800;color:#0b3d91'>{judul}</div><div style='color:#5b7399'>{pil}</div>", unsafe_allow_html=True)
    grup_banyak = kn == "TOTAL" or kn.startswith("SUB|")
    kunci_g = (["nama"] if grup_banyak else []) + (["tgl"] if not tg else []) + ["op", "type"]
    rinci = []
    for k_, g in sub.groupby(kunci_g, sort=False):
        k_ = k_ if isinstance(k_, tuple) else (k_,)
        r = dict(zip(kunci_g, k_))
        r["JUMLAH"] = int(g["total"].sum())
        r["JENIS AFKIR"] = _jenis_teks(g["jenis"])
        rinci.append(r)
    if not rinci:
        st.info("Tidak ada data.")
        return
    t = pd.DataFrame(rinci)
    t["_o"] = t["op"].map(lambda o: [x for x, _ in OPS].index(o))
    t = t.sort_values((["nama"] if grup_banyak else []) + (["tgl"] if not tg else []) + ["_o", "type"])
    t["OP"] = t["op"] + " " + t["op"].map(NOP)
    if "tgl" in t:
        t["TANGGAL"] = t["tgl"].str[8:] + "-" + t["tgl"].str[5:7]
    t = t.rename(columns={"nama": "KARYAWAN", "type": "TYPE"})
    urut = [c for c in ["KARYAWAN", "TANGGAL", "OP", "TYPE", "JUMLAH", "JENIS AFKIR"] if c in t]
    tot = int(t["JUMLAH"].sum())
    t = t[urut].assign(JUMLAH=t["JUMLAH"].map(_f))
    st.dataframe(t, hide_index=True, width="stretch", height=min(62 + 36 * len(t), 480),
                 column_config={"JUMLAH": st.column_config.TextColumn("JUMLAH", alignment="right", width="small"),
                                "JENIS AFKIR": st.column_config.TextColumn("JENIS AFKIR", width="large")})
    st.caption(f"Total {_f(tot)} pcs. Contoh jenis afkir: YB(13) = jenis YB sebanyak 13 pcs.")


sel = (ev.selection.cells if ev and ev.selection else None) or []
if sel:
    bar, nm = sel[0]
    kn = kunci[int(bar)] if bar is not None and int(bar) < len(kunci) else None
    if kn and not kn.startswith("HDR|") and nm != "KARYAWAN" and nm in angka.columns and int(angka.loc[kn, nm]) > 0:  # sel kosong tidak membuka apa-apa
        tg = None if nm == "TOTAL" else f"{bulan}-{int(nm):02d}"
        tanda = (bulan, pil, kn, tg)
        if st.session_state.get("bp_buka") != tanda:
            st.session_state["bp_buka"] = tanda
            _rinci(kn, tg)
        elif st.button("🔍 Buka rincian pilihan ini", key="bp_lagi"):
            _rinci(kn, tg)
st.caption(f"Total afkir body proses ({pil}): {_f(angka.loc['TOTAL', 'TOTAL'])} pcs.")


def _excel_tampilan():
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    wb = Workbook()
    ws = wb.active
    ws.title = "Afkir body proses"
    kolom = ["KARYAWAN"] + [str(i) for i in range(1, jml + 1)] + ["TOTAL"]
    ws.append(kolom)
    for k_, n_ in zip(kunci, nama_baris):
        ws.append([n_] + [None if int(angka.loc[k_, c]) == 0 else int(angka.loc[k_, c]) for c in kolom[1:]])
    biru, abu = PatternFill("solid", fgColor="1A5FC8"), PatternFill("solid", fgColor="EEF4FF")
    for c in ws[1]:
        c.font, c.fill, c.alignment = Font(bold=True, color="FFFFFF", name="Arial"), biru, Alignment(horizontal="center")
    for i, k_ in enumerate(kunci, start=2):
        tebal = k_ == "TOTAL" or k_.startswith(("SUB|", "HDR|"))
        for c in ws[i]:
            c.font = Font(bold=tebal or c.column == 1 or c.column == len(kolom), name="Arial")
            if tebal or c.column == len(kolom):
                c.fill = abu
            if c.column > 1:
                c.alignment = Alignment(horizontal="right")
    ws.column_dimensions["A"].width = 30
    for i in range(2, len(kolom) + 1):
        ws.column_dimensions[ws.cell(1, i).column_letter].width = 7 if i < len(kolom) else 9
    ws.freeze_panes = "B2"
    ws.append([])
    ws.append([f"Afkir body proses · {pil} · {NAMA_BULAN[int(bulan[5:])]} {bulan[:4]} · satuan pcs"])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


st.download_button("⬇ Unduh Excel", _excel_tampilan(), file_name=f"afkir_body_proses_{(op_pilih or 'gabungan')}_{bulan}.xlsx",
                   mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
