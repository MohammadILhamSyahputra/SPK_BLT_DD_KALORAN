from django.conf import settings
from django.db import models


# ==============================================================================
# 1. PROFIL PENGGUNA (Ekstensi Role dari auth_user bawaan Django)
# ==============================================================================
class ProfilPengguna(models.Model):
    ROLE_CHOICES = [
        ('STAF_DESA', 'Staf Desa'),
        ('PERANGKAT_DESA', 'Perangkat Desa'),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='profil',
        db_column='id_user'
    )
    nama_lengkap = models.CharField(max_length=100)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES)
    status_aktif = models.BooleanField(default=True)

    class Meta:
        db_table = 'pengguna_profil'
        verbose_name = 'Profil Pengguna'
        verbose_name_plural = 'Profil Pengguna'

    def __str__(self):
        return f"{self.nama_lengkap} ({self.get_role_display()})"


# ==============================================================================
# 2. MASTER WILAYAH & KEPENDUDUKAN
# ==============================================================================
class Dusun(models.Model):
    id_dusun = models.AutoField(primary_key=True)
    nama_dusun = models.CharField(max_length=50, unique=True)

    class Meta:
        db_table = 'dusun'
        verbose_name = 'Dusun'
        verbose_name_plural = 'Dusun'

    def __str__(self):
        return self.nama_dusun


class KartuKeluarga(models.Model):
    id_kk = models.AutoField(primary_key=True)
    no_kk = models.CharField(max_length=16, unique=True)
    dusun = models.ForeignKey(
        Dusun,
        on_delete=models.PROTECT,
        related_name='kartu_keluarga',
        db_column='id_dusun'
    )
    nik_kepala_keluarga = models.CharField(max_length=16, unique=True)
    nama_kepala_keluarga = models.CharField(max_length=100)
    jumlah_anggota = models.PositiveSmallIntegerField(default=1)
    alamat = models.CharField(max_length=255)
    rt = models.CharField(max_length=5)
    rw = models.CharField(max_length=5)
    status_aktif = models.BooleanField(default=True)

    class Meta:
        db_table = 'kartu_keluarga'
        verbose_name = 'Kartu Keluarga'
        verbose_name_plural = 'Kartu Keluarga'

    def __str__(self):
        return f"{self.no_kk} - {self.nama_kepala_keluarga}"


# ==============================================================================
# 3. PERIODE BLT-DD & KUOTA PER DUSUN
# ==============================================================================
class PeriodeBLT(models.Model):
    STATUS_CHOICES = [
        ('DRAFT', 'Draft'),
        ('AKTIF', 'Aktif'),
        ('SELESAI', 'Selesai'),
    ]

    id_periode = models.AutoField(primary_key=True)
    nama_periode = models.CharField(max_length=50)
    tahun = models.PositiveSmallIntegerField()
    tanggal_mulai = models.DateField()
    tanggal_selesai = models.DateField()
    status_periode = models.CharField(max_length=20, choices=STATUS_CHOICES, default='DRAFT')

    class Meta:
        db_table = 'periode_blt'
        verbose_name = 'Periode BLT-DD'
        verbose_name_plural = 'Periode BLT-DD'
        ordering = ['-tahun', '-tanggal_mulai']

    def __str__(self):
        return f"{self.nama_periode} ({self.tahun})"


class KuotaDusun(models.Model):
    id_kuota = models.AutoField(primary_key=True)
    periode = models.ForeignKey(
        PeriodeBLT,
        on_delete=models.CASCADE,
        related_name='kuota_dusun',
        db_column='id_periode'
    )
    dusun = models.ForeignKey(
        Dusun,
        on_delete=models.PROTECT,
        related_name='kuota_periode',
        db_column='id_dusun'
    )
    jumlah_kuota = models.PositiveIntegerField()

    class Meta:
        db_table = 'kuota_dusun'
        verbose_name = 'Kuota Dusun'
        verbose_name_plural = 'Kuota Dusun'
        constraints = [
            models.UniqueConstraint(
                fields=['periode', 'dusun'],
                name='uniq_kuota_per_periode_dusun'
            )
        ]

    def __str__(self):
        return f"{self.periode.nama_periode} - {self.dusun.nama_dusun}: {self.jumlah_kuota}"


# ==============================================================================
# 4. KRITERIA, SUB KRITERIA & PERHITUNGAN AHP
# ==============================================================================
class Kriteria(models.Model):
    JENIS_CHOICES = [
        ('benefit', 'Benefit'),
        ('cost', 'Cost'),
    ]

    id_kriteria = models.AutoField(primary_key=True)
    kode_kriteria = models.CharField(max_length=10, unique=True)
    nama_kriteria = models.CharField(max_length=100)
    jenis_kriteria = models.CharField(max_length=10, choices=JENIS_CHOICES)
    status_aktif = models.BooleanField(default=True)

    class Meta:
        db_table = 'kriteria'
        verbose_name = 'Kriteria'
        verbose_name_plural = 'Kriteria'
        ordering = ['kode_kriteria']

    def __str__(self):
        return f"{self.kode_kriteria} - {self.nama_kriteria}"


class SubKriteria(models.Model):
    id_sub_kriteria = models.AutoField(primary_key=True)
    kriteria = models.ForeignKey(
        Kriteria,
        on_delete=models.CASCADE,
        related_name='sub_kriteria',
        db_column='id_kriteria'
    )
    nama_sub_kriteria = models.CharField(max_length=150)
    skor = models.DecimalField(max_digits=5, decimal_places=2)
    status_aktif = models.BooleanField(default=True)

    class Meta:
        db_table = 'sub_kriteria'
        verbose_name = 'Sub Kriteria'
        verbose_name_plural = 'Sub Kriteria'

    def __str__(self):
        return f"{self.kriteria.kode_kriteria}: {self.nama_sub_kriteria} ({self.skor})"


class PerhitunganAHP(models.Model):
    id_ahp = models.AutoField(primary_key=True)
    dihitung_oleh = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='riwayat_ahp',
        db_column='id_pengguna'
    )
    tanggal_hitung = models.DateTimeField(auto_now_add=True)
    lambda_maks = models.DecimalField(max_digits=10, decimal_places=6)
    consistency_index = models.DecimalField(max_digits=10, decimal_places=6)
    consistency_ratio = models.DecimalField(max_digits=10, decimal_places=6)
    status_konsisten = models.BooleanField(default=False)  # True jika CR <= 0.1

    class Meta:
        db_table = 'perhitungan_ahp'
        verbose_name = 'Perhitungan AHP'
        verbose_name_plural = 'Perhitungan AHP'
        ordering = ['-tanggal_hitung']

    def __str__(self):
        status = "Konsisten" if self.status_konsisten else "Tidak Konsisten"
        return f"AHP #{self.id_ahp} (CR: {self.consistency_ratio} - {status})"


class PerbandinganKriteria(models.Model):
    id_perbandingan = models.AutoField(primary_key=True)
    ahp = models.ForeignKey(
        PerhitunganAHP,
        on_delete=models.CASCADE,
        related_name='perbandingan',
        db_column='id_ahp'
    )
    kriteria_baris = models.ForeignKey(
        Kriteria,
        on_delete=models.CASCADE,
        related_name='perbandingan_baris',
        db_column='id_kriteria_baris'
    )
    kriteria_kolom = models.ForeignKey(
        Kriteria,
        on_delete=models.CASCADE,
        related_name='perbandingan_kolom',
        db_column='id_kriteria_kolom'
    )
    nilai_perbandingan = models.DecimalField(max_digits=10, decimal_places=4)

    class Meta:
        db_table = 'perbandingan_kriteria'
        verbose_name = 'Perbandingan Kriteria'
        verbose_name_plural = 'Perbandingan Kriteria'
        constraints = [
            models.UniqueConstraint(
                fields=['ahp', 'kriteria_baris', 'kriteria_kolom'],
                name='uniq_perbandingan_ahp_baris_kolom'
            )
        ]

    def __str__(self):
        return f"{self.kriteria_baris.kode_kriteria} vs {self.kriteria_kolom.kode_kriteria}: {self.nilai_perbandingan}"


class BobotKriteria(models.Model):
    id_bobot = models.AutoField(primary_key=True)
    ahp = models.ForeignKey(
        PerhitunganAHP,
        on_delete=models.CASCADE,
        related_name='bobot_kriteria',
        db_column='id_ahp'
    )
    kriteria = models.ForeignKey(
        Kriteria,
        on_delete=models.CASCADE,
        related_name='riwayat_bobot',
        db_column='id_kriteria'
    )
    bobot = models.DecimalField(max_digits=10, decimal_places=6)

    class Meta:
        db_table = 'bobot_kriteria'
        verbose_name = 'Bobot Kriteria'
        verbose_name_plural = 'Bobot Kriteria'
        constraints = [
            models.UniqueConstraint(
                fields=['ahp', 'kriteria'],
                name='uniq_bobot_ahp_kriteria'
            )
        ]

    def __str__(self):
        return f"AHP #{self.ahp_id} - {self.kriteria.kode_kriteria}: {self.bobot}"


# ==============================================================================
# 5. CALON PENERIMA, VERIFIKASI & PENILAIAN
# ==============================================================================
class CalonPenerima(models.Model):
    STATUS_VERIFIKASI_CHOICES = [
        ('MENUNGGU', 'Menunggu Verifikasi'),
        ('TERVERIFIKASI', 'Terverifikasi'),
        ('DITOLAK', 'Ditolak'),
    ]

    id_calon = models.AutoField(primary_key=True)
    periode = models.ForeignKey(
        PeriodeBLT,
        on_delete=models.CASCADE,
        related_name='calon_penerima',
        db_column='id_periode'
    )
    kk = models.ForeignKey(
        KartuKeluarga,
        on_delete=models.PROTECT,
        related_name='riwayat_calon',
        db_column='id_kk'
    )
    dipilih_oleh = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='calon_dipilih',
        db_column='dipilih_oleh'
    )
    diverifikasi_oleh = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='calon_diverifikasi',
        db_column='diverifikasi_oleh'
    )
    status_verifikasi = models.CharField(
        max_length=20,
        choices=STATUS_VERIFIKASI_CHOICES,
        default='MENUNGGU'
    )
    tanggal_dipilih = models.DateTimeField(auto_now_add=True)
    tanggal_verifikasi = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'calon_penerima'
        verbose_name = 'Calon Penerima'
        verbose_name_plural = 'Calon Penerima'
        constraints = [
            models.UniqueConstraint(
                fields=['periode', 'kk'],
                name='uniq_calon_per_periode_kk'
            )
        ]

    def __str__(self):
        return f"{self.kk.nama_kepala_keluarga} - {self.periode.nama_periode} ({self.status_verifikasi})"


class PenilaianCalon(models.Model):
    id_penilaian = models.AutoField(primary_key=True)
    calon = models.ForeignKey(
        CalonPenerima,
        on_delete=models.CASCADE,
        related_name='penilaian',
        db_column='id_calon'
    )
    kriteria = models.ForeignKey(
        Kriteria,
        on_delete=models.PROTECT,
        related_name='penilaian_calon',
        db_column='id_kriteria'
    )
    sub_kriteria = models.ForeignKey(
        SubKriteria,
        on_delete=models.PROTECT,
        related_name='penilaian_calon',
        db_column='id_sub_kriteria'
    )
    skor_nilai = models.DecimalField(max_digits=5, decimal_places=2)

    class Meta:
        db_table = 'penilaian_calon'
        verbose_name = 'Penilaian Calon'
        verbose_name_plural = 'Penilaian Calon'
        constraints = [
            models.UniqueConstraint(
                fields=['calon', 'kriteria'],
                name='uniq_penilaian_calon_kriteria'
            )
        ]

    def __str__(self):
        return f"{self.calon.kk.nama_kepala_keluarga} - {self.kriteria.kode_kriteria}: {self.skor_nilai}"


# ==============================================================================
# 6. PERHITUNGAN TOPSIS, HASIL PERANGKINGAN & PENETAPAN PENERIMA
# ==============================================================================
class PerhitunganTOPSIS(models.Model):
    id_topsis = models.AutoField(primary_key=True)
    periode = models.ForeignKey(
        PeriodeBLT,
        on_delete=models.CASCADE,
        related_name='perhitungan_topsis',
        db_column='id_periode'
    )
    ahp = models.ForeignKey(
        PerhitunganAHP,
        on_delete=models.PROTECT,
        related_name='dipakai_topsis',
        db_column='id_ahp'
    )
    tanggal_hitung = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'perhitungan_topsis'
        verbose_name = 'Perhitungan TOPSIS'
        verbose_name_plural = 'Perhitungan TOPSIS'
        ordering = ['-tanggal_hitung']

    def __str__(self):
        return f"TOPSIS #{self.id_topsis} - {self.periode.nama_periode}"


class HasilTOPSIS(models.Model):
    id_hasil = models.AutoField(primary_key=True)
    topsis = models.ForeignKey(
        PerhitunganTOPSIS,
        on_delete=models.CASCADE,
        related_name='detail_hasil',
        db_column='id_topsis'
    )
    calon = models.ForeignKey(
        CalonPenerima,
        on_delete=models.CASCADE,
        related_name='hasil_topsis',
        db_column='id_calon'
    )
    d_positif = models.DecimalField(max_digits=10, decimal_places=6)
    d_negatif = models.DecimalField(max_digits=10, decimal_places=6)
    nilai_preferensi = models.DecimalField(max_digits=10, decimal_places=6)
    peringkat_dusun = models.PositiveIntegerField()
    status_rekomendasi = models.BooleanField(default=False)  # True jika masuk kuota dusun

    class Meta:
        db_table = 'hasil_topsis'
        verbose_name = 'Hasil TOPSIS'
        verbose_name_plural = 'Hasil TOPSIS'
        constraints = [
            models.UniqueConstraint(
                fields=['topsis', 'calon'],
                name='uniq_hasil_topsis_calon'
            )
        ]

    def __str__(self):
        return f"Rank #{self.peringkat_dusun} - {self.calon.kk.nama_kepala_keluarga} ({self.nilai_preferensi})"


class PenerimaBLT(models.Model):
    id_penerima = models.AutoField(primary_key=True)
    calon = models.OneToOneField(
        CalonPenerima,
        on_delete=models.PROTECT,
        related_name='penetapan_penerima',
        db_column='id_calon'
    )
    ditetapkan_oleh = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='penerima_ditetapkan',
        db_column='ditetapkan_oleh'
    )
    tanggal_penetapan = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'penerima_blt'
        verbose_name = 'Penerima BLT-DD'
        verbose_name_plural = 'Penerima BLT-DD'

    def __str__(self):
        return f"Penerima: {self.calon.kk.nama_kepala_keluarga} ({self.calon.periode.nama_periode})"
