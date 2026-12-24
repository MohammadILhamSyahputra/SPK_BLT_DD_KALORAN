import io
from datetime import date
from openpyxl import Workbook
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from .models import Dusun, KartuKeluarga, KuotaDusun, PeriodeBLT, ProfilPengguna

User = get_user_model()


def _make_excel_file(headers, rows, filename='data_kk.xlsx'):
    wb = Workbook()
    ws = wb.active
    ws.append(headers)
    for r in rows:
        ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return SimpleUploadedFile(
        filename,
        buf.getvalue(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )


class Fitur1Tests(TestCase):
    def setUp(self):
        self.dusun1 = Dusun.objects.create(nama_dusun='Dusun Kaloran')
        self.dusun2 = Dusun.objects.create(nama_dusun='Dusun Nanggungan')

        self.staf_user = User.objects.create_user(
            username='staf1', email='staf@kaloran.desa.id', password='password123'
        )
        ProfilPengguna.objects.create(
            user=self.staf_user, nama_lengkap='Staf Desa 1', role='STAF_DESA'
        )

        self.perangkat_user = User.objects.create_user(
            username='perangkat1', email='perangkat@kaloran.desa.id', password='password123'
        )
        ProfilPengguna.objects.create(
            user=self.perangkat_user, nama_lengkap='Perangkat Desa 1', role='PERANGKAT_DESA'
        )

    def test_rbac_staf_only_for_fitur1(self):
        self.client.force_login(self.perangkat_user)
        resp = self.client.get(reverse('kepala_keluarga_list'))
        self.assertRedirects(resp, reverse('dashboard'))

        resp2 = self.client.get(reverse('periode_kuota'))
        self.assertRedirects(resp2, reverse('dashboard'))

        self.client.force_login(self.staf_user)
        self.assertEqual(self.client.get(reverse('kepala_keluarga_list')).status_code, 200)
        self.assertEqual(self.client.get(reverse('periode_kuota')).status_code, 200)

    def test_crud_and_search_kepala_keluarga(self):
        self.client.force_login(self.staf_user)

        # Create
        resp = self.client.post(reverse('kepala_keluarga_create'), {
            'no_kk': '3518010101230001',
            'nik_kepala_keluarga': '3518011205800001',
            'nama_kepala_keluarga': 'Budi Santoso',
            'dusun': self.dusun1.pk,
            'jumlah_anggota': 4,
            'alamat': 'Jl. Kaloran 1',
            'rt': '001',
            'rw': '002',
        })
        self.assertRedirects(resp, reverse('kepala_keluarga_list'))
        kk = KartuKeluarga.objects.get(no_kk='3518010101230001')
        self.assertEqual(kk.nama_kepala_keluarga, 'Budi Santoso')

        # Duplicate rejected
        self.client.post(reverse('kepala_keluarga_create'), {
            'no_kk': '3518010101230001',
            'nik_kepala_keluarga': '3518011205800099',
            'nama_kepala_keluarga': 'Duplikat',
            'dusun': self.dusun1.pk,
            'jumlah_anggota': 2,
            'alamat': 'Jl. Kaloran 2',
            'rt': '001',
            'rw': '002',
        })
        self.assertEqual(KartuKeluarga.objects.count(), 1)

        # Update
        self.client.post(reverse('kepala_keluarga_update', args=[kk.pk]), {
            'no_kk': '3518010101230001',
            'nik_kepala_keluarga': '3518011205800001',
            'nama_kepala_keluarga': 'Budi Santoso Updated',
            'dusun': self.dusun2.pk,
            'jumlah_anggota': 5,
            'alamat': 'Jl. Nanggungan 3',
            'rt': '003',
            'rw': '004',
        })
        kk.refresh_from_db()
        self.assertEqual(kk.nama_kepala_keluarga, 'Budi Santoso Updated')
        self.assertEqual(kk.dusun, self.dusun2)

        # Search
        search_resp = self.client.get(reverse('kepala_keluarga_list'), {'q': 'Updated'})
        self.assertContains(search_resp, 'Budi Santoso Updated')

        # Deactivate then delete
        self.client.post(reverse('kepala_keluarga_delete', args=[kk.pk]), {'aksi': 'nonaktifkan'})
        kk.refresh_from_db()
        self.assertFalse(kk.status_aktif)

        self.client.post(reverse('kepala_keluarga_delete', args=[kk.pk]), {'aksi': 'hapus'})
        self.assertEqual(KartuKeluarga.objects.count(), 0)

    def test_import_excel_ringkas_dan_siak(self):
        self.client.force_login(self.staf_user)

        # Format SIAK (1 KK terdiri dari 3 baris anggota, ambil Kepala Keluarga & hitung jumlah anggota)
        siak_file = _make_excel_file(
            ['no_kk', 'nik', 'nama_lengkap', 'hubungan_keluarga', 'dusun', 'alamat', 'rt', 'rw'],
            [
                ['3518010101230010', '3518010101800010', 'Siti Aminah', 'KEPALA KELUARGA', 'Kaloran', 'Dsn Kaloran', '001', '001'],
                ['3518010101230010', '3518010101050011', 'Ani', 'ANAK', 'Kaloran', 'Dsn Kaloran', '001', '001'],
                ['3518010101230010', '3518010101080012', 'Tono', 'ANAK', 'Kaloran', 'Dsn Kaloran', '001', '001'],
            ],
        )
        self.client.post(reverse('kepala_keluarga_import'), {'file_excel': siak_file})
        kk = KartuKeluarga.objects.get(no_kk='3518010101230010')
        self.assertEqual(kk.nama_kepala_keluarga, 'Siti Aminah')
        self.assertEqual(kk.jumlah_anggota, 3)
        self.assertEqual(kk.dusun, self.dusun1)

    def test_periode_dan_kuota_dusun_lifecycle(self):
        self.client.force_login(self.staf_user)

        # Create active period
        self.client.post(reverse('periode_create'), {
            'nama_periode': 'Tahap I 2026',
            'tahun': 2026,
            'tanggal_mulai': '2026-01-01',
            'tanggal_selesai': '2026-03-31',
            'status_periode': 'AKTIF',
        })
        p1 = PeriodeBLT.objects.get(nama_periode='Tahap I 2026')

        # Second active period must be rejected
        self.client.post(reverse('periode_create'), {
            'nama_periode': 'Tahap II 2026',
            'tahun': 2026,
            'tanggal_mulai': '2026-04-01',
            'tanggal_selesai': '2026-06-30',
            'status_periode': 'AKTIF',
        })
        self.assertEqual(PeriodeBLT.objects.count(), 1)

        # Add valid quota & reject negative quota
        self.client.post(reverse('kuota_dusun_create'), {
            'periode': p1.pk,
            'dusun': self.dusun1.pk,
            'jumlah_kuota': 5,
        })
        self.client.post(reverse('kuota_dusun_create'), {
            'periode': p1.pk,
            'dusun': self.dusun2.pk,
            'jumlah_kuota': -3,
        })
        self.assertEqual(KuotaDusun.objects.count(), 1)

        # Close period -> kuota becomes read-only
        self.client.post(reverse('periode_close', args=[p1.pk]))
        p1.refresh_from_db()
        self.assertEqual(p1.status_periode, 'SELESAI')

        self.client.post(reverse('kuota_dusun_create'), {
            'periode': p1.pk,
            'dusun': self.dusun2.pk,
            'jumlah_kuota': 4,
        })
        self.assertEqual(KuotaDusun.objects.count(), 1)
