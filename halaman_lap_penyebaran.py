"""Laporan PENYEBARAN BODY OP100 (QC / SK First Firing / SK Refiring) per tanggal Posting Date + unduh Excel."""
from datetime import datetime

import streamlit as st

from core import akses, data, penyebaran as P, rekap_pakai as R
from core.ui import gaya_global

akses.butuh(akses.ADMIN, akses.FOREMAN)
gaya_global()
akses.bilah(tautan=akses.tautan_luar("laporan"))

st.markdown("""
<style>
.block-container{max-width:1500px}
.lp-judul{font-size:2rem;font-weight:800;color:#0b3d91;letter-spacing:.5px;margin:.2rem 0 0}
.lp-sub{color:#5b7399;font-size:14px;margin-bottom:.9rem}
table.pb{border-collapse:separate;border-spacing:0;font-size:12px}
table.pb th{background:#1a5fc8;color:#fff;padding:5px 6px;border:1px solid #b8c7dd;text-align:center;font-size:11px;position:sticky;top:0;z-index:3}
table.pb tr.h2 th{top:27px;background:#2f74dd;font-weight:600}
table.pb td{padding:3px 6px;border:1px solid #d6e0ef;text-align:right;white-space:nowrap}
table.pb td.p{color:#6b7f9e;font-size:11px;background:#fafcff}
table.pb td.ty{text-align:center;font-weight:800;color:#0b3d91;background:#eef4ff;position:sticky;left:0;z-index:2;min-width:130px;white-space:normal}
table.pb td.bk{text-align:left;font-weight:700;color:#334;background:#fff;position:sticky;left:130px;z-index:2;min-width:84px}
table.pb th.c1{left:0;z-index:5;min-width:130px}
table.pb th.c2{left:130px;z-index:5;min-width:84px}
table.pb tr.per td{font-weight:700;background:#f3f8ff}
table.pb tr.per td.ty{background:#eef4ff}
table.pb tr.akhir td{border-bottom:2px solid #8fa9d6}
table.pb td.tt{font-weight:900;font-size:14.5px;background:#eaf3ff;color:#0b3d91}
table.pb th.tt{font-size:13px;background:#0b3d91}
.bungkus{overflow:auto;max-height:680px;border:1px solid #d6e4f8;border-radius:10px}
@media (max-width:700px){.lp-judul{font-size:1.5rem}table.pb td.ty,table.pb th.c1{min-width:78px;max-width:78px;font-size:10.5px}table.pb td.bk,table.pb th.c2{left:78px;min-width:64px;font-size:10.5px}table.pb td{padding:3px 4px}}
</style>
""", unsafe_allow_html=True)

hari_ini = datetime.now(data.WIB).date()
st.markdown("<div class='lp-judul'>PENYEBARAN BODY OP100</div><div class='lp-sub'>Hasil periksa OP100 per type dan per tanggal (Posting Date, "
            "shift C mengikuti tanggal posting). Sumber: SAP yang diupload admin. Persen = terhadap PERIKSA.</div>", unsafe_allow_html=True)

c1, c2, c3 = st.columns([1, 1, 3], vertical_alignment="bottom")
tahun = c1.selectbox("Tahun", list(range(hari_ini.year, 2025, -1)), key="pb_th")
bulan_n = c2.selectbox("Bulan", range(1, 13), index=hari_ini.month - 1 if tahun == hari_ini.year else 11, format_func=lambda m: R.NAMA_BULAN[m], key="pb_bl")
mode = c3.segmented_control("Jenis", list(P.MODE), default="QC", key="pb_mode", label_visibility="collapsed") or "QC"
bulan = f"{tahun}-{bulan_n:02d}"


@st.cache_data(ttl=60, show_spinner="Menghitung…")
def _muat(b, m, versi):
    return P.hitung(b, m)


blok, n = _muat(bulan, mode, data.versi())
ket = {"QC": "Lokasi QC OP100 (First Firing + Refiring).", "SK First Firing": "Lokasi QCSK OP100, Jenis Proses First Firing.",
       "SK Refiring": "Lokasi QCSK OP100, Jenis Proses ReFiring."}[mode]
if not blok:
    st.info(f"Belum ada data {mode} OP100 untuk {R.NAMA_BULAN[bulan_n]} {tahun}. {ket}")
    st.stop()


def _f(v):
    return f"{v:,}".replace(",", ".") if v else "-"


def _p(v, per):
    return "" if not per else f"{v / per * 100:.1f}%".replace(".", ",")


h = ["<div class='bungkus'><table class='pb'><tr><th rowspan=2 class='c1'>TYPE</th><th rowspan=2 class='c2'>&nbsp;</th>"]
hari = P.hari_aktif(blok, n)
h += [f"<th colspan=2>{d}</th>" for d in hari] + ["<th colspan=2 class='tt'>TOTAL</th></tr><tr class='h2'>"]
h += ["<th>PCS</th><th>%</th>"] * (len(hari) + 1) + ["</tr>"]
for b in blok:
    rows = P.baris_blok(b)
    per = b["nilai"]["PERIKSA"]
    for k, nm in enumerate(rows):
        cls = ("per " if nm == "PERIKSA" else "") + ("akhir" if k == len(rows) - 1 else "")
        h.append(f"<tr class='{cls}'>")
        if k == 0:
            h.append(f"<td class='ty' rowspan={len(rows)}>{b['nama']}</td>")
        h.append(f"<td class='bk'>{nm}</td>")
        for d_ in hari:
            v = b["nilai"][nm][d_ - 1]
            pr = per[d_ - 1]
            pc = ("100%" if pr else "") if nm == "PERIKSA" else _p(v, pr)
            h.append(f"<td>{_f(v)}</td><td class='p'>{pc}</td>")
        v, pr = sum(b["nilai"][nm]), sum(per)
        pc = ("100%" if pr else "") if nm == "PERIKSA" else _p(v, pr)
        h.append(f"<td class='tt'>{_f(v)}</td><td class='tt'>{pc}</td></tr>")
h.append("</table></div>")
st.markdown("".join(h), unsafe_allow_html=True)
st.caption(ket + " Tanggal tanpa nilai (libur / SAP belum diupdate) disembunyikan. Type dipecah per Kode Pabrik + Jenis Forming bila type itu punya lebih dari satu kombinasi (HP = HPC, MC = (MESIN)). Baris TAP hanya untuk type L.")
st.download_button("⬇ Unduh Excel", P.ke_excel(bulan, mode), file_name=f"PENYEBARAN BODY {mode} {bulan}.xlsx",
                   mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", key="pb_unduh")
