"""Transkripsi bobot Tabel 4, hlm. 91, DOI 10.61132/saturnus.v4i4.1833."""
REFERENSI = [
('CF2026','Al Morizha dkk. (2026), Saturnus 4(4), 80–99','https://doi.org/10.61132/saturnus.v4i4.1833','Tabel 4, hlm. 91; sumber bobot penelitian'),
('GINA2025','GINA Summary Guide 2025','https://ginasthma.org/wp-content/uploads/2025/11/GINA-Summary-Guide-2025-WEB_FINAL-WMS.pdf','Landasan klinis, bukan sumber bobot'),
('ERS2022','Louis dkk. (2022), ERS guidelines','https://doi.org/10.1183/13993003.01585-2021','Pemeriksaan objektif pada dewasa, bukan sumber bobot')]
GEJALA = ['Sesak ketika beraktivitas','Mengi','Batuk kering','Batuk malam','Dada terasa berat','Sesak terpicu debu','Sesak terpicu udara dingin','Sesak saat olahraga','Napas lebih cepat','Lekas lelah saat aktivitas','Keluhan hidung akibat alergi','Mata gatal terkait alergi','Batuk seusai olahraga','Napas berat saat emosi','Sesak ketika flu atau batuk','Terbangun karena sesak','Gangguan tidur akibat sesak','Mengi ketika tidur','Sesak terpicu asap rokok','Lendir saluran napas berlebih','Sensasi tenggorokan menyempit','Sesak berulang','Kesulitan menarik napas dalam','Sesak malam hari','Sesak terkait perubahan cuaca']
RULES = {
'P01': {1:.4,6:.8,10:.4,11:.8,12:.8,19:.6,25:.4},
'P02': {3:.4,5:.8,9:.6,15:.6,19:.6,21:.6,22:.6,23:.6,25:.6},
'P03': {1:.4,2:.8,5:.4,8:.8,13:.6,14:.6,15:.6,19:1,20:.8,21:.8,22:.8},
'P04': {1:.4,2:.6,3:.8,4:.6,5:.6,7:.6,9:1,15:.4,16:.8,17:.8,18:.8,20:.4,21:.4,22:.4,23:.4,24:.8}}
NAMES = ['Asma Ekstrinsik','Asma Intrinsik','Asma Bronkokonstriksi','Asma Nokturnal']
def install(con):
    con.execute('CREATE TABLE IF NOT EXISTS referensi (kode TEXT PRIMARY KEY, judul TEXT, url TEXT, catatan TEXT)')
    con.executemany('INSERT OR IGNORE INTO referensi VALUES (?,?,?,?)', REFERENSI)
    for name, definition in [('referensi_id','TEXT REFERENCES referensi(kode)'),('status_validasi',"TEXT NOT NULL DEFAULT 'Belum divalidasi lokal'")]:
        if name not in [r[1] for r in con.execute('PRAGMA table_info(aturan)')]:
            con.execute(f'ALTER TABLE aturan ADD COLUMN {name} {definition}')
    if con.execute("SELECT 1 FROM penyakit WHERE kode='P01'").fetchone(): return
    if con.execute('SELECT COUNT(*) FROM konsultasi').fetchone()[0]:
        raise RuntimeError('Migrasi memerlukan database tanpa riwayat; cadangkan data dahulu.')
    for table in ('aturan','gejala','penyakit'): con.execute('DELETE FROM '+table)
    for i,n in enumerate(GEJALA,1): con.execute('INSERT INTO gejala(kode,nama) VALUES (?,?)',(f'G{i:02}',n))
    for i,n in enumerate(NAMES,1):
        code=f'P{i:02}'
        pid=con.execute('INSERT INTO penyakit(kode,nama,deskripsi,saran) VALUES (?,?,?,?)',(code,n,'Kategori penelitian, bukan klasifikasi klinis baku.','Periksa ke tenaga kesehatan.')).lastrowid
        for g,w in RULES[code].items():
            con.execute('INSERT INTO aturan(penyakit_id,gejala_id,cf_pakar,referensi_id) SELECT ?,id,?,? FROM gejala WHERE kode=?',(pid,w,'CF2026',f'G{g:02}'))
