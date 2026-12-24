import io
import re
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from django.db import transaction

from .models import Dusun, KartuKeluarga


COLUMN_ALIASES = {
    'no_kk': ['no_kk', 'nokk', 'nomor_kk', 'no. kk', 'no kk'],
    'nik_kepala_keluarga': [
        'nik_kepala_keluarga', 'nik_kepala', 'nik', 'nik_kk', 'no_nik',
    ],
    'nama_kepala_keluarga': [
        'nama_kepala_keluarga', 'nama_kk', 'nama_lengkap', 'nama',
    ],
    'dusun': ['dusun', 'nama_dusun', 'wilayah_dusun'],
    'jumlah_anggota': ['jumlah_anggota', 'jml_anggota', 'jumlah_keluarga', 'anggota'],
    'alamat': ['alamat', 'alamat_lengkap'],
    'rt': ['rt'],
    'rw': ['rw'],
    'hubungan_keluarga': [
        'hubungan_keluarga', 'shdk', 'status_hubungan', 'hubungan',
        'status_hubungan_dalam_keluarga',
    ],
}


def _normalize_col(name):
    return re.sub(r'\s+', '_', str(name).strip().lower())


def _resolve_columns(df_columns):
    normalized_map = {_normalize_col(col): col for col in df_columns}
    resolved = {}
    for canonical, aliases in COLUMN_ALIASES.items():
        for alias in aliases:
            norm_alias = _normalize_col(alias)
            if norm_alias in normalized_map:
                resolved[canonical] = normalized_map[norm_alias]
                break
    return resolved


def _clean_digit_str(val):
    if pd.isna(val):
        return ''
    s = str(val).strip()
    if s.endswith('.0'):
        s = s[:-2]
    return re.sub(r'\s+', '', s)


def _clean_str(val, default=''):
    if pd.isna(val):
        return default
    s = str(val).strip()
    if s.endswith('.0') and s[:-2].isdigit():
        s = s[:-2]
    return s


def _match_dusun(raw_dusun, dusun_lookup):
    key = _clean_str(raw_dusun).lower()
    if not key:
        return None
    if key in dusun_lookup:
        return dusun_lookup[key]
    if not key.startswith('dusun ') and f'dusun {key}' in dusun_lookup:
        return dusun_lookup[f'dusun {key}']
    if key.startswith('dusun ') and key[6:] in dusun_lookup:
        return dusun_lookup[key[6:]]
    return None


def import_kk_from_excel(uploaded_file):
    """
    Impor data Kartu Keluarga dari file Excel/SIAK (.xlsx).
    Mendukung:
    1) Format ringkas (1 baris = 1 KK dengan kolom jumlah_anggota)
    2) Format detail SIAK (1 baris = 1 anggota, mengelompokkan per no_kk,
       mengambil kepala keluarga dan menghitung jumlah anggotanya).
    """
    filename = getattr(uploaded_file, 'name', '').lower()
    if not filename.endswith(('.xlsx', '.xls')):
        return {
            'ok': False,
            'error': 'Format berkas tidak valid. Harap unggah file Excel (.xlsx).',
            'inserted': 0,
            'skipped': 0,
            'errors': [],
        }

    try:
        df = pd.read_excel(uploaded_file, dtype=str)
    except Exception as exc:
        return {
            'ok': False,
            'error': f'Berkas Excel gagal dibaca: {exc}',
            'inserted': 0,
            'skipped': 0,
            'errors': [],
        }

    if df.empty:
        return {
            'ok': False,
            'error': 'Berkas Excel kosong (tidak ada baris data).',
            'inserted': 0,
            'skipped': 0,
            'errors': [],
        }

    col_map = _resolve_columns(df.columns)
    required = ['no_kk', 'nik_kepala_keluarga', 'nama_kepala_keluarga', 'dusun']
    missing = [req for req in required if req not in col_map]
    if missing:
        return {
            'ok': False,
            'error': (
                'Kolom wajib tidak ditemukan pada file Excel: '
                + ', '.join(missing)
                + '. Gunakan template Excel agar format sesuai.'
            ),
            'inserted': 0,
            'skipped': 0,
            'errors': [],
        }

    # Bangun lookup dusun (case-insensitive)
    dusun_lookup = {d.nama_dusun.strip().lower(): d for d in Dusun.objects.all()}
    existing_no_kk = set(KartuKeluarga.objects.values_list('no_kk', flat=True))
    existing_nik = set(KartuKeluarga.objects.values_list('nik_kepala_keluarga', flat=True))

    # Jika ada kolom hubungan_keluarga (format SIAK per anggota), kelompokkan per no_kk
    has_hubungan = 'hubungan_keluarga' in col_map
    records = []

    if has_hubungan:
        grouped = {}
        for idx, row in df.iterrows():
            no_kk = _clean_digit_str(row[col_map['no_kk']])
            if not no_kk:
                continue
            grouped.setdefault(no_kk, []).append((idx + 2, row))

        for no_kk, rows in grouped.items():
            kepala_row_info = None
            for row_num, row in rows:
                hub = _clean_str(row[col_map['hubungan_keluarga']]).lower()
                if 'kepala' in hub:
                    kepala_row_info = (row_num, row)
                    break
            if kepala_row_info is None:
                kepala_row_info = rows[0]

            row_num, k_row = kepala_row_info
            jml = len(rows)
            if 'jumlah_anggota' in col_map:
                raw_jml = _clean_str(k_row[col_map['jumlah_anggota']])
                if raw_jml.isdigit() and int(raw_jml) > 0:
                    jml = int(raw_jml)
            records.append((row_num, k_row, jml))
    else:
        for idx, row in df.iterrows():
            raw_jml = _clean_str(row[col_map['jumlah_anggota']]) if 'jumlah_anggota' in col_map else '1'
            jml = int(raw_jml) if raw_jml.isdigit() and int(raw_jml) > 0 else 1
            records.append((idx + 2, row, jml))

    inserted = 0
    skipped = 0
    errors = []
    to_create = []

    for row_num, row, jml_anggota in records:
        no_kk = _clean_digit_str(row[col_map['no_kk']])
        nik = _clean_digit_str(row[col_map['nik_kepala_keluarga']])
        nama = _clean_str(row[col_map['nama_kepala_keluarga']])
        raw_dusun = _clean_str(row[col_map['dusun']])
        alamat = _clean_str(row[col_map['alamat']], '-') if 'alamat' in col_map else '-'
        rt = _clean_str(row[col_map['rt']], '001') if 'rt' in col_map else '001'
        rw = _clean_str(row[col_map['rw']], '001') if 'rw' in col_map else '001'

        if not no_kk or not nik or not nama:
            errors.append(f'Baris {row_num}: No. KK, NIK, dan Nama Kepala Keluarga wajib diisi.')
            continue
        if len(no_kk) != 16 or not no_kk.isdigit():
            errors.append(f'Baris {row_num}: No. KK ({no_kk}) harus 16 digit angka.')
            continue
        if len(nik) != 16 or not nik.isdigit():
            errors.append(f'Baris {row_num}: NIK ({nik}) harus 16 digit angka.')
            continue

        dusun_obj = _match_dusun(raw_dusun, dusun_lookup)
        if dusun_obj is None:
            errors.append(f'Baris {row_num}: Dusun "{raw_dusun}" tidak ditemukan di master Dusun.')
            continue

        if no_kk in existing_no_kk or nik in existing_nik:
            skipped += 1
            continue

        existing_no_kk.add(no_kk)
        existing_nik.add(nik)
        to_create.append(
            KartuKeluarga(
                no_kk=no_kk,
                nik_kepala_keluarga=nik,
                nama_kepala_keluarga=nama[:100],
                dusun=dusun_obj,
                jumlah_anggota=jml_anggota,
                alamat=(alamat or '-')[:255],
                rt=(rt or '001')[:5],
                rw=(rw or '001')[:5],
                status_aktif=True,
            )
        )

    if to_create:
        with transaction.atomic():
            KartuKeluarga.objects.bulk_create(to_create)
            inserted = len(to_create)

    return {
        'ok': True,
        'error': '',
        'inserted': inserted,
        'skipped': skipped,
        'errors': errors,
    }


def build_kk_template_excel():
    """Membuat file Excel template untuk impor data Kepala Keluarga."""
    wb = Workbook()
    ws = wb.active
    ws.title = 'Template Data KK'

    headers = [
        'no_kk',
        'nik_kepala_keluarga',
        'nama_kepala_keluarga',
        'dusun',
        'jumlah_anggota',
        'alamat',
        'rt',
        'rw',
    ]
    ws.append(headers)

    header_fill = PatternFill(start_color='14533C', end_color='14533C', fill_type='solid')
    header_font = Font(color='FFFFFF', bold=True)
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font

    ws.append([
        '3518010101230001',
        '3518011205800001',
        'Budi Santoso',
        'Dusun Kaloran',
        4,
        'Jl. Raya Kaloran No. 12',
        '001',
        '002',
    ])

    for col in ws.columns:
        max_len = max(len(str(c.value or '')) for c in col)
        ws.column_dimensions[col[0].column_letter].width = max(max_len + 4, 14)

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf

