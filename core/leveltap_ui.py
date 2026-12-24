"""Proyek 4: bagian halaman admin (Upload Budomari + Saldo awal Level TAP). Dipanggil dari app_admin.py di dalam try, jadi galat di sini tidak mengganggu halaman admin."""
import pandas as pd
import streamlit as st

from core import data, leveltap as L


def admin():
    st.caption("Level TAP: Rencana Bagus & Kirim Gudang dari file Budomari; Rencana TAP, Hasil TAP, Afkir E dan level dari SAP QC OP120 yang sudah diupload di atas. "
               "Laporan: aplikasi laporan → LAPORAN HARIAN → Laporan Level TAP.")
    st.markdown("**1. Upload file Laporan Budomari**")
    f = st.file_uploader("File Budomari (xlsx, sheet M1-RA sampai M5-RA)", type=["xlsx"], key="lt_budo")
    if f is not None:
        try:
            df, cat = L.baca_budomari(f)
        except ValueError as e:
            st.error(str(e)); df = None; cat = []
        if df is not None:
            for c in cat:
                st.warning(c)
            ring = df.groupby(["minggu", "periode"], as_index=False).agg(Type_terbaca=("type", "count"), Rencana_bagus=("rencana_bagus", "sum"), Actual_bagus=("aktual_bagus", "sum"))
            ring.columns = ["Minggu", "Periode (sheet)", "Type", "Rencana bagus", "Actual bagus"]
            st.dataframe(ring, hide_index=True, width="stretch")
            b = df["bulan"].iloc[0]
            if st.button(f"Simpan Budomari bulan {b}", key="lt_budo_simpan", type="primary"):
                L.simpan_budomari(df, f.name)
                st.success(f"Tersimpan: bulan {b}, {len(df)} baris. Data bulan itu yang lama diganti.")
    st.divider()
    st.markdown("**2. Riwayat SAP OP120 untuk rantai level (bulan yang tidak ada di aplikasi, mis. April–September)**")
    st.caption("Khusus Level TAP: yang disimpan hanya baris Lokasi QC OP120 (jumlah per hari per type). **Jangan** pakai upload SAP biasa untuk file ini: "
               "upload biasa menimpa seluruh baris tanggal itu. Bulan yang sudah ada di aplikasi tetap memakai data aplikasi.")
    fr = st.file_uploader("File SAP Catatan Periksa (xlsx)", type=["xlsx"], key="lt_riw")
    if fr is not None:
        try:
            rw, cat = L.baca_riwayat_sap(fr)
        except ValueError as e:
            st.error(str(e)); rw = None; cat = []
        if rw is not None:
            for c in cat:
                st.info(c)
            rg = rw.assign(Bulan=rw["tgl"].str[:7]).groupby("Bulan", as_index=False).agg(Hari=("tgl", "nunique"), Type=("type", "nunique"), Periksa=("periksa", "sum"), Total=("total", "sum"), Afkir_E=("afkir_e", "sum"))
            st.dataframe(rg, hide_index=True, width="stretch")
            if st.button(f"Simpan riwayat ({rw['tgl'].nunique()} hari, {rw['tgl'].min()} s/d {rw['tgl'].max()})", key="lt_riw_simpan", type="primary"):
                L.simpan_riwayat_sap(rw, fr.name)
                st.success("Riwayat tersimpan. Buka kembali isian saldo awal di bawah untuk mengisi Aktivitas terakhir otomatis.")
                st.rerun()
    st.divider()
    st.markdown("**3. Saldo awal rantai level**")
    sd = L.baca_saldo()
    if not sd.empty:
        st.caption(f"Rantai level mulai {L.bulan_awal()}, laporan mulai ditampilkan {L.bulan_tampil()}. Bulan berikutnya otomatis (Bln. LALU = TOTAL bulan sebelumnya). "
                   "Mengubah saldo awal mengubah semua level sesudahnya.")
    c1, c2 = st.columns(2)
    bulan0 = c1.text_input("Bulan awal rantai level (YYYY-MM)", value=L.bulan_awal() or "2026-04", key="lt_bulan0")
    tampil0 = c2.text_input("Bulan pertama laporan (YYYY-MM)", value=L.bulan_tampil() or "2026-10", key="lt_tampil0")
    ter = L.aktivitas_terakhir_sap(bulan0) if bulan0 else {}
    if sd.empty:
        dasar = {t: dict(saldo=L.BAWAAN_APR.get(t, 0), lalu=L.BAWAAN_OKT.get(t, (0, (0,) * 5))[1], aktivitas_terakhir=str(ter.get(t, ""))) for t in L.TYPES}
    else:
        dasar = {}
        for t in L.TYPES:
            s_, ter_, lalu_ = L._awal_type(t, sd)
            dasar[t] = dict(saldo=s_, lalu=lalu_, aktivitas_terakhir=str(ter_ or ter.get(t, "")))
    tab = pd.DataFrame([{"Type": t, "Saldo awal (pcs)": v["saldo"], "Aktivitas terakhir (YYYY-MM-DD)": v["aktivitas_terakhir"],
                         "Bln.LALU Rencana Bagus": v["lalu"][0], "Kirim Gudang": v["lalu"][1], "Rencana TAP": v["lalu"][2], "Hasil TAP": v["lalu"][3], "Afkir": v["lalu"][4]}
                        for t, v in dasar.items()])
    ed = st.data_editor(tab, hide_index=True, width="stretch", disabled=["Type"], key=f"lt_saldo_ed_{bulan0}_{len(sd)}")
    st.caption("Saldo awal = akumulasi pada 1 hari bulan awal rantai (April 2026: setelah libur Lebaran semua type reset). Aktivitas terakhir = tanggal terakhir ada baris SAP QC OP120 "
               "sebelum bulan awal (otomatis dari SAP; boleh diubah), dipakai aturan 14 hari. Kolom Bln.LALU = angka bulan sebelum bulan pertama laporan (hanya dipakai untuk baris Bln. LALU bulan itu).")
    if st.button("Simpan saldo awal", key="lt_saldo_simpan"):
        isi = {}
        for _, r in ed.iterrows():
            isi[r["Type"]] = dict(saldo=r["Saldo awal (pcs)"], aktivitas_terakhir=str(r["Aktivitas terakhir (YYYY-MM-DD)"] or "").strip(),
                                  lalu=(r["Bln.LALU Rencana Bagus"], r["Kirim Gudang"], r["Rencana TAP"], r["Hasil TAP"], r["Afkir"]))
        L.simpan_saldo(isi, bulan0, oleh=st.session_state.get("nama_masuk", ""), tampil=tampil0)
        st.success(f"Saldo awal tersimpan: rantai mulai {bulan0}, laporan mulai {tampil0}.")
        st.rerun()
