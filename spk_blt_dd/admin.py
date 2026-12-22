from django.contrib import admin

# Register your models here.
from .models import (
    ProfilPengguna,
    Dusun,
    KartuKeluarga,
    PeriodeBLT,
    KuotaDusun,
    Kriteria,
    SubKriteria,
    PerhitunganAHP,
    PerbandinganKriteria,
    BobotKriteria,
    CalonPenerima,
    PenilaianCalon,
    PerhitunganTOPSIS,
    HasilTOPSIS,
    PenerimaBLT,
)


@admin.register(ProfilPengguna)
class ProfilPenggunaAdmin(admin.ModelAdmin):
    list_display = ('user', 'nama_lengkap', 'role', 'status_aktif')
    list_filter = ('role', 'status_aktif')
    search_fields = ('user__username', 'nama_lengkap')


@admin.register(Dusun)
class DusunAdmin(admin.ModelAdmin):
    list_display = ('id_dusun', 'nama_dusun')
    search_fields = ('nama_dusun',)


@admin.register(KartuKeluarga)
class KartuKeluargaAdmin(admin.ModelAdmin):
    list_display = ('no_kk', 'nik_kepala_keluarga', 'nama_kepala_keluarga', 'dusun', 'rt', 'rw', 'status_aktif')
    list_filter = ('dusun', 'status_aktif')
    search_fields = ('no_kk', 'nik_kepala_keluarga', 'nama_kepala_keluarga')


@admin.register(PeriodeBLT)
class PeriodeBLTAdmin(admin.ModelAdmin):
    list_display = ('id_periode', 'nama_periode', 'tahun', 'tanggal_mulai', 'tanggal_selesai', 'status_periode')
    list_filter = ('tahun', 'status_periode')
    search_fields = ('nama_periode',)


@admin.register(KuotaDusun)
class KuotaDusunAdmin(admin.ModelAdmin):
    list_display = ('id_kuota', 'periode', 'dusun', 'jumlah_kuota')
    list_filter = ('periode', 'dusun')


@admin.register(Kriteria)
class KriteriaAdmin(admin.ModelAdmin):
    list_display = ('kode_kriteria', 'nama_kriteria', 'jenis_kriteria', 'status_aktif')
    list_filter = ('jenis_kriteria', 'status_aktif')
    search_fields = ('kode_kriteria', 'nama_kriteria')


@admin.register(SubKriteria)
class SubKriteriaAdmin(admin.ModelAdmin):
    list_display = ('id_sub_kriteria', 'kriteria', 'nama_sub_kriteria', 'skor', 'status_aktif')
    list_filter = ('kriteria', 'status_aktif')
    search_fields = ('nama_sub_kriteria',)


@admin.register(PerhitunganAHP)
class PerhitunganAHPAdmin(admin.ModelAdmin):
    list_display = ('id_ahp', 'dihitung_oleh', 'tanggal_hitung', 'lambda_maks', 'consistency_index', 'consistency_ratio', 'status_konsisten')
    list_filter = ('status_konsisten',)


@admin.register(PerbandinganKriteria)
class PerbandinganKriteriaAdmin(admin.ModelAdmin):
    list_display = ('id_perbandingan', 'ahp', 'kriteria_baris', 'kriteria_kolom', 'nilai_perbandingan')
    list_filter = ('ahp',)


@admin.register(BobotKriteria)
class BobotKriteriaAdmin(admin.ModelAdmin):
    list_display = ('id_bobot', 'ahp', 'kriteria', 'bobot')
    list_filter = ('ahp', 'kriteria')


@admin.register(CalonPenerima)
class CalonPenerimaAdmin(admin.ModelAdmin):
    list_display = ('id_calon', 'kk', 'periode', 'status_verifikasi', 'dipilih_oleh', 'diverifikasi_oleh', 'tanggal_dipilih')
    list_filter = ('periode', 'status_verifikasi', 'kk__dusun')
    search_fields = ('kk__no_kk', 'kk__nik_kepala_keluarga', 'kk__nama_kepala_keluarga')


@admin.register(PenilaianCalon)
class PenilaianCalonAdmin(admin.ModelAdmin):
    list_display = ('id_penilaian', 'calon', 'kriteria', 'sub_kriteria', 'skor_nilai')
    list_filter = ('kriteria',)
    search_fields = ('calon__kk__nama_kepala_keluarga',)


@admin.register(PerhitunganTOPSIS)
class PerhitunganTOPSISAdmin(admin.ModelAdmin):
    list_display = ('id_topsis', 'periode', 'ahp', 'tanggal_hitung')
    list_filter = ('periode',)


@admin.register(HasilTOPSIS)
class HasilTOPSISAdmin(admin.ModelAdmin):
    list_display = ('id_hasil', 'topsis', 'calon', 'd_positif', 'd_negatif', 'nilai_preferensi', 'peringkat_dusun', 'status_rekomendasi')
    list_filter = ('topsis', 'status_rekomendasi', 'calon__kk__dusun')
    search_fields = ('calon__kk__nama_kepala_keluarga',)


@admin.register(PenerimaBLT)
class PenerimaBLTAdmin(admin.ModelAdmin):
    list_display = ('id_penerima', 'calon', 'ditetapkan_oleh', 'tanggal_penetapan')
    list_filter = ('calon__periode', 'calon__kk__dusun')
    search_fields = ('calon__kk__nama_kepala_keluarga',)
