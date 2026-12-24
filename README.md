# Monitoring Hasil Kerja Karyawan QC (Tahap 1)

Dua aplikasi dari satu proyek: `app_publik.py` (halaman utama) dan `app_admin.py` (admin).

## Uji coba di komputer
1. `pip install -r requirements.txt`
2. Salin `.streamlit/secrets.toml.example` menjadi `.streamlit/secrets.toml`, isi bagian `[admin]` saja (hapus `sheet_id` dan `[gcp_service_account]` agar data tersimpan di folder `data/`).
3. Isi data awal: `python seed.py DATA_KARYAWAN.xlsx PENCAPAIAN_KERJA_QC.xlsx`
4. `streamlit run app_admin.py` lalu upload file SAP lewat tombol HASIL KERJA.
5. `streamlit run app_publik.py` untuk melihat tabel.

## Tahap 1 sudah mencakup
Penyimpanan (CSV lokal atau Google Sheet), perhitungan persen (sudah siap lembur dan menit masalah), halaman utama (tabel), halaman admin dengan tombol Hasil Kerja, tabel Informasi dan lonceng kalibrasi nama.
Tombol lain di admin masih nonaktif sampai tahap berikutnya.

## Pasang di cloud (tanpa Python di komputer)
Ikuti langkah di chat: GitHub (repo), Google Sheet + service account, Streamlit Cloud (dua app: app_publik.py dan app_admin.py).
Setelah online, buka halaman admin, klik DATA AWAL dan upload DATA_KARYAWAN.xlsx dan PENCAPAIAN_KERJA_QC.xlsx, lalu HASIL KERJA untuk file SAP.

## Pembaruan (Tahap 2)
Jadwal Kerja (upload QC/SK + Setting Manual), Absensi, Lembur, tampilan admin baru, dan halaman utama berwarna
(putih masuk, kuning tidak masuk berkode S/I/CT/D/R, merah muda libur). Folder `components` wajib ikut diupload ke GitHub.

## Pembaruan (Tahap 2b)
- **Verifikasi karyawan (✕):** setelah upload Data awal / SAP / Jadwal, jendela VERIFIKASI terbuka otomatis bila ada karyawan baru. Centang ✕ pada orang yang tidak boleh tampil. Daftar ini dipakai di tabel monitor, Lembur, Absensi dan Jadwal.
- **Lonceng (Pusat Notifikasi):** target belum ada punya kolom ISI TARGET / ABAIKAN / HAPUS DATA. OP107 otomatis menjadi catatan "mengerjakan OP107".
- **Tampilan:** hub dengan gambar dan jalur sirkuit milikmu, ikon dari file Excel di tiap jendela. Folder baru **assets** dan **components/hub** wajib ikut diupload ke GitHub.


## Tahap 5
- Kotak kosong di tabel bisa diklik (setelah login) untuk mencatat kegiatan lain; muncul kotak biru K.
- Google Sheet bulanan otomatis: lihat PANDUAN_SHEET_BULANAN.md.

## Tahap 8b: Monitoring Label (halaman Upload Foreman)
- Tombol **MONITORING LABEL**: pilih tanggal kerja, shift (Pagi/Sore), operator, pabrik (Pabrik 1: 21 meja, Pabrik 2: 19, QC SK: 5) dan meja;
  klik **+ Type** (kategori, lalu type dari file target) untuk menambah kolom type; isi Lengket / Garis / Kotor; SIMPAN.
- Satu baris tersimpan per (operator, meja, type). Meja yang sama boleh diisi operator berbeda. Type yang sama untuk operator+meja+tanggal+shift
  ditolak (ubah lewat tabel). Tanggal posting dihitung otomatis: Pagi = tanggal kerja, Sore = hari kerja berikutnya menurut jadwal operator.
- Data masuk ke Google Sheet bulan tanggal kerja (tab `label_afkir` dan `meja_abaikan`); bila Sheet bulannya belum ada, simpan ditolak seperti upload hasil kerja.
- Notifikasi **Meja yang belum dicek** per pabrik; tombol Abaikan mencatat "Diabaikan oleh <nama>" (bisa dibatalkan).
- Daftar operator sementara = karyawan jenis PERIKSA (atau jenis kosong) yang tidak disilang di Verifikasi; Tahap 3 menambah Daftar Operator.

- Revisi 8c: isian angka label default kosong (placeholder 0) dan terblok saat diklik; baris jenis afkir **Proses** ditambahkan (total = Lengket+Garis+Kotor+Proses). Tab Google Sheet lama tanpa kolom `proses` tetap terbaca (kolom diisi kosong).

## Tahap 8d: jenis label, SNI, kelola jenis label
- Tabel master `jenis_label` (Type SAP + Warna SAP -> Label; kolom Kategori, SNI, Keterangan). Data awal dari `assets/jenis_label_awal.csv`
  (dibuat dari Excel type_warna_SAP.xlsx) dipakai sampai tabel pertama kali disimpan dari halaman admin.
- Warna putih (W) memakai nama type sebagai label; warna lain memakai kode warna (mis. CE7 + DR -> label DR). Type CRJP tanpa label.
- Label SNI = label kedua untuk tiap type CW kecuali CW52J: kolom `SNI <label>` muncul otomatis di samping label induknya
  (disimpan sebagai baris tersendiri, kategori `SNI`, kolom `induk` = label induk). % afkir SNI = afkir SNI / pcs bagus SAP type induknya.
- Admin: bagian **Jenis label (tambah / ubah / unggah Excel)** di bawah halaman Upload Admin; lonceng memberi tahu type+warna dari hasil SAP
  yang belum terpetakan (pasangkan ke label atau TANPA LABEL).
- `label.label_untuk_sap(type, warna)` = fungsi pencocok untuk laporan % label afkir (Tahap 4).

## Tahap 8e: hub roda gigi + Daftar Operator
- Halaman Upload Foreman: roda gigi biru muda (klik untuk buka/tutup menu, berputar). Menu: MONITORING LABEL, DAFTAR OPERATOR (item lain bisa ditambah nanti).
- Daftar Operator: tabel master `operator` (prn, kode_opr). Sebelum pertama disimpan, daftar bawaan = karyawan jenis PERIKSA yang tidak disilang. Setelah disimpan, hanya nama di daftar itu yang muncul di NAMA OPERATOR.
- Rencana Produksi ditunda sesuai keputusan.

## Tahap 8f: roda gigi berputar di halaman Upload Admin
- `components/roda/index.html` + `core.hub.roda()`: roda gigi biru muda dengan 8 pilihan melingkar (Hasil Kerja, Lembur, Absensi, Jadwal Kerja, Evaluasi, Data Awal, Daftar Operator, Rencana Produksi [Segera]), kartu detail + status + BUKA. Putar lewat panah, klik ikon, atau roda mouse. Menambah pilihan = menambah satu baris di `MENU` (app_admin.py); lingkaran menyesuaikan jumlahnya.
- Tombol "Data awal" pindah ke roda; tombol Verifikasi dan lonceng tetap di atas.

## Tahap 8g: jendela admin/foreman serasi dengan tema biru
- Semua jendela halaman admin (Hasil Kerja, Lembur, Absensi, Jadwal, Evaluasi, Data Awal, Verifikasi, Lonceng, Daftar Operator) memakai kepala biru gradasi + ikon garis putih + tombol perbesar/tutup putih, sama dengan halaman utama. Jendela di tengah layar (desktop) dan lebar penuh di HP.
- Roda gigi: bagian bawah tidak lagi terpotong.

## Tahap 9a: aplikasi laporan (app ke-3) — % label afkir
- `app_laporan.py` + `core/laporan.py`. Hanya lihat dan unduh Excel; login admin atau foreman (user/password sama dengan app lain).
- % = afkir ÷ pcs bagus SAP (kolom Total) per karyawan, per label, per hari (Tanggal Posting). SNI dibagi pcs bagus label induknya.
  Label warna (mis. DR) dibagi pcs bagus baris SAP type+warna itu. QC dan QC SK terpisah. Kotor > 0,5% merah.
- Excel: Harian (satu tanggal) dan Bulanan (sheet Ringkasan bulan + Per hari); kolom % memakai rumus.
- Pasang sebagai app ke-3 di Streamlit Cloud: repo qc_monitor, Main file `app_laporan.py`, Secrets disalin dari app admin.
- 9b: keterangan label warna HBE (Harvest Beige), HF (Harvest Green), PP (Pastel Pink) ditambahkan ke data awal jenis label.

## Tahap 9c: tombol pindah antar aplikasi
- Secrets (letakkan SEBELUM baris `[admin]`, di baris paling atas): `url_laporan = "https://…"` di app admin; `url_admin = "https://…"` di app laporan.
- App admin/foreman: tombol "Laporan" (admin dan foreman). App laporan: admin melihat "Ke Upload Admin", foreman melihat "Ke Upload Foreman". Tombol tidak muncul bila alamat belum diisi. Tiap app punya login sendiri.

## Tahap 9d: bar atas baru, masuk antar app tanpa login ulang, kartu Informasi
- Bar atas bergaya kartu: tombol navigasi (Foreman/Admin, Laporan, Halaman Utama) + avatar, nama, peran + Keluar. Admin: Laporan + Halaman Utama; foreman: Laporan; app laporan: kembali ke Admin/Foreman; halaman utama tanpa tombol balik.
- Masuk tanpa login ulang: token HMAC berumur 30 menit di alamat (?t=), dibuang setelah dipakai. Syarat Secrets (SAMA di semua app, taruh di baris paling atas, sebelum [admin]):
  kunci_masuk = "teks acak panjang"; app admin: url_laporan, url_utama; app laporan: url_admin; app utama: kunci_masuk saja (hanya token admin yang diterima).
- Informasi update: kartu per file (waktu relatif + warna hijau/kuning/merah).

## Tahap 9e — Grup LABEL di aplikasi Laporan + Input Label
- Aplikasi laporan: menu grup **LABEL** → % Afkir Label (klik persen = rincian hari; klik RATA RATA = grafik + hari tertinggi + catatan foreman), Stok Label.
- Foreman → gear → **INPUT LABEL**: tab *Label diterima* (stok masuk) dan *Stok label* (hitung → Simpan → Lihat selisih → Simpan / Adjust).
- Stok sistem = stok awal + diterima − (pcs bagus SAP + afkir). Stok awal = hitungan terakhir yang di-ADJUST, jika belum ada = 0 mulai 2026-11-01.
- Monitoring Label punya kolom baru `catatan` (alasan afkir). Tab baru `label_terima` dan `label_hitung` dibuat otomatis di Sheet master; kolom `catatan` ditambah ke `label_afkir`.
- Deploy: upload isi folder ke repo, reboot aplikasi admin dan laporan.

## Tahap 9f
- Laporan % Afkir Label: semua operator yang ada di SAP tampil; yang belum diinput afkirnya = 0,00%.
- Foreman: tombol **INPUT LABEL AFKIR** (dulu Monitoring Label), **INPUT LABEL BAGUS** (label diterima dari packing), **INPUT LABEL STOK** (hitung → Simpan → Lihat selisih: Type, Stok aktual, Stok sistem, Selisih; tombol Simpan dan Adjust).

## Tahap 9g
- % Label Afkir hanya kategori **Kotor**: % = kotor ÷ pcs bagus (merah bila > 0,5%). Rincian hari dan Excel ikut. Stok Label tetap memakai semua kategori afkir.
- Kotak persen yang mengambang saat rincian dibuka disembunyikan.

## Tahap 9h
- Total % rincian hari = total afkir kotor ÷ total pcs bagus semua baris label (SNI pendamping ikut dihitung di pembagi).
- Afkir **Proses** otomatis dari SAP = M + LA + LB + F, hanya type closet CW (bukan CE6/CE7/CE9/warna/SNI). Di form input kolom Proses terkunci; laporan dan stok memakai angka SAP langsung. Stok: pemakaian = pcs bagus + semua kategori afkir.

## Tahap 9i
- Form Input Label Afkir: kartu type dan SNI sejajar (tinggi sama), tombol hapus jadi ✕ kecil di pojok kanan atas kartu; baris diberi nama "Proses".
- Proses (M+LA+LB+F SAP) juga untuk label SNI pendamping (nilai sama dengan type induk), di form, laporan, dan stok.

## Tahap 10a — Stok label per meja
- Stok label = stok Foreman + stok tiap meja. Dimulai dari 0 pada 19-11-2026 (`QC_MULAI_STOK`); catatan sebelum tanggal itu tidak dihitung. Stok boleh minus.
- Halaman utama: matriks sampai hari ini; klik sel → tab HASIL KERJA / INPUT LABEL / PINDAH LABEL (karyawan hanya untuk namanya sendiri, admin semua).
- Foreman: Input Label Afkir menampilkan stok meja (klik angka untuk memindahkan), Input Label Stok per lokasi (Simpan / Adjust), Kosongkan Label Meja per pabrik.
- Laporan Stok Label: total per label dan per meja. Setelah upload: Reboot ketiga aplikasi.

## Tahap 10b
- Input Label Afkir: setelah operator + tanggal + shift dipilih, kolom type terisi otomatis dari SAP (tetap bisa + Label). Afkir Proses terisi dari SAP (M+LA+LB+F) tetapi bisa diubah; nilai yang disimpan dipakai apa adanya di laporan.
- Data SAP per bulan disimpan sementara 60 detik supaya dialog tidak lag.
- Login halaman utama: verifikasi Google bersifat opsional; user + password cukup, email (bila terverifikasi) ikut tercatat di riwayat.
- Tombol tutup (✕) jendela Foreman dibuat lebih jelas.

## Tahap 10c
- Dialog hasil kerja: bila total ≥100% tampil keterangan "Target tercapai" (tombol alasan memang hanya muncul bila <100%).

## Tahap 10d
- Verifikasi Google WAJIB lagi di halaman publik (langkah 1) dan untuk Foreman di halaman admin; email dicatat di riwayat (akses.pelaku()).
- Baris type di Input Label Afkir dirapikan (rata atas).

## Tahap 10e
- Login halaman admin: akun QC-THOFA, QC-SENJA, QC-PAMBUDI (dari tabel karyawan) berperan Foreman dan langsung masuk halaman Foreman. Daftar bisa diganti lewat Secrets [admin] foreman = [...].

## Tahap 10f
- Input Label Afkir: setelah tanggal, nama, pabrik, dan meja dipilih, bila data yang sama sudah ada muncul peringatan dengan tombol PERBAIKI DATA (membuka form berisi data lama + riwayat) atau PILIH MEJA LAIN. Form baru disembunyikan agar tidak dobel.

## Tahap 10g
- Halaman admin hanya untuk 5 akun: admin QC-SALIS (Secrets) + foreman QC-NURMUS (Musthofa), QC-RIZKI, QC-PAMBUDI (Haris Rizal Pambudi, akun khusus), QC-SATRIO (password dari tabel karyawan). Akun lain ditolak.

## Tahap 10j
- Input Label Afkir: bila ada label warna (DR, MA, PIV, dst.), kolom type CE7 otomatis ditampilkan paling depan.

## Tahap 10k
- Pindah meja: label dibawa lewat PINDAH LABEL (tombol BAWA SEMUA STOK); pemakaian operator hari itu dihitung di meja tujuan.

## Tahap 10l — Pindah Meja, Stok Opname, Selisih + Adjust
- Tab baru **PINDAH MEJA** di jendela Hasil Kerja (publik): meja saat ini (isi pcs bagus yang sudah dipakai di meja itu; afkir hanya info karena sudah tercatat per meja dari input foreman) → meja selanjutnya (pabrik + meja, stok tujuan tampil). Pcs bagus SAP hari itu dibagi: bagian yang diisi dibebankan ke meja lama, sisanya ke meja baru. Label yang tersisa tetap di meja lama. Isian lebih besar dari SAP diberi peringatan.
- Afkir kini dibebankan ke meja tempat afkir itu diinput (per baris input foreman).
- Dihapus: tombol BAWA SEMUA STOK dan aturan "stok ikut ke meja tujuan".
- Foreman: menu **STOK OPNAME LABEL** (1 · Stok Foreman: type + jumlah; 2 · Stok per meja: pabrik, meja, type, jumlah; tombol MEJA KOSONG; progres meja; otomatis lanjut ke meja berikutnya) dan **SELISIH STOK OPNAME** (Total per type / Foreman / Per meja; sistem, aktual yang bisa diedit, selisih; unduh Excel; tombol ADJUST di bawah).
- ADJUST: stok aktual jadi stok awal mulai tanggal opname (lokasi yang dihitung saja); pemakaian dihitung dari hari berikutnya. Nilai "sistem" dibekukan saat adjust. Tabel baru Google Sheet: `label_pindahmeja` (dibuat otomatis).

## Tahap 10m
- Pindah Meja v2: operator isi SISA di meja lama per type; AFKIR otomatis dari foreman; isi DIBAWA ke meja baru (sebagian/semua/tidak). Terpakai = stok - sisa.
- Pisah QC (Pabrik 1/2) dan SK (QC SK): stok Foreman QC dan Foreman SK terpisah (stok Foreman lama dianggap QC). Foreman SK = SATRIO saja; admin keduanya.
- Distribusi/pinjam label antar foreman (QC<->SK) di halaman foreman.
- Opname/selisih per departemen (tab QC / SK / Gabungan); ADJUST per departemen dengan konfirmasi ulang; kolom aktual bisa diedit, sistem tidak; laporan bisa dibuka kapan saja via pilih tanggal.
- Laporan Stok Label: tab "DI MANA SAJA" (total + sebaran lokasi), QC / SK / Gabungan.
- Laporan baru "Afkir Kotor (pcs)": karyawan x type, hanya label kotor.

## Tahap 10n (stabilitas)
- Tabel input (data_editor) di Input Label Diterima, Opname Foreman/Meja, dan Input Label operator diganti pilih type + kolom jumlah (tidak memuat JS tambahan yang sering gagal di tablet).
- Streamlit dikunci ke 1.66.1 di requirements.txt supaya versi tidak berubah sendiri saat reboot.
- Ping koneksi tiap 4 menit (core/ui.jaga_koneksi) agar halaman yang dibiarkan terbuka tidak terputus.

## Tahap 10o
- Stok Opname, Distribusi, Label Diterima (foreman) dan Input Label (operator) memakai jendela isian seperti Input Label Afkir: pilih lokasi (Foreman / Pabrik + nomor meja), + Label, isi jumlah.
- Setelah simpan meja, otomatis lanjut ke meja berikutnya; progres meja tetap tampil.

## Tahap 10p
- Halaman Foreman: roda gigi bergaya Jarvis (komponen roda admin + cincin skala, busur HUD, sinar penunjuk menu aktif). Menu: Afkir, Bagus, Distribusi, Opname, Selisih, Operator. Tombol Kosongkan Label Meja dihapus.
- Stok Opname: tabel TYPE | JUMLAH HITUNGAN | STOK SEBELUMNYA (sistem). Memakai st.form (angka terkirim utuh saat simpan, tanpa rerun per ketikan).
- Tanggal+pabrik+meja yang sama: muncul peringatan "SUDAH PERNAH DIINPUT" (siapa, jam), angka lama terisi, simpan = mengganti (bukan menjumlah).

## Tahap 10q
- Tombol close jendela foreman disejajarkan dengan tombol maximize (aturan CSS lama dihapus).

## Tahap 10r
- Jendela Input Label Afkir memakai kepala + tombol maximize/close standar (close sebelumnya hilang).

## Tahap 10s
- Opname: semua type bisa dipilih (kategori baru "SNI"), tidak ada yang disembunyikan; type boleh dipilih lebih dari sekali.
- Simpan bertahap: yang sudah tersimpan ditampilkan; bila type sama (dengan yang tersimpan, atau dobel di tabel) muncul pilihan JUMLAHKAN atau PILIH SALAH SATU per type sebelum disimpan.

## Tahap 10t (kecepatan)
- label.jenis_tabel() dan punya_sni() di-tembolok 10 detik (perhitungan stok memanggilnya ribuan kali dan membaca ulang tabel tiap panggilan). Simpan opname ~5 dtk -> <1 dtk.
- Opname: tambah type lewat satu form (multiselect, boleh banyak sekaligus) menggantikan 3 klik; data berat lokasi/tanggal (stok sistem, tersimpan, progres) dihitung sekali per sesi lalu dipakai ulang sampai simpan.

## Tahap 10u
- Tabel Selisih Stok Opname tetap berbentuk tabel (kolom TYPE / SISTEM / AKTUAL / SELISIH sejajar) di layar HP.
- Tombol **UNDUH REKAP HITUNG LABEL (format Oktober)** di jendela Selisih: sheet REKAP HITUNG LABEL QC TK + SK + INPUT (rumus SUMIF, SISA LABEL = B−C, PB LABEL = E+C−B). Rencana diambil dari menu Rencana Produksi; SISA BODY diisi manual (sel biru).
- Menu admin **RENCANA PRODUKSI** aktif: upload file Draft Rencana Produksi per pabrik (boleh dua file sekaligus). Hanya blok QUALITY CONTROL yang dibaca (kolom PERIKSA); pabrik dikenali dari nomor FORMING; CE7#W = label CE7; kolom "M" jadi type "(M)". Rencana SK menyusul.
- Tabel baru: `rencana_qc` (dibuat otomatis).
- Rencana produksi (revisi 10u): satu file berisi semua departemen. Dibaca rencana **harian** blok KAMA (Glazing) dan QC, disimpan di tabel `rencana_harian` (+ total di `rencana_qc`). Tampilan: total harian, per type, matriks tanggal. Dasar untuk rencana kirim QC (tahap berikutnya).
- Unduh Excel di jendela Selisih kini berisi: sheet "Selisih opname" + REKAP HITUNG LABEL QC / SK + INPUT (format Oktober). Rencana produksi memakai **bulan sesudah** tanggal hitung (hitung Okt → rencana Nov; hitung Nov → rencana Des). Tombol rekap terpisah dihapus.
- Menu admin **STOK BODY**: upload file Stok Opname harian QC TK (PAGI/SORE). Kolom PERIKSA per type → tabel `sisa_body` → kolom SISA BODY di rekap hitung label (file terbaru pada/sebelum tanggal hitung). CE7 = jumlah semua CE7#W (P1/P2, HPC/BC) + varian; SNI = jumlah semua type CW kecuali CW52J (subset, tidak dihitung dua kali di SUM).
- Revisi 10u (4): adjust stok opname ditulis sekali untuk semua lokasi (sebelumnya satu per satu, ±10 menit di Google Sheet). Info "Terakhir di-ADJUST" di jendela Selisih dan panel ADJUST + cek aktual vs stok sistem di Laporan Stok Label. Upload Rencana Produksi dan Stok Body punya pilihan jenis: QC(+KAMA) / SK Firstfiring / SK Refiring. Rekap SK: sisa body = FF + RF, rencana FF di kolom E, RF di kolom H. Pembaca file SK bersifat umum (belum diuji dengan file SK asli).
- Menu foreman **CHECK LABEL**: pilih tanggal, pabrik, meja → stok label sistem meja itu (crosscheck), satu tabel TYPE | DIISI OLEH | SEBELUM | JUMLAH. Notifikasi bila karyawan sudah input label diterima; foreman bisa menambah/mengurangi lalu SIMPAN. Koreksi disimpan sebagai baris selisih (prn FOREMAN) di `label_meja` + riwayat `koreksi label meja`; DIISI OLEH berubah menjadi Foreman. Input asli karyawan tidak dihapus.

### Tahap 10u (revisi: pindah meja, label diterima, kecepatan)
- Pindah Meja: satu baris per type = TYPE | SISA DI MEJA | DIBAWA (tetap horizontal di HP).
- Label Diterima: type yang sudah ada di meja otomatis tampil untuk diisi jumlahnya; "+ Label" hanya untuk type baru.
- Halaman utama: data tabel dimuat paralel (`data.muat`) sebelum dihitung, sehingga lebih cepat.
- CHECK LABEL (revisi): satu tabel TYPE | STOK AWAL (akhir hari sebelumnya) | DIINPUT KARYAWAN (bisa dikoreksi foreman) | TOTAL; selalu ada satu baris kosong "+ tambah type"; SNI bisa ditambah sendiri tanpa type induk.
- SNI = SATU label "SNI" (milik semua type CW yang dicentang di Jenis Label, kecuali CW52J). Bisa dipilih sendiri lewat + Label; otomatis hadir bila ada type CW (seperti CE7 untuk label warna). Data lama "SNI CW633J" dst otomatis disatukan menjadi "SNI" saat dibaca (jumlah baris kembar dijumlahkan). Pembagi % afkir SNI = jumlah pcs bagus semua type CW operator itu hari itu.
- Penggabungan SNI lama pada hitungan opname/ADJUST memakai satu batch simpan (akhiran -00/-0000 diabaikan), jadi stok SNI lama = jumlah semua SNI di lokasi itu.
- INPUT LABEL BAGUS & STOK OPNAME LABEL: tabel dengan baris kosong. Klik kolom TYPE → type dipilih, sisa/stok sistem muncul. Label bagus: TYPE | DITAMBAH | SISA STOK | JADI. Opname: TYPE | HITUNG AKTUAL | SISTEM | SELISIH (type sama boleh diinput berulang → baris kuning, dijumlahkan, selisih berkurang). SNI otomatis hadir bersama CW, CE7 bersama label warna.
- Opname: di bawah tombol SIMPAN ada daftar BELUM DIHITUNG (type bersetok sistem yang belum masuk tabel/belum tersimpan), hilang otomatis saat type masuk tabel.
- Laporan Stok Label: tab PER TANGGAL = matriks type x tanggal 1-31 (stok akhir hari, dari satu penelusuran kejadian: stok.harian). Klik kotak -> rincian Foreman/meja + PIC meja (alamat terakhir operator, maks 14 hari) + info ADJUST (sistem -> aktual). Tanggal ber-◆ = ada ADJUST; kotak hijau = type yang di-ADJUST.
- Stok Label PER TANGGAL: hari libur (jadwal Sabtu/Minggu atau mayoritas X di jadwal, dan tanpa pemakaian SAP/afkir/ADJUST) dikosongkan. Klik kotak -> pop-up RINCIAN: stok awal (sisa hari sebelumnya) -> masuk / keluar / pakai SAP / afkir / koreksi (ADJUST) -> sisa, per Foreman dan meja beserta karyawan, daftar kejadian hari itu, dan pemakaian SAP yang belum terpetakan ke meja. Tombol Sebelumnya/Berikutnya untuk menelusuri hari. Kejadian stok kini membawa keterangan (kategori, karyawan, info) di core/stok.py (_ledger, rincian).
- Halaman Foreman: menu baru PERBAIKAN DATA (pindah stok meja -> meja lain / tarik ke Foreman; koreksi entri label diterima: type, jumlah, meja, karyawan, atau hapus).

### Tahap 10u – Pemakaian label hanya dari OP100
- Pengurangan stok label dari SAP memakai **pcs bagus (kolom TOTAL) baris OP100 saja**: Lokasi "QC OP100" (QC) dan "QCSK OP100" (SK). OP lain (mis. OP120) tidak mengurangi stok.
- Pemakaian afkir = lengket + garis + kotor + proses (semua kategori) pada hari itu.
- Laporan % afkir/hasil lain tidak berubah (flag `op100` hanya dipakai `core/stok.py`).

### Tahap 10u (lanjutan)
- **Tanggal hasil kerja = Transaction Date** (`logic.hasil_bulan`, juga riwayat Google Sheet). Berlaku untuk semua bulan (dihitung ulang dari data tersimpan). Label/stok tetap memakai Posting Date (`posting=True`) karena shift dihitung sendiri oleh modul label.
- **% afkir & pemakaian label**: pcs bagus hanya OP100 (default `op100=True` di `core/laporan.py`).
- **SK**: sisa label di meja SK (pabrik "QC SK") otomatis kembali ke Foreman SK di akhir tiap hari (`stok._sapu_sk`). QC tetap punya sisa di meja.
- **Label & stok memakai Transaction Date** (SAP pcs bagus OP100, afkir `label_afkir.tgl`, `sap_hari`, peta meja). `tgl_posting` tetap tersimpan tapi tidak dipakai hitungan.
- Input label diterima: bila tanggal itu sudah pernah diinput, muncul notice berisi riwayat (jam, jumlah) dan total baru; input baru ditambahkan, bukan mengganti.
- Data lama yang kolom trx-nya kosong/sama dengan tgl diisi ulang dari kolom asli "SAP | Transaction Date" (`data._lengkapi_trx`).

### Tahap 10v – Laporan Rekapan Pemakaian Label
- Menu baru di app Laporan: **Rekapan Pemakaian** (`halaman_lap_pakai.py`, `core/rekap_pakai.py`, `core/rekap_pakai_xlsx.py`). QC / SK / Gabungan; halaman menampilkan kolom E–U; Excel (satu bulan atau setahun) berisi semua kolom dengan rumus nyambung + sheet REKAPAN PER BULAN.
- Sumber: G rencana (QC blok QC, SK Firstfiring), H/Y hitung aktual (label_hitung), I label_terima, J SAP OP100 'Total', K = SAP M+LA+LB+F (CW & CE9), L/M/N input afkir foreman, O–S SAP 'Afkir Total' per OP (105/110/115/120/107), AG–AM stok body akhir bulan.
- Stok Body: parser membaca PERIKSA+PL, PERBAIKAN, GERINDA, CEK ULANG, TDK SET CR, TAP, KIRIM (OP107 = TDK SET CR, IJP → JP). **Upload ulang file akhir bulan** agar kolom baru tersimpan.
- Januari–Oktober: `assets/rekap_pakai_riwayat.json` (dari file REKAPAN lama, gabungan QC+SK).
- Aturan: CE7 = CE7 + warna; SNI = CW kecuali CW52J; label warna di SAP kini juga mengurangi CE7 (`laporan.pasangan`); afkir proses berlaku untuk CW dan CE9.

## Tahap 10w — Koreksi stok & notifikasi stok minus (halaman Foreman)
- **Perbaikan Data → Koreksi label diterima**: sesudah simpan tampil tabel *stok sebelum → sesudah*. Bila ada opname ADJUST bertanggal sesudah entri itu yang menetapkan stok (menimpa), muncul peringatan. Catatan: koreksi hanya memindahkan sebaran stok (Foreman ⇄ meja / antar type); total stok per type hanya berubah oleh pemakaian SAP, opname, atau label diterima dari packing.
- **Perbaikan Data → Koreksi stok opname** (baru): ubah jumlah aktual satu type pada opname yang sudah diinput (juga yang sudah di-ADJUST), tambah type yang terlewat. Tercatat di riwayat.
- **Notifikasi Stok** (menu baru di roda Foreman): pemakaian SAP di meja QC yang melebihi stok meja. (1) Ada meja QC lain yang punya type itu → SETUJUI mencatat Pindah Label meja asal → meja ini. (2) Tidak ada meja yang punya stok → SETUJUI mencatat label diterima meja dari Foreman. ABAIKAN menyimpan keputusan di tabel `label_notif`. SK tidak dihitung (sisa meja SK otomatis kembali ke Foreman SK).

- 10x: notifikasi kini dihitung per meja per hari dari saldo akhir hari (pemakaian SAP + afkir, setelah ADJUST opname), muncul juga sebagai banner di halaman Foreman. Header tabel Rekapan Pemakaian tidak lagi tertimpa kolom TYPE saat di-scroll.

## Tahap 10y — Laporan stok per meja, afkir proses SAP, info stok di input label
- **Afkir aktif di ledger stok**: selain label afkir input foreman, *afkir proses dari SAP* (M+LA+LB+F, type CW/CE9 beserta CE7/SNI pendamping) untuk karyawan/hari/type yang belum punya baris input afkir kini ikut mengurangi stok meja (dibebankan ke meja operator hari itu). Berlaku di semua laporan stok, notifikasi, opname, dan Excel karena semuanya memakai ledger yang sama.
- **Stok Label → PER MEJA**: matriks MEJA + TYPE × tanggal 1..31 (stok akhir hari). Klik kotak → rincian: PIC, stok awal, menerima, dipindah keluar, pakai SAP, afkir, sisa, daftar kejadian; tombol ◀ Sebelumnya / Berikutnya ▶. Filter bulan, pabrik, meja.
- **Input label (halaman utama)**: tabel stok meja: stok awal (sisa kemarin), menerima hari ini, stok saat ini + keterangan terpakai/keluar.

## Tahap 10z — Akun atasan (QC-SUTANTO)
- `QC-SUTANTO` (akun di tabel karyawan, password yang sama dengan halaman utama) masuk sebagai **admin penuh**: langsung ke halaman admin, bisa ke halaman Foreman, Laporan, dan Halaman Utama tanpa login ulang (token ?t=). Diatur di `core/akses.py: USER_ATASAN` atau Secrets `[admin] atasan = ["QC-SUTANTO"]`.
- Bila login Google aktif, tambahkan email Google atasan ke `[admin] emails`.
- Di halaman utama, token atasan membawa PRN-nya sendiri (bukan PRN admin utama).
- Tombol Laporan / Halaman Utama di halaman admin muncul bila Secrets `url_laporan` dan `url_utama` terisi (lihat tahap 9d); `kunci_masuk` harus SAMA di ketiga app.

## Tahap 10z+ — Sesi 30 menit dengan hitung mundur
- Login admin/foreman berlaku **30 menit sejak login**; berpindah app (admin ⇄ laporan ⇄ utama) tidak perlu login ulang dan **tidak memperpanjang** batas itu (batas ikut di token). Kotak kecil "SESI mm:ss" di pojok kanan atas menghitung mundur (kuning < 5 menit, merah < 1 menit). Habis → halaman dimuat ulang → kembali ke login.
- Bila token ditolak (kunci_masuk beda antar app / kedaluwarsa), layar login menampilkan penjelasannya. Di bar atas muncul peringatan bila url_* terisi tetapi kunci_masuk belum ada.
- Catatan teknis: JS di st.html tidak boleh memuat karakter `<` (disaring); gunakan `>` / createElement.

## Tahap 10z3 — Stok per meja disederhanakan
- Stok Label → PER MEJA: baris = meja saja, kolom = tanggal; angka = total pcs semua type di meja pada akhir hari (merah bila ada type yang minus). Klik angka → tabel TYPE, STOK AWAL, DITERIMA, PAKAI SAP, AFKIR, SISA, PIC + baris TOTAL, dengan tombol ◀ Sebelumnya / Berikutnya ▶ antar tanggal.

## Tahap 10z4 — Halaman Afkir Label
- Judul **Afkir Label**; rentang tanggal dihapus (periode bulan sudah ada). Pilihan pabrik: Pabrik 1, Pabrik 2, SK, Gabungan; pilihan jenis: Label Kotor, Lengket, Garis, Proses, Total.
- Tabel: TYPE × tanggal 1..N × TOTAL (+ baris TOTAL). Klik angka → siapa yang mengafkirkan dan berapa pcs (tabel Total: nama jenis afkir dan jumlahnya). Klik TOTAL → rincian sebulan. Proses dari SAP ikut bila belum diinput foreman. Pabrik ditentukan dari alamat meja karyawan hari itu; tanpa alamat hanya muncul di Gabungan.

## Tahap 11 — Input label dari Foreman / meja lain, Laporkan, evaluasi, sesi login
- **Input Label** (`core/label_ui.py::form_terima`): pilih asal **Foreman** atau **Meja lain**. Foreman: tabel stok meja (TYPE | AWAL | TERIMA diketik | SEKARANG otomatis) dan baris "+ Tambah type" (CE7/SNI pendamping ikut otomatis). Meja lain: pilih type → tabel MEJA·PABRIK | STOK | DIAMBIL | SISA per type; SIMPAN mencatat **Pindah Label** dari tiap meja asal ke meja karyawan (`stok.terima_dari_meja_lain`, validasi stok dulu).
- **Laporkan stok tidak sesuai**: tombol di kedua mode → tabel baru `label_lapor` (id, tgl, waktu, prn, nama, pabrik, meja, label, sistem, aktual, catatan, status, oleh, waktu_selesai). Tidak mengubah stok. Muncul di **Notifikasi Stok** foreman (bagian LAPORAN KARYAWAN; banner dan angka di roda ikut dihitung). KOREKSI STOK = hitung opname + ADJUST hari ini untuk meja/type itu (status `dikoreksi`); SELESAI = tutup tanpa koreksi.
- **Evaluasi karyawan** (halaman admin) dirapikan: satu kartu per memo, tab Menunggu/Disetujui/Ditolak, tombol SETUJUI/TOLAK besar, hapus dipindah ke menu ⋯ dengan konfirmasi, tombol SIMPAN KEPUTUSAN.
- **Sesi login**: halaman admin/foreman **tanpa batas waktu dan tanpa hitung mundur**. Sesi 30 menit + hitung mundur hanya di halaman utama dan laporan bila dibuka lewat tombol dari halaman admin (dihitung sejak tiba). Dibuka langsung (login sendiri) = tanpa batas. Tiket pindah app berlaku 4 jam sejak halaman admin dimuat (`UMUR_TIKET`).
- Revisi 11b: **Dari meja lain** — type dipilih satu per satu lewat "+ Tambah type" (pilihan menutup sendiri setelah satu type dipilih; tombol Hapus per type). Tabel "Stok label di meja ini" di atas ikut berubah langsung sesuai isian DIAMBIL (type baru muncul hijau "belum disimpan", hilang lagi bila DIAMBIL dikembalikan ke 0).
- Revisi 11c: Dari meja lain menampilkan SATU type sekali waktu dengan tombol **Ganti type**; jumlah DIAMBIL tersimpan sementara di sesi (muncul hijau di tabel atas) dan tidak hilang saat ganti type; permanen (Pindah Label per meja asal) saat SIMPAN PERPINDAHAN; DIAMBIL 0 = batal.
- Revisi 11d: Stok Label → PER MEJA → jendela meja: kolom **DIAMBIL** (label keluar dari meja itu) dipisah dari DITERIMA, plus tabel "Label yang diambil dari meja ini" (jam, type, jumlah, diambil oleh, dipindah ke meja mana, keterangan pindah label / dibawa pindah meja) dari `stok.keluar_rinci`.
- Revisi 11e: bilah atas foreman kini punya Laporan + Halaman Utama (dari app laporan: Halaman Foreman/Admin + Halaman Utama). Pemilih type baru `label_ui.pilih_type` (tombol selebar layar → jenis → daftar type sebagai tombol sentuh, tanpa papan ketik) dipakai di input label (Foreman / meja lain) dan tabel foreman (Label Bagus, Diinput karyawan).

## Tahap 11f
- Perbaikan bug: pemakaian SAP (pcs bagus + afkir proses) kini ikut mengurangi stok meja walau operator tidak punya input alamat di hari itu — dipakai meja terakhir operator (maks. 14 hari ke belakang), sama seperti PIC. Berlaku juga di Afkir Label.
- Stok Label › Per Meja: kolom DITERIMA dipecah jadi DARI FOREMAN dan DARI MEJA LAIN (asal meja + jumlah), ditambah kolom PIC PINDAH (yang memindahkan) di samping PIC (menerima/memakai).

## Tahap 11g
- Pemakaian SAP (pcs bagus + afkir proses) operator yang tidak input alamat meja kini dipetakan lewat STOK meja (tanpa batas 14 hari): meja terakhir operator bila stok type itu cukup; bila hanya satu meja yang cukup, meja itu; bila beberapa / tidak ada yang cukup, sistem memilih tebakan dan masuk lonceng Notifikasi Foreman ("Meja pemakaian SAP").
- Foreman / admin bisa menetapkan meja (tabel baru `label_pakaimeja`: tgl, prn, label, pabrik, meja, oleh, waktu — buat tab di Google Sheet bila perlu). Bila stok meja pilihan tidak cukup muncul peringatan. Daftar "Ubah meja pemakaian SAP lainnya" untuk mengubah yang otomatis.
- Stok Label › Per Meja: kolom DARI FOREMAN, DARI MEJA LAIN (asal meja + jumlah), PIC MENERIMA, PIC MEMAKAI.

## Tahap 11h-11j (lembar stok baru 20 Nov)
- Stok dihitung dari lembar baru: `stok.MULAI` = 2026-11-20 (env `QC_MULAI_STOK`). Kejadian sebelum tanggal itu diabaikan oleh stok; REKAP PEMAKAIAN bulanan tetap penuh sebulan (tidak memakai stok). Setelah data 1-20 Nov dirapikan, ubah MULAI ke 2026-11-01.
- Hasil hitung aktual (ADJUST) tanggal T = stok akhir SHIFT B (pagi) = stok awal shift C. Pemakaian sore (SAP kolom Shift = C; input afkir shift Sore) tetap dikurangkan setelah angka adjust (berlaku seterusnya).
- Saat ADJUST: type yang tidak dihitung di lokasi itu otomatis 0; meja yang tidak dihitung sama sekali dianggap 0 (ada daftar & konfirmasi sebelum ADJUST). Foreman yang tidak dihitung tidak berubah. ADJUST tetap opsional; Perbaikan Data > Koreksi stok opname dapat mengisi ulang nilai type.
- Selisih Stok Opname: kolom SISTEM = stok sistem sebelum adjust (kejadian sebelum T + pagi T), AKTUAL = hasil hitung; type yang tidak dihitung muncul dengan aktual 0.
- Per Meja: pada meja ter-adjust, STOK AWAL = hasil hitung - pergerakan pagi; bila negatif, stok awal 0 dan selisihnya tampil di kolom KOREKSI. Kolom: DARI FOREMAN, DARI MEJA LAIN (asal+jumlah), PIC MENERIMA, PIC MEMAKAI.
- Pemakaian SAP tanpa input alamat dipetakan ke meja lewat stok (lonceng foreman bila perlu dicek; foreman/admin dapat menetapkan meja: tabel label_pakaimeja).

## Tahap 11k
- Label masuk meja (diterima dari Foreman, dari meja lain, pindah label, pindah meja operator) milik karyawan yang bekerja shift C (kolom Shift SAP = C pada Transaction Date hari itu) dihitung SETELAH hasil hitung aktual (opname = stok akhir shift B), jadi menjadi tambahan stok awal sore. Tanpa baris SAP = pagi.
- Perbaikan Data (halaman Foreman) > Pindah / tarik stok meja: daftar semua pemindahan pada tanggal yang dipilih dengan tombol Hapus (tercatat di riwayat "hapus pemindahan").

## Tahap 11l
- Stok Label › Per Meja dipisah per shift: SHIFT B (PAGI) = stok awal (sisa kemarin), dari Foreman, dari meja lain, diambil, pakai SAP, afkir, STOK AKHIR (sistem), HITUNG AKTUAL + SELISIH (kolom ini hanya muncul bila meja itu di-opname hari itu), lalu SHIFT C (SORE) = stok awal sore (= hasil hitung aktual / stok akhir pagi), diterima, diambil, pakai, afkir, SISA AKHIR HARI. Tabel sore hanya tampil bila ada pergerakan sore. Hari pertama lembar stok (20 Nov): stok awal dihitung mundur dari hasil hitung.
- `stok.meja_ringkas` kini juga mengembalikan p (blok pagi), s (blok sore), akhir_pagi, aktual, sistem_pagi.

## Tahap 11m
- Kecepatan: `label.ket_label` memakai kamus (bukan filter pandas tiap panggilan) -> hitung buku stok ±5x lebih cepat; jumlah notifikasi (stok minus / laporan / pemakaian SAP) disimpan 20 detik dan dibuang saat ada simpan stok.
- Perbaikan Data > Pindah: daftar "Riwayat pemindahan" kini menampilkan 30 hari terakhir (semua tanggal, tampil tanggalnya), bukan hanya tanggal form.
- Banner "Tinjau" di bawah carousel dihapus (dobel dengan kartu NOTIFIKASI STOK).

## Tahap 11n
- Jendela STOK LABEL MEJA (halaman Laporan > Stok) kini punya bagian **KOREKSI PEMINDAHAN LABEL**: semua pemindahan pada tanggal itu yang melibatkan meja (asal atau tujuan) bisa diubah jumlahnya (Simpan) atau dihapus (🗑 > YA, HAPUS). Tabel di atasnya langsung berubah, dan muncul ringkasan stok sebelum -> sesudah. Tercatat di riwayat (`ubah pemindahan` / `hapus pemindahan`). Halaman ini sudah khusus Admin/Foreman.
- `stok.pindah_ubah(id, jumlah, oleh)`; menambah jumlah ditolak bila melebihi stok meja asal.
- Cakupan tahap 1: hanya pemindahan (label_pindah). Penerimaan label & jenis baris lain menyusul.

## Tahap 11o
- Jendela NOTIFIKASI STOK sekarang dibuka dengan **PEMAKAIAN SAP PER KARYAWAN**: matriks karyawan x tanggal berisi total pcs bagus SAP (OP100). Merah = meja perlu dicek, biru = sudah diputuskan Foreman. Klik angka -> rincian per type (type, warna, pabrik, forming, operation, pcs bagus) + **meja pemakaian** (terisi otomatis dari input karyawan / tebakan sistem), **stok awal** dan **stok akhir** meja.
- Meja bisa diganti, dan bisa **dipecah** (karyawan pindah meja dengan type yang sama): mis. 90 pcs = 40 di Meja 4 + 50 di Meja 5. Baris terakhir otomatis = sisanya. Pasangan label (SNI, CE7) ikut dipotong dari meja yang sama. Tombol "Kembalikan ke otomatis" menghapus keputusan.
- Data: `label_pakaimeja` kini punya kolom `jumlah` (kunci: tgl, prn, label, pabrik, meja). Kosong = seluruh pemakaian. Sheet lama otomatis ditambah kolom `jumlah` saat simpan pertama.
- `stok.pakai_bagi / pakai_hapus / pakai_matriks / pakai_rinci`; kartu lama "MEJA PEMAKAIAN SAP" dihapus. Stok minus dan laporan karyawan tetap di jendela yang sama (di bawah matriks).

## Tahap 11p
- Halaman utama > INPUT LABEL: bila karyawan hari itu sudah memakai meja lain (input label / afkir) dan belum mencatat Pindah Meja dari meja itu, muncul pengingat "Pindah meja? Isi tab PINDAH MEJA" (tidak memblokir).
- Matriks PEMAKAIAN SAP PER KARYAWAN: angka bertanda ⇄ = karyawan sudah mencatat Pindah Meja sendiri.
- `stok.meja_lain_belum_pindah`, `stok.pindahmeja_set`.

## Tahap 11q
- Laporan % AFKIR LABEL: pilihan Bagian kini QC / QC SK / **Gabungan**, plus baris total afkir (kotor, lengket, garis, proses) yang bisa dicocokkan dengan halaman AFKIR LABEL (pilihan Gabungan = QC + QC SK).

## Tahap 11r
- AFKIR LABEL: pilihan baru **Type label / Karyawan** (kolom pertama). Mode Karyawan: nama x tanggal berisi pcs afkir (Label Kotor / Lengket / Garis / Proses / Total), pilihan Pabrik tetap. Urutan: QC dulu lalu SK; di tiap bagian dikelompokkan menurut type yang paling banyak diperiksa (pcs bagus SAP, tanpa SNI; type tidak ditampilkan). Subtotal per bagian pada Gabungan. Klik angka -> rincian per type. Tanpa warna.
- Unduh Excel AFKIR LABEL kini sama dengan tampilan layar (kosong bila 0).
- % AFKIR LABEL: tombol baru "Tampilan tabel ini (sama dengan layar)" (nama x tanggal, RATA RATA, persen berwarna hijau/merah). Tombol unduh CSV bawaan tabel disembunyikan di kedua halaman.
- Menu "Afkir Kotor (pcs)" diganti nama menjadi "Label Afkir (pcs)" (alamat halaman tetap /kotor).

## Tahap 11t — Meja pemeriksaan per type (diisi karyawan)
- Dialog Hasil Kerja (halaman utama): kolom baru **PABRIK MEJA** dan **MEJA** per type OP100; merah "belum diisi" bila kosong (mulai 2026-12-01, env `QC_MULAI_PERIKSA`).
- Di bawah tabel: isian pabrik + meja per type, satu tombol SIMPAN. Hanya pemilik (login) atau admin; karyawan sampai 7 hari ke belakang, admin bebas.
- Dasar pemotongan stok meja: keputusan Foreman > isian karyawan > alamat input label hari itu > otomatis. Label pasangan (SNI/CE7) ikut meja yang sama.
- Foreman: matriks Pemakaian SAP menandai sel kuning = meja pemeriksaan belum diisi.
- Google Sheet: tab baru `label_periksameja` (header: tgl, prn, label, pabrik, meja, oleh, waktu); `label_pakaimeja` perlu kolom `jumlah`.

## Tahap 11u — Pabrik/Meja klik di tabel Hasil Kerja + percepatan
- Kolom PABRIK dan MEJA di depan tabel (sebelum TYPE). Klik kotak → pilih pabrik / meja → langsung tersimpan (`label_periksameja`). Tanpa tombol simpan; bagian isian di bawah tabel dihapus.
- Isi otomatis dari INPUT LABEL hari itu (biru), boleh diubah (hijau). Merah putus-putus = belum diisi (wajib, mulai `QC_MULAI_PERIKSA`). Hari yang sudah punya input label tidak lagi ditandai "belum" di matriks Foreman.
- Percepatan: `core/data.py` memakai data lama langsung (maks 30 menit) sambil menyegarkannya di latar belakang, jadi halaman tidak menunggu bacaan Google Sheet saat tembolok 60 detik habis. Penulisan di sesi yang sama tetap langsung terlihat.

## Tahap 11v — Stok Label Meja: kolom KOREKSI + Telusuri kejadian
- Dialog Stok Label Meja (shift B dan C) kini punya kolom **KOREKSI** (sebelumnya tersembunyi sehingga STOK AKHIR tampak tak sesuai: 87 − 94 ≠ 61).
- Expander "Telusuri semua kejadian meja ini hari ini": semua kejadian meja itu (urut waktu) + saldo berjalan per type (`stok.kejadian_meja`).
- Sumber koreksi: ADJUST/opname (SET), koreksi sisa fisik saat Pindah Meja (PM_KOREKSI), RESET.

## Tahap 11w — Koreksi Pindah Meja dihitung ulang (bug stok SNI Meja 9, 30-11)
- Sebab: `koreksi`/`bagus` pada isian Pindah Meja disimpan sebagai "foto" stok saat operator mengisi. Bila stok berubah sesudahnya (label masuk, koreksi foreman), angka tersimpan basi (mis. SNI +68 padahal sisa fisik 74 = stok 87 − 13).
- Kini koreksi dihitung ulang di ledger (`_selesaikan_pm`): sisa fisik − (saldo awal hari + label masuk/keluar yang jamnya ≤ jam pindah + pemakaian operator itu di meja tsb). Label yang datang SESUDAH operator pergi tidak ikut. Bisa plus atau minus. Nilai `koreksi` di Sheet diabaikan.

## Tahap 11x — Bagi meja, notifikasi minus, Telusuri stok, laporan afkir body proses
- **Hasil Kerja (halaman utama)**: kolom PAB. SAP dihapus; kolom PCS BAGUS setelah PERIKSA. Angka PERIKSA bisa diklik → panel pembagian di bawah tabel (bukan popup, karena Streamlit tidak mengizinkan dialog di dalam dialog). Tiap baris = pabrik + meja + jumlah; jumlah dibagi menurut pcs bagus; tiap bagian mengurangi stok label meja masing-masing (tabel `label_bagimeja`: tgl, prn, label, no, pabrik, meja, jumlah, oleh, waktu). Prioritas ledger: `label_pakaimeja` > `label_bagimeja` > `label_periksameja` > alamat meja > otomatis. Pembagian berlaku per label (semua baris label yang sama). Afkir proses tetap di bagian pertama.
- **Notifikasi minus ke Foreman**: saat operator menerima label melebihi stok Foreman, muncul peringatan di form terima; Foreman melihatnya di Notifikasi (`stok.foreman_minus`), ikut dihitung di hub.
- **Telusuri stok** (Notifikasi → Telusuri stok): pilih pabrik/wilayah + type → urutan tanggal: stok awal, masuk, keluar, meja/penerima, sisa di meja, saldo akhir, dan tanggal type habis (`stok.telusur`). **Tambah stok masuk**: sumber Packing / SK / Gudang konsumen, masuk ke Foreman terpilih (`stok.stok_masuk_simpan`; `label_terima` kini punya kolom `sumber`, `catatan`).
- **Laporan Afkir Body Proses** (`halaman_lap_bodyproses.py`, menu Laporan): karyawan × tanggal 1–31 + TOTAL; Operation berurutan 105 Perbaikan, 110 Gerinda, 115 Cek Ulang, 120 TAP, 107 Settingan; pilihan Gabungan atau per OP; QC lalu QC SK dengan subtotal; klik angka → rincian OP, type, jumlah, jenis afkir (mis. YB(13)); unduh Excel.
- Sheet yang perlu disiapkan: tab baru `label_bagimeja`; kolom baru `sumber`, `catatan` di `label_terima`.

## Tahap 11y — Laporan Afkir Body Proses: kelompok per Operation, QC/SK menurut jadwal
- Baris dikelompokkan: bagian (QC lalu SK) → Operation utama orang itu di SAP (105 Perbaikan, 110 Gerinda, 115 Cek Ulang, 120 TAP, 107 Settingan; dipilih dari Operation yang paling sering dikerjakan bulan itu) → nama A-Z. Tiap kelompok punya baris judul biru.
- QC/SK kini mengikuti tabel `bagian` (dari file jadwal kerja, via `logic.info_karyawan`); bila orang belum ada di jadwal, dipakai grup SAP yang paling sering. Sebelumnya: SK bila ada satu baris SAP bergrup SK (membuat orang QC seperti Pandu masuk SK).

## Tahap 11z — Telusuri stok model tabel + perbaikan tampilan HP
- **Notifikasi → Telusuri stok**: tabel baru (`stok.telusur_tabel`), satu baris per transaksi / per meja per shift, DIURUT MENURUT JAM transaksi dalam sehari (Packing / SK / keluar ke SK bisa di mana saja). Kolom: TANGGAL, JAM, STOK AWAL FOREMAN, SUMBER IN (Packing / SK-QC / Meja / Koreksi), IN, KELUAR (meja tujuan, atau "→ SK"), MEJA, STOK AWAL MEJA (otomatis = sisa meja sebelumnya), SAP, AFKIR, PINDAH / KOREKSI, SISA MEJA, SISA TERAKHIR (= Foreman + semua meja), SHIFT, OPERATOR, KETERANGAN. Baris SUMMARY per tanggal, juga untuk hari tanpa transaksi sampai hari ini (saldo terbawa). Merah = sisa meja minus, oranye = stok Foreman minus saat keluar tercatat; baris sesudah minus tetap tampil (tanpa tombol penutup).
- Jam diambil dari jam input terima label / distribusi / pindah label / pindah meja / ADJUST (kejadian ledger kini membawa penanda jam `@HH:MM`). Pemakaian SAP & afkir tidak punya jam → memakai jam awal shift (B 07:00, C 13:00) bertanda ~.
- Tambah stok masuk: sumber Packing atau Dari SK/QC (Gudang konsumen dihapus). `label_terima.sumber/catatan` tampil di keterangan.
- Hasil Kerja di HP: tiap baris tabel kini selebar minimal 860 px dan bisa digeser ke samping (sebelumnya kolom menumpuk).

## Tahap 11z3 — Opname: SISTEM dihitung ulang; riwayat terima menurut tanggal
- SELISIH STOK OPNAME: kolom SISTEM kini dihitung ulang dari data terkini (`saldo_pagi`), bukan salinan saat hitungan disimpan. Perbaikan transaksi/penerimaan sesudahnya langsung tampak (kasus CE6 −17 padahal Telusuri sudah 4).
- Input label → Terima dari packing: riwayat menampilkan penerimaan pada TANGGAL yang dipilih (bukan satu bulan), tata letak baris ringkas satu baris (type, jumlah, jam · pencatat · sumber, hapus) dan tetap satu baris di HP.

## Tahap 11z4 — Ubah penerimaan label (Input label → label diterima)
- Tiap baris riwayat penerimaan punya tombol ✎ (ubah) selain ✕ (hapus). Form UBAH PENERIMAAN: type, jumlah, tanggal. Jam dan pencatat asli tetap; kolom `sumber`/`catatan` ikut terbawa. Boleh untuk penerimaan lama maupun bulan berjalan (`stok.terima_ubah`).
- Bila tanggal lama/baru sudah dilewati ADJUST stok opname terakhir, muncul peringatan (SISTEM opname pada tanggal itu ikut berubah).
- Perubahan dicatat di label_riwayat (jenis "ubah label bagus": sebelum → sesudah, pengubah).

## Tahap 11z5
- Riwayat penerimaan label bagus: tombol ✎ mengubah baris itu **di tempat** (Type · Jumlah · Tanggal jadi isian, ✓ simpan, ✗ batal); peringatan ADJUST tetap.
- Rekapan pemakaian label: rencana produksi lama tidak lagi bertahan. Penyebab: upload ulang yang pabriknya terbaca lain meninggalkan baris lama (dijumlah dengan yang baru) dan laporan membaca tembolok lama. Kini file bernama sama menggantikan baris lama, pabrik & bulan bisa dikoreksi di layar upload, laporan membaca rencana langsung dari penyimpanan, dan menampilkan file rencana yang dipakai.
- Akumulasi mingguan: centang Minggu 1–5 di atas tabel. Minggu = **Sabtu–Jumat** (sama dengan kolom Minggu I–V di file rencana; dicek cocok untuk Nov 2026), minggu 1 = tanggal 1 s.d. Jumat pertama. Rencana, pengambilan, bagus, afkir = jumlah tanggal terpilih. Kolom STOK = stok sistem akhir (shift B) hari terakhir minggu terakhir terpilih (`stok.saldo_akhir_dept`, ledger yang sama dengan Telusur Stok), bukan penjumlahan. Tanpa centang = sebulan penuh seperti semula. Excel tetap sebulan penuh.

## Tahap 11z6
- Halaman utama › Hasil Kerja Harian: memilih pabrik lalu meja membuat **halaman putih**. Penyebab: callback memanggil `st.toast` (menampilkan elemen di dalam callback saat fragment rerun → frontend Streamlit error `setIn cannot be called on an ElementNode`). Kini pesan disimpan di `session_state["hk_toast"]` dan ditampilkan di badan dialog. Aturan: jangan tampilkan elemen (toast/error/dll) di dalam callback `on_click`/`on_change`.
- Lebih ringan: tiap kotak PABRIK/MEJA kini satu widget (segmented control / pills) menggantikan 3 + ~20 tombol per baris (≈ 25 elemen per baris → 2), jadi dialog lebih cepat dirender dan klik lebih responsif.
- (11z6) Stok label meja: pcs bagus SAP satu type tidak memotong meja type itu bila operator menerima type lain di meja lain pada hari yang sama. Penyebab: alamat operator hari itu = satu meja (yang terakhir diinput). Kini ada alamat per label (`stok._peta_meja_label`): pemakaian tiap type memotong meja tempat type itu diterima; type tanpa input label tetap memakai meja terakhir operator. `_pemakaian` di-memo 20 detik agar ledger lebih ringan.

## Tahap 11z7 — rincian per transaksi (stok label)
- `core/stok.py::transaksi_baris(lb, sejak, sampai, lokasi_ok)`: satu pembentuk baris untuk dua halaman. Satu baris = satu transaksi per posisi (Foreman / meja); pemakaian SAP dan afkir operator digabung ke barisnya di posisi yang sama (bila tidak ada baris operator itu, tampil sendiri). Tiap baris membawa AWAL dan SISA posisi itu (AWAL + MASUK − KELUAR − SAP − AFKIR ± KOREKSI = SISA) dan SISA TOTAL semua posisi. Diuji: saldo akhir sama dengan ledger untuk semua type x tanggal data uji.
- Laporan QC > Stok label: tab diurutkan PER MEJA, PER TYPE (dulu PER TANGGAL), DI MANA SAJA, TOTAL PER LABEL. Rincian klik kotak = tabel per transaksi: baris stok awal (bila tidak 0) -> transaksi -> baris SISA tiap posisi -> TOTAL SISA HARI INI (sama dengan angka matriks). Tombol Sebelumnya/Berikutnya menampilkan tanggal tujuan.
- Foreman > Telusuri stok: tabel per transaksi, kolom IN dan KELUAR tepat sesudah STOK AWAL, KETERANGAN "Dipindah ke / dari Meja N · Pabrik N", PIC yang memindah / menerima di kolom PIC, SISA POSISI dan SISA TOTAL, baris TOTAL HARI INI per tanggal.
- (11z7) Catatan baris KIRIM_MEJA / TERIMA_MEJA mengikuti tanda jumlah: jumlah negatif (label kembali ke Foreman) = "Diterima dari Meja N · Pabrik N" / "Label dikembalikan ke Foreman", bukan "Dipindah ke".
- (11z7) Laporan QC > Stok label: tombol ↻ Segarkan (buang tembolok data + memo stok, baca ulang dari Sheet tanpa login ulang).
- (11z7) Dialog Stok label meja: kolom DARI FOREMAN tidak lagi menjumlah bersih. Bila di hari itu ada masuk DAN koreksi minus label diterima, tampil "+319 / −319" (dulu +319 −319 = "–").
- (11z7) Lonceng NOTIFIKASI STOK: bagian baru "KARYAWAN BEKERJA TANPA INPUT LABEL" = semua pemakaian SAP yang hari itu tidak punya alamat meja (tanpa input label / afkir / pindah meja / isian meja). Meja tebakan sistem tetap dipakai sementara agar stok terpotong, tombol Tentukan membuka editor meja foreman (bisa dipecah). Sel matriks Pemakaian SAP untuk kasus ini kini merah.
- (11z7) Foreman > Perbaikan Data Label: tab baru "Hapus tindakan". Pilih tanggal + type (+ posisi / jenis opsional) -> daftar semua tindakan (label diterima, pindah label, stok masuk, distribusi, pindah meja, afkir) urut jam; Hapus membuka konfirmasi dengan pratinjau perubahan stok (sekarang -> sesudah) dan peringatan opname ADJUST sesudahnya. Pemakaian SAP tidak ada di daftar. `core/stok.py::tindakan_daftar / tindakan_hapus`. Diuji pada salinan data uji: perubahan stok nyata = prediksi untuk label diterima, pindah label, distribusi, afkir.

## Tahap 11z8 — sinkron afkir proses
- `core/laporan.py::tabel`: kolom Proses SELALU dari SAP (M+LA+LB+F, OP100), sama dengan kolom K Rekapan Pemakaian. Dulu baris yang punya input foreman memakai angka Proses tersimpan (salinan saat input, bisa basi / diubah), sehingga halaman Afkir Label per karyawan/type tidak sama dengan Rekapan. Dicek dengan file November: sebulan, Minggu 1-5, QC+SK gabungan sama persis (440 pcs = lengket 29 + garis 16 + kotor 284 + proses SAP 58 + proses SNI 53).
- Catatan: baris SNI = label SNI sendiri; proses SNI = jumlah proses semua type CW (1 closet CW memakai 1 label CW + 1 label SNI), jadi sengaja ikut dihitung.
- Belum diubah: pemotongan stok (ledger) untuk baris yang punya input foreman masih memakai angka Proses tersimpan.

## Tahap 11z9 — Input Label: kotak TERIMA kosong lagi + jendela menutup setelah simpan
- `core/label_ui.py::form_terima`: setelah SIMPAN, kunci kolom TERIMA diganti (nonce `{kp}_nn`) sehingga isian lama pasti kosong (menghapus key saja tidak mengosongkan kotak, akibatnya CE7 yang sudah tersimpan 20 pcs ikut tersimpan lagi). Simpan dari Foreman maupun Meja lain memakai `st.rerun()` penuh, jadi jendela (Kegiatan Hari Ini / Hasil Kerja) menutup.
- Tab Pindah Label dan Pindah Meja diperlakukan sama (kotak jumlah / sisa / dibawa dikosongkan lewat nonce, jendela menutup setelah simpan).

### Tahap 11z10
- Rekapan Pemakaian → Unduh Excel: bila minggu dicentang, file Excel hanya berisi minggu terpilih (sama dengan tabel di layar). Stok = stok sistem akhir tanggal terakhir; stok akhir aktual & stok body dikosongkan. Nama file memuat minggu (mis. `..._2026-12_minggu2.xlsx`). Tanpa centang / "Semua bulan" = sebulan penuh seperti sebelumnya.

### Tahap 11z11
- Menu Kolaborasi dihapus (terwakili Rekapan Pemakaian).
- Rekapan Pemakaian: pilihan tampilan **Ringkas | Lengkap**. Ringkas menyembunyikan Perbaikan, Gerinda, Cek Ulang, TAP & TAD, Setting CR; TOTAL RUSAK & % AFKIR dihitung hanya dari afkir proses + lengket + kotor + garis. Excel unduhan selalu mengikuti tampilan terpilih. Header Excel dirapikan (judul tengah, header biru tua, kotak tanda tangan, cetak landscape).

### Tahap 11z12
- Excel Rekapan Pemakaian disamakan dengan contoh revisi manual (minggu 2): header tabel utama polos, header kolom tambahan biru tua; judul dalam kotak, kotak tanda tangan (Dibuat/Diperiksa/Disetujui; Foreman/Supervisor/Manager); "Periode : 5 - 11 Desember 2026"; bingkai tebal; tanpa garis kisi; tanpa freeze pane; cetak landscape.
- Tampilan Ringkas: kolom Perbaikan–Setting CR benar-benar dibuang (bukan disembunyikan); kolom TOTAL RUSAK, %, STOK SISTEM, STOK AKHIR, AFKIR PROSES, KIRIM PACKING, STOK BODY bergeser ke kiri persis seperti contoh (O, P, S, T, V–Y, AA, AB–AH).
- Rumus STOK SISTEM = H + I − J − Total rusak untuk semua baris termasuk SNI (sebelumnya SNI tanpa pengurang total rusak). Mode mingguan: STOK SISTEM = H (H sudah stok sistem akhir periode).

### Tahap 11z13
- Rekapan Pemakaian mingguan: **STOK = stok awal periode** (stok sistem akhir hari sebelum tanggal pertama; sudah memuat adjust opname). Excel: STOK SISTEM = awal + pengambilan − bagus − afkir (rumus sama dengan bulanan), STOK AKHIR = hasil hitung aktual (opname) terbaru di dalam periode, kosong bila tidak ada.
- Upload Rencana Produksi → SK Firstfiring: format "Draft Rencana Produksi dan Bagus QC SK First Firing" dibaca dari blok "RENCANA PRODUKSI QUALITY CONTROL FIRST FIRING" (AX..CL): FORMING 1–4 = pabrik 1, 5–8 = pabrik 2 (satu file → dua pabrik), bulan dari isi file, kolom PERIKSA (rencana) & BAGUS. Baris ringkasan RF di bawah TOTAL terakhir diabaikan.

### Tahap 11z14
- Upload Rencana Produksi → **SK Refiring**: baca Master QC-SK RF (.xls; hanya sheet "Input SK"). RF tidak punya rencana → dipakai aktual Bagus OP100 (Pekerjaan 100) per tanggal & type; pabrik dari kolom PB ('1' = P1, '.1.' = P2, '-' diabaikan); "(M)"/"(BC)" digabung ke type dasar; type CRJP & spare diabaikan. Kolom dicari lewat judul. Yang tersimpan hanya hasil ringkas per tanggal & type (bukan file mentah); upload ulang menggantikan data RF bulan itu (kedua pabrik). Dicocokkan dengan sheet "PCS BAGUS LABEL" contoh (total 3.439 pcs, mingguan sama).
- Rekapan Pemakaian SK: Rencana = rencana Firstfiring + aktual bagus Refiring (mingguan maupun bulanan). Perlu `xlrd` (requirements.txt).

### Tahap 11z15
- Laporan QC (Label Afkir pcs, % Afkir, rincian): **Afkir Proses mengikuti input foreman**. Baris karyawan/hari/type yang sudah diinput atau diperbaiki foreman memakai angka tersimpan dari foreman (final); baris yang belum diinput memakai SAP (M+LA+LB+F, OP100). Menggantikan aturan 11z8 ("selalu SAP"). Sekarang laporan, halaman input foreman, dan buku stok memakai angka yang sama. Rekapan Pemakaian (kolom afkir proses) masih dari SAP.

### Tahap 11z16
- Afkir proses di **Rekapan Pemakaian** disamakan dengan laporan afkir per karyawan: baris yang sudah diinput/diperbaiki foreman memakai angka foreman, sisanya SAP. Selisih terhadap SAP dibagi ke M/LA/LB/F menurut porsi SAP (foreman hanya menyimpan satu total). Departemen QC/SK mengikuti SAP (sama dengan kolom bagus). Dicek: total bulanan dan tiap minggu sama dengan laporan karyawan.
- Proses label SNI di laporan karyawan selalu = jumlah proses type CW karyawan itu hari itu.
- Excel Label Afkir (pcs): ditambah judul "LAPORAN LABEL AFKIR <JENIS> / BULAN <BULAN TAHUN>" (gabung sel, tengah).

### Tahap 11z17
- Rekapan Pemakaian: kolom afkir (proses, lengket, kotor, garis) kini diambil dari **sumber yang sama** dengan laporan Afkir Label per karyawan (`laporan.tabel`), termasuk pembagian QC / QC SK (bagian karyawan). Diverifikasi: TOTAL + SNI per departemen = TOTAL QC / TOTAL QC SK laporan karyawan, per jenis afkir, untuk sebulan dan tiap minggu.
- Tampilan Rekapan: baris baru **TOTAL + SNI** (jumlah label afkir sebenarnya; baris TOTAL lama tetap tanpa SNI sesuai format Excel). Penyebab "tidak sinkron" sebelumnya: laporan karyawan menghitung label SNI sebagai type tersendiri (CW + SNI = 2 label), sedangkan TOTAL Rekapan tidak memuat SNI; selain itu pembagian QC/SK berbeda.

## Tahap 11z18 — Upload Excel BKB + distribusi di Rekapan Pemakaian
- Input Label Bagus (halaman foreman): panel **UPLOAD EXCEL BKB**. Dibaca sheet "BKB QC" H2:AN53 dan "BKB SK" C2:AI53 (type × tanggal 1..31). Bulan terbaca dari nama file (bisa diubah), centang Minggu 1–5 (Sabtu–Jumat), pratinjau pcs per minggu, lalu TERAPKAN.
- Pada minggu yang dicentang: input foreman (label_terima sumber Packing/kosong/Upload BKB) dihapus lalu diganti isi file per tanggal. Upload ulang tidak menggandakan. Minggu tidak dicentang, 'Gudang konsumen', dan distribusi QC↔SK tidak disentuh.
- Label SNI tidak ikut ditimpa upload (bukan dari packing): tetap input manual foreman + distribusi.
- Nama type dipetakan otomatis (BLUE→B, SWxxxJP→SWxxxIJP, S161→S161N); type lain yang tidak dikenal dilewati dan ditampilkan.
- Rekapan Pemakaian kolom I (PENGAMBILAN BKB) = label_terima (upload / input foreman) + distribusi netto (diterima +, diberikan −) per departemen.
- Kode: core/bkb.py.

## Tahap 11z20 — Telusuri stok format Book1, Check Label Foreman, Pindahkan label di Check Label Meja
- Telusuri stok: baris dikelompokkan per POSISI (Foreman dulu, lalu tiap meja), urut jam di dalam posisi. Kolom: TANGGAL, POSISI, STOK AWAL (baris pertama posisi, 0 tetap tampil), BALANCING (= SISA BAL. sebelumnya), IN, KELUAR, SAP, AFKIR, KOREKSI, SISA BAL., STOK SISTEM (hanya baris terakhir posisi hari itu), JAM, PIC, KETERANGAN. SUMMARY per tanggal: IN hanya dari Packing/gudang; KOREKSI = ADJUST + distribusi QC↔SK; balance dicek ✔/✘. Kode: `stok.telusur_kelompok`.
- Check Label: pilihan Meja | Foreman QC | Foreman SK. Mode Foreman: pilih type (multi) -> stok awal, in Packing, dari/ke dept lain, ke meja, kembali dari meja, stok sistem + rincian transaksi. Kode: `stok.foreman_hari`, `_check_foreman`.
- Check Label Meja: kolom PINDAHKAN + KE (meja mana pun atau kembali ke Foreman); satu tombol SIMPAN menyimpan koreksi jumlah + pemindahan (`stok.pindah_simpan`).

## Tahap 11z21 — Unduh data stok untuk pelacakan
- Telusuri stok: tombol "⬇ Unduh data stok (Excel)" -> semua tabel stok mentah (label_hitung, label_terima, label_distribusi, label_pindah, label_meja, ..., label_riwayat) sejak tanggal mulai + sheet LEDGER type yang dipilih (`stok.ekspor_xlsx`).

## Tahap 11z22 — Unduh REKAP HITUNG LABEL di menu Stok Opname Label
- Dialog STOK OPNAME LABEL: tombol "Siapkan REKAP HITUNG LABEL (tanggal) (Excel)" lalu "⬇ UNDUH" (sheet REKAP HITUNG LABEL QC / SK / INPUT, format file November). Jumlah = hitungan TERAKHIR (hasil revisi); angka lama tidak ikut. Download di menu Selisih memakai kunci cache yang ikut versi data (tidak menyajikan file lama setelah revisi).

## Tahap 11z23 — Hitungan opname yang tertinggal "belum ADJUST"
- Penyebab kasus L38V1 Foreman 30/11: lokasi sudah di-ADJUST, lalu satu type disimpan ulang (hitung_simpan adjust kosong) -> baris itu tidak dipakai stok (hanya adjust="ya" yang dipakai).
- `stok.opname_sebagian(tgl, lokasi)`; tab Koreksi stok opname menampilkan peringatan + tombol "ADJUST ULANG LOKASI INI".
- `opname_koreksi`: pada lokasi yang sudah pernah di-ADJUST, hasil koreksi langsung berlaku (adjust="ya").

## Tahap 12A (desain HP)
- Menu "NOTIFIKASI STOK" → "TRACKING STOK" (ikon kaca pembesar).
- Check Label Meja: tabel dibalik (kolom = type; baris Stok awal, Input Kary., Pemakaian, Sisa, Pabrik, Meja, Jumlah, SIMPAN per type, kolom "＋ Tambah type"); kolom kiri dibekukan, geser samping.
- Telusuri stok: 13 baris terlihat, kolom DATE & POSISI beku, header singkat (AWAL/BAL/IN/OUT/SAP/AFK/KOR/SISA/SISTEM), posisi M3.P1 / FM.QC / FM.SK, "Summary".

## Tahap 12B
- App laporan: tombol "↻ Segarkan data" di semua halaman (tanpa login ulang; membuang tembolok data, stok, dan hasil laporan).
- App laporan: data lama disegarkan di latar paling lambat 2 menit (sebelumnya 30 menit).

## Tahap 12C
- Check Label Meja: tiga baris pindah diberi pita judul "PINDAH LABEL", baris menjadi KE PABRIK / KE MEJA / JUMLAH.

## Tahap 12D
- Rekapan Pemakaian: tabel jadi interaktif; angka biru di kolom Afkir Proses–Setting CR (mode Lengkap) dan Afkir Proses–Garis (mode Ringkas) bisa diklik → jendela rincian tanggal / type / PIC / pcs (`rekap_pakai.rincian`).

## Tahap 12E
- Perbaikan pembagian departemen afkir: baris input foreman mengikuti PABRIK input (QC SK hanya bila pabrik = QC SK); baris dari SAP mengikuti bagian pada HARI itu. Sebelumnya karyawan yang sehari saja bekerja di SK membuat seluruh inputnya sebulan masuk SK.

## Tahap 12F
- Jendela rincian afkir: kolom LOKASI (M2.P1 / M2.SK dari input foreman; OP105 dst dari SAP; "SAP" bila belum ada input).

## Tahap 13A — Penyebaran Body OP100
- Menu baru "PENYEBARAN BODY → Penyebaran Body OP100" di app laporan; mode QC (QC OP100), SK First Firing, SK Refiring (QCSK OP100 + Jenis Proses); tanggal = Posting Date.
- Per type dipecah per Kode Pabrik + Jenis Forming bila type punya >1 kombinasi (HP=HPC, MC=(MESIN), `#PABRIK n`); baris PERIKSA/PERBAIKAN/GERINDA/TAP(type L saja)/KIRIM/AFKIR + persen terhadap PERIKSA; type tanpa nilai tidak tampil; unduh Excel.

## Tahap 13B
- Penyebaran Body: tanggal tanpa nilai (libur / SAP belum diupdate) disembunyikan (web & Excel), muncul otomatis bila ada nilai; kolom TOTAL lebih tebal dan besar.

## Tahap 13C — Pemakaian di Check Label bisa diklik
- (Tampilan kartu bergaya jendela di bawah tabel; Streamlit tidak mengizinkan jendela dalam jendela.)
- Angka PEMAKAIAN di Check Label Meja (bila tidak nol) bisa diklik: muncul rincian siapa yang memakai (nama, shift, pcs, Otomatis/Dikunci).
- "Pindahkan meja" memindahkan sebagian/seluruh pcs ke meja lain (`stok.pakai_pindah_sebagian` → `label_pakaimeja`). Foreman dan admin boleh. "Kembalikan otomatis" membatalkan.
- Sinkron otomatis: Check Label, Laporan Stok Label/Telusuri memakai ledger yang sama; halaman utama (`_isi_hasil`) menampilkan "ditetapkan Foreman" + meja hasil keputusan (`stok.pakai_keputusan`).
- 13C+: tombol "🔒 Kunci di meja ini" / "🔓 Lepas kunci" per operator di panel pemakaian, dan daftar "RIWAYAT PEMINDAHAN / KUNCI PEMAKAIAN" di bawah tabel dengan tombol "↩ Kembalikan" (`stok.pakai_kunci`, `stok.pakai_riwayat`).
- 13C fix: pemakaian label pasangan (SNI untuk type CW, CE7 untuk label warna) sekarang selalu mengikuti MEJA label induknya (`stok._pasangan_ikut_induk`). Sebelumnya SNI mencari meja sendiri lewat stok sehingga bisa jatuh ke meja lain / "tanpa meja".
- 13C: panel pemakaian didesain ulang untuk HP: satu kartu per operator (nama, shift, pcs besar, status, pilihan P/Meja/Jumlah satu baris, tombol PINDAHKAN + Kunci/Lepas).

## Tahap 13D — Nama SAP baru
- Lonceng (Pusat Notifikasi) untuk "Nama SAP belum terdaftar": pilih tindakan **Karyawan baru (daftarkan)** (form PRN, nama web, user, password, Kode Opr terisi dari SAP, jenis) / **Nama lain dari karyawan yang sudah ada** / **Abaikan**. Tidak ada pilihan awal lagi (dulu otomatis memilih karyawan terdekat).
- Pasangan ke karyawan yang masih punya nama SAP sendiri diberi peringatan + wajib centang konfirmasi.
- Bagian "Pasangan nama SAP yang sudah dibuat": daftar alias dengan tombol Hapus (untuk memperbaiki pasangan yang keliru).

## Tahap 13E
- Perbaikan bug 13C: `_pasangan_ikut_induk` memindahkan SEMUA pemakaian CE7 satu operator ke meja label warna (HBE) saat CE7 juga dipakai sebagai label sendiri (warna putih). Sekarang pasangan hanya diikutkan ke induk bila jumlahnya persis sama dengan jumlah induk (kasus SNI dan CE7 murni pasangan); selain itu tidak disentuh sehingga keputusan foreman tetap berlaku.

## Tahap 13F
- Tab INPUT LABEL (halaman karyawan/foreman): di bawah "Sudah diinput pada tanggal ini" ada **RIWAYAT MEJA … PADA TANGGAL INI (semua orang)**: label masuk dari Foreman, pindah masuk/keluar (asal/tujuan meja), koreksi, jam dan shift; pemakaian SAP & afkir dilipat di expander (`label_ui._riwayat_meja`, `stok.kejadian_meja` kini punya `jam`).
- 13F: upload BKB tahan file Excel yang punya validasi data (dropdown) rusak ("expected MultiCellRange"): validasi dibuang otomatis lalu file dibaca ulang (`bkb._tanpa_validasi`).
- 13F: nama file BKB tanpa tahun ("12. DESEMBER.xlsx") kini terbaca (bulan dari nama, tahun berjalan; bisa diubah di form). Sebelumnya error `label.hari_ini()[:7]` (TypeError) di `_upload_bkb`; diganti `stok.hari_ini()[:7]`.

## Tahap 13G
- Afkir Label → Karyawan → SEMUA jenis (Kotor, Lengket, Garis, Proses, Total): dua blok dalam satu halaman, "LAPORAN LABEL AFKIR PROSES (TYPE)" (tanpa SNI) dan "(SNI)". Baris per (bagian, karyawan): orang yang mengafkirkan di QC dan di SK tampil di kedua kelompok. Hanya yang punya afkir tampil. Klik angka → rincian (`_rinci_proses`), Unduh Excel berisi dua blok dalam satu sheet. Tab/tampilan lain tidak berubah.
- 13G: urutan karyawan blok SNI sama dengan blok TYPE (acuan type utama).

## Tahap 13H + Tahap 14 — Proyek 4: Laporan Level TAP
- **13H (pengaman):** `tes_snapshot.py` — `python tes_snapshot.py simpan` sebelum perubahan, `python tes_snapshot.py cek` sesudahnya (hasil kerja, pcs bagus per label, tabel laporan, stok per meja, tabel label). Hasil Tahap 14: **TIDAK ADA PERBEDAAN** pada data uji.
- **Menu:** grup "PENYEBARAN BODY" diganti **LAPORAN HARIAN**: Laporan Penyebaran Body (Proyek 3, halaman tidak berubah) + **Laporan Level TAP (Proyek 4)** (`halaman_lap_leveltap.py`, url `/leveltap`).
- **File baru:** `core/leveltap.py` (hitung), `core/leveltap_ui.py` (bagian admin), `halaman_lap_leveltap.py`, `tes_snapshot.py`. File lama yang diubah hanya `app_laporan.py` (menu) dan `app_admin.py` (satu expander "Level TAP", dibungkus try). `core/store.py` TIDAK diubah: tabel baru `tap_budomari`, `tap_saldo` didaftarkan dari `core/leveltap.py`.
- **Sumber:** SAP `hasil_YYYY-MM` lokasi `QC OP120` saja (Posting Date): Rencana TAP = Total Periksa, Hasil TAP = Total, Afkir = Afkir (E) Retak Air Panas. Rencana Bagus / Kirim Gudang = upload Budomari (M1-RA..M5-RA kolom S dan T).
- **Level:** 0-199 L1, 200-499 L2, 500-999 L3, 1000-1999 L4, 2000+ L5; akumulasi kolom Total. Afkir E 1-4: turun satu level (akumulasi = batas bawah, bagus hari itu tidak ditambah); afkir E >= 5/hari: L1/0; 14 hari berturut-turut tanpa baris OP120 pada type itu: L1/0 (lintas bulan). Afkir jenis lain tidak mengubah level.
- **Titik awal:** Oktober 2026, saldo awal diisi sekali di halaman admin (Upload Admin → Level TAP). Bulan berikutnya otomatis (Bln. LALU = TOTAL bulan lalu).
- **Minggu:** sama dengan laporan pemakaian label (Sabtu–Jumat); sisa hari di luar minggu ke-5 (mis. 31 Okt) digabung ke minggu V.
- **Klik:** angka Afkir → rincian Afkir E (tanggal, shift, type, PIC, pcs) + tabel selisih (jenis afkir lain); level TOTAL → riwayat harian. Ada cadangan lewat pilihan Type/Minggu.
- **Uji:** dibandingkan dengan REPORT TAP Oktober & November (196 baris): beda hanya L38V1 Rencana Bagus Okt minggu III (koreksi manual lama), LW230J (reset 14 hari) dan LW247CJ Nov minggu IV (afkir N tidak menurunkan level) — sesuai keputusan.

## Tahap 14B — rantai level mulai 1 April 2026
- Rantai level kini dimulai **1 April 2026** (setelah libur Lebaran semua type reset 30 Maret). Saldo 1 April: L568V3 16, LW230J 15, LW240CJ 38, LW540J 12, lainnya 0 (file LEVEL TAP April26). Level, akumulasi, afkir E dan reset 14 hari berjalan otomatis dari SAP Apr–Sep.
- Laporan tetap mulai ditampilkan **Oktober 2026** (`bulan_tampil`). Bln. LALU Oktober (Rencana Bagus, Kirim Gudang, Rencana TAP, Hasil TAP, Afkir) = isian "Bln.LALU" di halaman admin; levelnya dari rantai.
- Status 1 Oktober hasil hitungan: L38V1 127, LW211CJ 141, LW236CJ 136, LW240CJ 174, LW247CJ 200 (L2), LW540J 78, lainnya 0 — sama dengan saldo awal Oktober di Excel kecuali LW230J (Excel 622, aplikasi 0) dan LW540J (Excel 291, aplikasi 78) karena aturan 14 hari.
- Tabel `tap_saldo` mendapat kolom `bulan_tampil`. Snapshot 13H: tidak ada perbedaan.

## Tahap 14C — riwayat SAP OP120 untuk rantai level
- Masalah: SAP April–September tidak ada di aplikasi produksi, padahal rantai level mulai April. Solusi: bagian admin Level TAP → "2. Riwayat SAP OP120": upload file SAP (Catatan Periksa); disimpan **hanya baris Lokasi QC OP120** (jumlah per hari per type: periksa, total, afkir E) di tabel baru `tap_riwayat`. **Tidak menyentuh `hasil_*`** (upload SAP biasa akan menimpa semua baris tanggal itu, jangan dipakai untuk file ini).
- Sumber per bulan: `hasil_YYYY-MM` bila bulan itu ada dan punya baris QC OP120; kalau tidak, `tap_riwayat`.
- Aktivitas terakhir di isian saldo awal terisi otomatis dari riwayat (bila belum diisi).

## Tahap 14D
- Judul menu "Laporan Penyebaran Body" dan "Laporan Level TAP" tanpa tulisan Proyek 3/4.
- Kolom Keterangan Level TAP kini berisi perubahan level saja: "Naik Level 3 per tanggal 2 Desember 2026" / "Turun Level 1 per tanggal 5 Desember 2026" (juga di dialog riwayat level).
- Excel unduhan Level TAP kini memakai template `template_report_tap.xlsx` (sheet REPORT TAP buatan manual: kop, kotak tanda tangan, font, lebar kolom, print area A1:K109). Hanya nilai, tanpa rumus. Type LW523NJ/LW647CJ (tidak ada di format manual) hanya ditambahkan di bawah bila ada angkanya.
