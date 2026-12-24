"""Aplikasi laporan (app ke-3): hanya melihat dan mengunduh Excel. Login admin atau foreman (user/password sama dengan app lain).
Menu grup LABEL: % Afkir Label, Afkir Kotor (pcs), Stok Label. Tidak ada input data di sini."""
import streamlit as st

from core import akses, data, stok

st.set_page_config(page_title="Laporan QC TOTO", page_icon="📊", layout="wide")
from core import ui as _ui_ping
_ui_ping.jaga_koneksi()

akses.gerbang(sesi=True)

halaman = st.navigation(
    {"LABEL": [
        st.Page("halaman_lap_afkir.py", title="% Afkir Label", icon=":material/percent:", url_path="afkir", default=True),
        st.Page("halaman_lap_kotor.py", title="Label Afkir (pcs)", icon=":material/delete_sweep:", url_path="kotor"),
        st.Page("halaman_lap_bodyproses.py", title="Afkir Body Proses", icon=":material/rule:", url_path="bodyproses"),
        st.Page("halaman_lap_stok.py", title="Stok Label", icon=":material/inventory_2:", url_path="stok"),
        st.Page("halaman_lap_pakai.py", title="Rekapan Pemakaian", icon=":material/summarize:", url_path="pemakaian"),
    ],
     "LAPORAN HARIAN": [
        st.Page("halaman_lap_penyebaran.py", title="Laporan Penyebaran Body (Proyek 3)", icon=":material/stacked_bar_chart:", url_path="penyebaran"),
        st.Page("halaman_lap_leveltap.py", title="Laporan Level TAP (Proyek 4)", icon=":material/thermostat:", url_path="leveltap"),
    ]},
    position="top",
)
data.STALE = 120  # app laporan membaca data yang ditulis app lain: segarkan di latar paling lambat tiap 2 menit


def _segarkan_semua():
    """Buang semua tembolok (data, hitungan stok, hasil laporan) tanpa muat ulang / login ulang."""
    data._tembolok().clear()
    stok._bersih()
    stok._PEM_MEMO.clear()
    st.cache_data.clear()
    st.session_state["lap_segar_jam"] = data.datetime.now(data.WIB).strftime("%H:%M:%S")


_k1, _k2 = st.columns([6, 1.4], vertical_alignment="center")
_k2.button("↻ Segarkan data", key="lap_segar", width="stretch", on_click=_segarkan_semua,
           help="Baca ulang data terbaru dari Sheet tanpa login ulang" + (f" (terakhir {st.session_state['lap_segar_jam']})" if st.session_state.get("lap_segar_jam") else ""))
halaman.run()
