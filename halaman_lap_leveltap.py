"""Laporan LEVEL TAP (Proyek 4): meniru sheet REPORT TAP (catatan hasil tes air panas) per bulan. Angka Afkir dan Level bisa diklik."""
import io
from datetime import datetime

import pandas as pd
import streamlit as st

from core import akses, data, leveltap as L, rekap_pakai as R
from core.ui import gaya_global

akses.butuh(akses.ADMIN, akses.FOREMAN)
gaya_global()
akses.bilah(tautan=akses.tautan_luar("laporan"))

st.markdown("""
<style>
.block-container{max-width:1300px}
.lt-judul{font-size:2rem;font-weight:800;color:#0b3d91;letter-spacing:.5px;margin:.2rem 0 0}
.lt-sub{color:#5b7399;font-size:14px;margin-bottom:.9rem}
table.lt{border-collapse:collapse;width:100%;font-size:13px;background:#fff}
table.lt th{background:#1f4e79;color:#fff;border:1px solid #9fb3cc;padding:5px 8px;text-align:center;font-size:12px}
table.lt td{border:1px solid #b9c6d8;padding:4px 8px;text-align:right;white-space:nowrap}
table.lt td.c{text-align:center}
table.lt td.tp{text-align:left;vertical-align:middle;font-weight:800;font-size:14px;padding-left:12px;color:#0b3d91;background:#f4f8fd;min-width:96px}
table.lt tr.lalu td{color:#6b7f9e;background:#fafcff}
table.lt tr.tot td{background:#eaf1f9;font-weight:800}
table.lt td.kt{text-align:left;white-space:normal;font-size:11.5px;color:#5b6b82;min-width:150px}
.lt-lv{display:inline-block;min-width:28px;text-align:center;border-radius:12px;padding:1px 7px;color:#fff;font-weight:700;font-size:12px}
.lt-l1{background:#8a8f98}.lt-l2{background:#2e86c1}.lt-l3{background:#1e8449}.lt-l4{background:#d68910}.lt-l5{background:#c0392b}
.lt-k{color:#0b5cad;text-decoration:underline;font-weight:700;cursor:pointer;background:#e8f1fb;border-radius:4px;padding:0 5px}
.lt-k:hover{background:#cfe3f8}
.lt-wrap{overflow-x:auto;border:1px solid #d6e4f8;border-radius:10px}
.st-key-lt_sembunyi{position:absolute;left:-9999px;top:0;height:0;overflow:hidden}
@media (max-width:700px){.lt-judul{font-size:1.5rem}table.lt{font-size:11.5px}table.lt td,table.lt th{padding:3px 5px}table.lt td.kt{min-width:110px}}
</style>
""", unsafe_allow_html=True)

hari_ini = datetime.now(data.WIB).date()
st.markdown("<div class='lt-judul'>LAPORAN LEVEL TAP</div><div class='lt-sub'>Catatan hasil tes air panas (TAP) per type: Rencana/Kirim dari Budomari, "
            "Rencana/Hasil/Afkir dari SAP lokasi QC OP120. Angka biru bisa diklik.</div>", unsafe_allow_html=True)

ba = L.bulan_tampil()
if not ba:
    st.info("Saldo awal Level TAP belum diisi. Admin: halaman Upload Admin → bagian Level TAP (Proyek 4) → Saldo awal.")
    st.stop()
now_b = f"{hari_ini.year}-{hari_ini.month:02d}"
daftar, b_ = [], ba
while b_ <= now_b:
    daftar.append(b_); b_ = L.bulan_sesudah(b_)
bulan = st.selectbox("Bulan", daftar[::-1], format_func=lambda b: f"{R.NAMA_BULAN[int(b[5:])]} {b[:4]}", key="lt_bulan")


@st.cache_data(ttl=60, show_spinner="Menghitung…")
def _muat(b, versi):
    return L.laporan(b)


@st.cache_data(ttl=60, show_spinner=False)
def _rinci(tipe, b, mg, versi):
    return L.rincian_afkir(tipe, b, mg)


@st.cache_data(ttl=60, show_spinner=False)
def _riwayat(tipe, b, versi):
    return L.riwayat_harian(tipe, b)


V = data.versi()
lap = _muat(bulan, V)
if not lap["ok"]:
    st.warning(lap["pesan"])
    st.stop()
baris = lap["baris"]
NM = R.NAMA_BULAN[int(bulan[5:])]


def _f(v):
    return f"{int(v):,}".replace(",", ".")


def _lv(n):
    return f"<span class='lt-lv lt-l{n}'>L{n}</span>"


def _kunci(tipe, mg, jenis):  # mg: 1..5 minggu, 0 = TOTAL
    return f"{jenis}|{tipe}|{mg}"


# daftar sel yang bisa diklik -> tombol tersembunyi (dihubungkan lewat JavaScript kecil di tabel)
sel = []
for t in L.TYPES:
    for mg in range(0, 6):
        sel.append(("a", t, mg))
    sel.append(("l", t, 0))
with st.container(key="lt_sembunyi"):
    for i, (j, t, mg) in enumerate(sel):
        if st.button(f"{j}{t}{mg}", key=f"ltb_{i}"):
            st.session_state["lt_buka"] = (j, t, mg)
idx = {s: i for i, s in enumerate(sel)}

h = ["<div class='lt-wrap'><table class='lt'><tr><th rowspan=2>TYPE</th><th rowspan=2>MINGGU</th><th>RENCANA</th><th>KIRIM</th><th>RENCANA</th>"
     "<th>HASIL</th><th rowspan=2>AFKIR</th><th rowspan=2>LEVEL</th><th rowspan=2>KETERANGAN</th></tr><tr><th>BAGUS</th><th>GUDANG</th><th>TAP</th><th>TAP</th></tr>"]
for t in L.TYPES:
    d = baris[t]
    la = d["lalu"]
    h.append(f"<tr class='lalu'><td class='tp' rowspan='6'>{t}</td><td class='c'>Bln. LALU</td><td>{_f(la[0])}</td><td>{_f(la[1])}</td><td>{_f(la[2])}</td>"
             f"<td>{_f(la[3])}</td><td>{_f(la[4])}</td><td class='c'>{_lv(la[5])}</td><td class='kt'></td></tr>")
    for i, w in enumerate(d["minggu"]):
        if w["kosong"]:
            h.append(f"<tr><td class='c'>{L.ROMAWI[i]}</td><td></td><td></td><td></td><td></td><td></td><td class='c'>{_lv(w['level'])}</td><td class='kt'></td></tr>")
            continue
        h.append(f"<tr><td class='c'>{L.ROMAWI[i]}</td><td>{_f(w['rb'])}</td><td>{_f(w['kg'])}</td><td>{_f(w['rt'])}</td><td>{_f(w['ht'])}</td>"
                 f"<td><span class='lt-k' data-b='{idx[('a', t, i + 1)]}'>{_f(w['af'])}</span></td><td class='c'>{_lv(w['level'])}</td><td class='kt'>{w['ket']}</td></tr>")
    to = d["total"]
    h.append(f"<tr class='tot'><td colspan=2 style='text-align:left'>TOTAL</td><td>{_f(to[0])}</td><td>{_f(to[1])}</td><td>{_f(to[2])}</td><td>{_f(to[3])}</td>"
             f"<td><span class='lt-k' data-b='{idx[('a', t, 0)]}'>{_f(to[4])}</span></td>"
             f"<td class='c'><span class='lt-k' data-b='{idx[('l', t, 0)]}' style='background:none;padding:0'>{_lv(to[5])}</span></td><td class='kt'></td></tr>")
h.append("</table></div>")
JS = """<script>(function(){document.querySelectorAll('.lt-k[data-b]').forEach(function(e){e.onclick=function(){
var b=document.querySelector('.st-key-ltb_'+e.dataset.b+' button');if(b)b.click();};});})();</script>"""
st.html("".join(h) + JS, unsafe_allow_javascript=True)
mg_ = lap["minggu"]
st.caption("Minggu: " + ", ".join(f"{L.ROMAWI[i]} = {a}–{z}" for i, (a, z) in enumerate(mg_) if z >= a) + f" {NM}. Angka Afkir = Afkir E (QC OP120). "
           "Klik angka Afkir untuk rincian dan selisih; klik level TOTAL untuk riwayat harian.")

# cadangan bila klik langsung tidak bekerja di perangkat tertentu
with st.expander("Lihat rincian lewat pilihan (cadangan)"):
    c1, c2, c3 = st.columns([1.2, 1, 1], vertical_alignment="bottom")
    tp = c1.selectbox("Type", L.TYPES, key="lt_cad_t")
    mgp = c2.selectbox("Minggu", [0, 1, 2, 3, 4, 5], format_func=lambda x: "TOTAL" if x == 0 else L.ROMAWI[x - 1], key="lt_cad_m")
    if c3.button("Rincian afkir", key="lt_cad_a"):
        st.session_state["lt_buka"] = ("a", tp, mgp)
    if c3.button("Riwayat level harian", key="lt_cad_l"):
        st.session_state["lt_buka"] = ("l", tp, 0)


@st.dialog("RINCIAN AFKIR", width="large")
def _dlg_afkir(tipe, mg):
    selisih, ae, lain, info = _rinci(tipe, bulan, mg, V)
    per = f"Minggu {L.ROMAWI[mg - 1]}" if mg else f"Total {NM} {bulan[:4]}"
    st.markdown(f"<div style='font-size:1.25rem;font-weight:800;color:#0b3d91'>{tipe} · {per}</div>", unsafe_allow_html=True)
    klop = selisih == 0
    st.markdown(f"Rencana TAP **{info['rt']}** − Hasil TAP **{info['ht']}** = **{info['rt'] - info['ht']}** &nbsp;|&nbsp; Afkir E (SAP) = **{info['e']}** "
                f"&nbsp;|&nbsp; Selisih = **{selisih}** " + (":green-badge[klop]" if klop else ":red-badge[belum klop]"))
    st.markdown("**1. Rincian Afkir E (Retak Air Panas) · QC OP120**")
    if ae.empty:
        st.caption("Tidak ada afkir E pada periode ini.")
    else:
        st.dataframe(ae, hide_index=True, width="stretch")
    if selisih:
        st.markdown(f"**2. Selisih {selisih} pcs: masuk afkir jenis lain**")
        if lain.empty:
            st.warning("Selisih ini tidak punya catatan afkir jenis lain di SAP (periksa − total tidak sama, tanpa rincian afkir).")
        else:
            st.dataframe(lain, hide_index=True, width="stretch")
            n = int(lain["Pcs"].sum())
            st.caption(f"Total afkir jenis lain {n} pcs" + (" = selisih." if n == selisih else f" (selisih {selisih}; beda {selisih - n} pcs tidak punya rincian di SAP)."))
        st.caption("Afkir jenis lain tidak mengubah level; hanya afkir E.")


@st.dialog("RIWAYAT LEVEL HARIAN", width="large")
def _dlg_level(tipe):
    r = _riwayat(tipe, bulan, V)
    st.markdown(f"<div style='font-size:1.25rem;font-weight:800;color:#0b3d91'>{tipe} · {NM} {bulan[:4]}</div>", unsafe_allow_html=True)
    st.caption("Akumulasi = jumlah kolom Total SAP OP120. Afkir E menurunkan level; 14 hari tanpa proses mengembalikan ke L1 / 0.")
    df = pd.DataFrame([{"Tanggal": h_["tgl"].strftime("%d/%m"), "Ada proses": "ya" if h_["ada"] else "", "Total (bagus)": h_["total"], "Afkir E": h_["afkir_e"],
                        "Akumulasi": h_["acc"], "Level": f"L{h_['level']}", "Keterangan": h_["ket"]} for h_ in r])
    st.dataframe(df, hide_index=True, width="stretch", height=min(62 + 36 * len(df), 560))


buka = st.session_state.pop("lt_buka", None)
if buka:
    (_dlg_afkir(buka[1], buka[2]) if buka[0] == "a" else _dlg_level(buka[1]))


def _excel():
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    wb = Workbook(); ws = wb.active; ws.title = "REPORT TAP"
    tipis = Side(style="thin"); bd = Border(left=tipis, right=tipis, top=tipis, bottom=tipis)
    ws["A1"] = "PT. SURYA PERTIWI NUSANTARA"; ws["A3"] = "CATATAN HASIL  TES  AIR  PANAS  ( TAP )"; ws["A5"] = f"BULAN : {NM.upper()} {bulan[:4]}"
    ws["A8"] = "DEPARTEMEN : QUALITY  CONTROL - PB. 1 & 2"
    for c_, v_ in zip("ABCDEFGHI", ["TYPE", "MINGGU", "RENCANA", "KIRIM", "RENCANA", "HASIL", "AFKIR", "LEVEL", "KETERANGAN"]):
        ws[f"{c_}9"] = v_
    for c_, v_ in zip("CDEF", ["BAGUS", "GUDANG", "TAP", "TAP"]):
        ws[f"{c_}10"] = v_
    for r_ in (9, 10):
        for c_ in range(1, 10):
            x = ws.cell(r_, c_); x.font = Font(bold=True, color="FFFFFF", name="Arial"); x.fill = PatternFill("solid", fgColor="1F4E79")
            x.alignment = Alignment(horizontal="center", vertical="center"); x.border = bd
    for c_ in "ABGHI":
        ws.merge_cells(f"{c_}9:{c_}10")
    r_ = 11
    for t in L.TYPES:
        d = baris[t]; la = d["lalu"]
        ws.cell(r_, 1, t); ws.merge_cells(start_row=r_, start_column=1, end_row=r_ + 5, end_column=1)
        ws.cell(r_, 1).alignment = Alignment(horizontal="left", vertical="center", indent=1); ws.cell(r_, 1).font = Font(bold=True, name="Arial")
        for c_, v_ in zip(range(2, 9), ["Bln. LALU", *la]):
            ws.cell(r_, c_, v_)
        for i, w in enumerate(d["minggu"]):
            ws.cell(r_ + 1 + i, 2, L.ROMAWI[i])
            if not w["kosong"]:
                for c_, v_ in zip(range(3, 9), [w["rb"], w["kg"], w["rt"], w["ht"], w["af"], w["level"]]):
                    ws.cell(r_ + 1 + i, c_, v_)
                ws.cell(r_ + 1 + i, 9, w["ket"])
        ws.cell(r_ + 6, 1, "TOTAL"); ws.merge_cells(start_row=r_ + 6, start_column=1, end_row=r_ + 6, end_column=2)
        for c_, v_ in zip(range(3, 9), d["total"]):
            ws.cell(r_ + 6, c_, v_)
        for rr in range(r_, r_ + 7):
            for cc in range(1, 10):
                ws.cell(rr, cc).border = bd
                if cc > 1 and ws.cell(rr, cc).alignment.horizontal is None:
                    ws.cell(rr, cc).alignment = Alignment(horizontal="center" if cc in (2, 8) else "right")
        for cc in range(1, 10):
            ws.cell(r_ + 6, cc).font = Font(bold=True, name="Arial")
        r_ += 7
    for c_, w_ in zip("ABCDEFGHI", [14, 11, 10, 10, 10, 10, 8, 8, 40]):
        ws.column_dimensions[c_].width = w_
    out = io.BytesIO(); wb.save(out)
    return out.getvalue()


st.download_button("⬇ Unduh Excel", _excel(), file_name=f"CATATAN TAP {bulan}.xlsx",
                   mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", key="lt_unduh")
