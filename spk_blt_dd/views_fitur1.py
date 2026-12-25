from datetime import date
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .decorators import get_user_role, role_required
from .impor_kk import build_kk_template_excel, export_kk_to_excel, import_kk_from_excel
from .models import Dusun, KartuKeluarga, KuotaDusun, PeriodeBLT


DEFAULT_DUSUN = [
    'Dusun Kaloran',
    'Dusun Nanggungan',
    'Dusun Barengan',
    'Dusun Bulakmiri',
]


def _ensure_default_dusun():
    if not Dusun.objects.exists():
        Dusun.objects.bulk_create([Dusun(nama_dusun=nama) for nama in DEFAULT_DUSUN])


def _base_context(request):
    return {
        'role': get_user_role(request.user),
        'profil': getattr(request.user, 'profil', None),
    }


def _validate_kk_payload(post_data, exclude_pk=None):
    no_kk = post_data.get('no_kk', '').strip()
    nik = post_data.get('nik_kepala_keluarga', '').strip()
    nama = post_data.get('nama_kepala_keluarga', '').strip()
    dusun_id = post_data.get('dusun', '').strip()
    jumlah_raw = post_data.get('jumlah_anggota', '').strip()
    alamat = post_data.get('alamat', '').strip()
    rt = post_data.get('rt', '').strip()
    rw = post_data.get('rw', '').strip()

    errors = []
    if not no_kk or len(no_kk) != 16 or not no_kk.isdigit():
        errors.append('No. KK wajib diisi dan harus berupa 16 digit angka.')
    if not nik or len(nik) != 16 or not nik.isdigit():
        errors.append('NIK Kepala Keluarga wajib diisi dan harus berupa 16 digit angka.')
    if not nama:
        errors.append('Nama Kepala Keluarga wajib diisi.')
    if not dusun_id or not dusun_id.isdigit():
        errors.append('Dusun wajib dipilih.')

    try:
        jumlah_anggota = int(jumlah_raw)
        if jumlah_anggota < 1:
            errors.append('Jumlah anggota keluarga minimal 1.')
    except (TypeError, ValueError):
        jumlah_anggota = None
        errors.append('Jumlah anggota keluarga harus berupa angka bulat.')

    if not alamat:
        errors.append('Alamat wajib diisi.')
    if not rt:
        errors.append('RT wajib diisi.')
    if not rw:
        errors.append('RW wajib diisi.')

    dusun_obj = Dusun.objects.filter(pk=dusun_id).first() if dusun_id.isdigit() else None
    if dusun_id.isdigit() and dusun_obj is None:
        errors.append('Dusun yang dipilih tidak ditemukan.')

    kk_qs = KartuKeluarga.objects.all()
    if exclude_pk is not None:
        kk_qs = kk_qs.exclude(pk=exclude_pk)

    if no_kk and kk_qs.filter(no_kk=no_kk).exists():
        errors.append(f'No. KK {no_kk} sudah terdaftar pada sistem.')
    if nik and kk_qs.filter(nik_kepala_keluarga=nik).exists():
        errors.append(f'NIK Kepala Keluarga {nik} sudah terdaftar pada sistem.')

    cleaned = {
        'no_kk': no_kk,
        'nik_kepala_keluarga': nik,
        'nama_kepala_keluarga': nama,
        'dusun': dusun_obj,
        'jumlah_anggota': jumlah_anggota,
        'alamat': alamat,
        'rt': rt,
        'rw': rw,
    }
    return errors, cleaned


# ==============================================================================
# DATA KEPALA KELUARGA (Activity Diagram 2)
# ==============================================================================
@role_required('STAF_DESA')
def kepala_keluarga_list(request):
    _ensure_default_dusun()
    q = request.GET.get('q', '').strip()
    dusun_filter = request.GET.get('dusun', '').strip()
    status_filter = request.GET.get('status', 'aktif').strip()

    qs = KartuKeluarga.objects.select_related('dusun').order_by('dusun__id_dusun', 'nama_kepala_keluarga')

    if status_filter == 'aktif':
        qs = qs.filter(status_aktif=True)
    elif status_filter == 'nonaktif':
        qs = qs.filter(status_aktif=False)

    if dusun_filter.isdigit():
        qs = qs.filter(dusun_id=int(dusun_filter))

    if q:
        qs = qs.filter(
            Q(no_kk__icontains=q)
            | Q(nik_kepala_keluarga__icontains=q)
            | Q(nama_kepala_keluarga__icontains=q)
        )

    paginator = Paginator(qs, 15)
    page_obj = paginator.get_page(request.GET.get('page'))

    context = {
        **_base_context(request),
        'active_menu': 'kepala_keluarga',
        'page_obj': page_obj,
        'dusun_list': Dusun.objects.order_by('id_dusun'),
        'total_semua_kk': KartuKeluarga.objects.filter(status_aktif=True).count(),
        'q': q,
        'dusun_filter': dusun_filter,
        'status_filter': status_filter,
    }
    return render(request, 'spk_blt_dd/kepala_keluarga.html', context)


@role_required('STAF_DESA')
@require_POST
def kepala_keluarga_create(request):
    errors, cleaned = _validate_kk_payload(request.POST)
    if errors:
        for err in errors:
            messages.error(request, err)
        return redirect('kepala_keluarga_list')

    KartuKeluarga.objects.create(**cleaned, status_aktif=True)
    messages.success(
        request,
        f'Data Kepala Keluarga "{cleaned["nama_kepala_keluarga"]}" berhasil ditambahkan.'
    )
    return redirect('kepala_keluarga_list')


@role_required('STAF_DESA')
@require_POST
def kepala_keluarga_update(request, pk):
    kk = get_object_or_404(KartuKeluarga, pk=pk)
    errors, cleaned = _validate_kk_payload(request.POST, exclude_pk=kk.pk)
    if errors:
        for err in errors:
            messages.error(request, err)
        return redirect('kepala_keluarga_list')

    for field, value in cleaned.items():
        setattr(kk, field, value)
    kk.save()
    messages.success(request, f'Data Kepala Keluarga "{kk.nama_kepala_keluarga}" berhasil diperbarui.')
    return redirect('kepala_keluarga_list')


@role_required('STAF_DESA')
@require_POST
def kepala_keluarga_delete(request, pk):
    kk = get_object_or_404(KartuKeluarga, pk=pk)
    aksi = request.POST.get('aksi', 'hapus')

    if aksi == 'aktifkan':
        kk.status_aktif = True
        kk.save(update_fields=['status_aktif'])
        messages.success(request, f'Data Kepala Keluarga "{kk.nama_kepala_keluarga}" diaktifkan kembali.')
        return redirect('kepala_keluarga_list')

    if aksi == 'nonaktifkan' or kk.riwayat_calon.exists():
        kk.status_aktif = False
        kk.save(update_fields=['status_aktif'])
        if aksi == 'hapus' and kk.riwayat_calon.exists():
            messages.warning(
                request,
                f'"{kk.nama_kepala_keluarga}" memiliki riwayat seleksi BLT-DD sehingga dinonaktifkan (bukan dihapus permanen).'
            )
        else:
            messages.success(request, f'Data Kepala Keluarga "{kk.nama_kepala_keluarga}" berhasil dinonaktifkan.')
        return redirect('kepala_keluarga_list')

    nama = kk.nama_kepala_keluarga
    kk.delete()
    messages.success(request, f'Data Kepala Keluarga "{nama}" berhasil dihapus.')
    return redirect('kepala_keluarga_list')


@role_required('STAF_DESA')
@require_POST
def kepala_keluarga_import(request):
    uploaded = request.FILES.get('file_excel')
    if not uploaded:
        messages.error(request, 'Pilih berkas Excel (.xlsx) terlebih dahulu sebelum mengimpor.')
        return redirect('kepala_keluarga_list')

    result = import_kk_from_excel(uploaded)
    if not result['ok']:
        messages.error(request, result['error'])
        return redirect('kepala_keluarga_list')

    summary = (
        f"Impor selesai: {result['inserted']} data ditambahkan, "
        f"{result['skipped']} dilewati (No. KK/NIK sudah ada)."
    )
    if result['inserted'] > 0:
        messages.success(request, summary)
    else:
        messages.info(request, summary)

    for err in result['errors'][:5]:
        messages.warning(request, err)
    if len(result['errors']) > 5:
        messages.warning(
            request,
            f"Terdapat {len(result['errors']) - 5} baris bermasalah lainnya yang tidak ditampilkan."
        )
    return redirect('kepala_keluarga_list')


@role_required('STAF_DESA')
def kepala_keluarga_template_excel(request):
    _ensure_default_dusun()
    buf = build_kk_template_excel()
    response = HttpResponse(
        buf.getvalue(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
    response['Content-Disposition'] = 'attachment; filename="template_data_kepala_keluarga.xlsx"'
    return response


@role_required('STAF_DESA')
def kepala_keluarga_export_excel(request):
    queryset = KartuKeluarga.objects.select_related('dusun').order_by(
        'dusun__nama_dusun', 'nama_kepala_keluarga'
    )
    buf = export_kk_to_excel(queryset)
    response = HttpResponse(
        buf.getvalue(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
    response['Content-Disposition'] = 'attachment; filename="data_kepala_keluarga.xlsx"'
    return response


# ==============================================================================
# PERIODE BLT-DD & KUOTA DUSUN (Activity Diagram 3)
# ==============================================================================
def _validate_periode_payload(post_data, exclude_pk=None):
    nama_periode = post_data.get('nama_periode', '').strip()
    tahun_raw = post_data.get('tahun', '').strip()
    tgl_mulai_raw = post_data.get('tanggal_mulai', '').strip()
    tgl_selesai_raw = post_data.get('tanggal_selesai', '').strip()
    status_periode = post_data.get('status_periode', 'DRAFT').strip()

    errors = []
    if not nama_periode:
        errors.append('Nama periode wajib diisi.')

    try:
        tahun = int(tahun_raw)
        if tahun < 2000 or tahun > 2100:
            errors.append('Tahun periode tidak valid.')
    except (TypeError, ValueError):
        tahun = None
        errors.append('Tahun periode harus berupa angka.')

    try:
        tanggal_mulai = date.fromisoformat(tgl_mulai_raw)
    except ValueError:
        tanggal_mulai = None
        errors.append('Tanggal mulai tidak valid.')

    try:
        tanggal_selesai = date.fromisoformat(tgl_selesai_raw)
    except ValueError:
        tanggal_selesai = None
        errors.append('Tanggal selesai tidak valid.')

    if tanggal_mulai and tanggal_selesai and tanggal_selesai < tanggal_mulai:
        errors.append('Tanggal selesai tidak boleh lebih awal dari tanggal mulai.')

    valid_statuses = {code for code, _ in PeriodeBLT.STATUS_CHOICES}
    if status_periode not in valid_statuses:
        errors.append('Status periode tidak valid.')

    if status_periode == 'AKTIF':
        qs = PeriodeBLT.objects.filter(status_periode='AKTIF')
        if exclude_pk is not None:
            qs = qs.exclude(pk=exclude_pk)
        if qs.exists():
            errors.append('Sudah ada periode yang berstatus Aktif. Tutup periode aktif terlebih dahulu.')

    cleaned = {
        'nama_periode': nama_periode,
        'tahun': tahun,
        'tanggal_mulai': tanggal_mulai,
        'tanggal_selesai': tanggal_selesai,
        'status_periode': status_periode,
    }
    return errors, cleaned


@role_required('STAF_DESA')
def periode_kuota_view(request):
    _ensure_default_dusun()
    periode_list = PeriodeBLT.objects.all()

    selected_id = request.GET.get('periode', '').strip()
    selected_periode = None
    if selected_id.isdigit():
        selected_periode = PeriodeBLT.objects.filter(pk=int(selected_id)).first()
    if selected_periode is None:
        selected_periode = PeriodeBLT.objects.filter(status_periode='AKTIF').first() or periode_list.first()

    if selected_periode:
        kuota_list = KuotaDusun.objects.select_related('dusun').filter(
            periode=selected_periode
        ).order_by('dusun__id_dusun')
        total_kuota = kuota_list.aggregate(total=Sum('jumlah_kuota'))['total'] or 0
        used_dusun_ids = set(kuota_list.values_list('dusun_id', flat=True))
        available_dusun = Dusun.objects.exclude(id_dusun__in=used_dusun_ids).order_by('id_dusun')
    else:
        kuota_list = KuotaDusun.objects.none()
        total_kuota = 0
        available_dusun = Dusun.objects.order_by('id_dusun')

    context = {
        **_base_context(request),
        'active_menu': 'periode_kuota',
        'periode_list': periode_list,
        'selected_periode': selected_periode,
        'kuota_list': kuota_list,
        'total_kuota': total_kuota,
        'dusun_list': Dusun.objects.order_by('id_dusun'),
        'available_dusun': available_dusun,
    }
    return render(request, 'spk_blt_dd/periode_kuota.html', context)


@role_required('STAF_DESA')
@require_POST
def periode_create(request):
    errors, cleaned = _validate_periode_payload(request.POST)
    if errors:
        for err in errors:
            messages.error(request, err)
        return redirect('periode_kuota')

    periode = PeriodeBLT.objects.create(**cleaned)
    messages.success(request, f'Periode "{periode.nama_periode}" berhasil ditambahkan.')
    return redirect(f"/periode-kuota/?periode={periode.pk}")


@role_required('STAF_DESA')
@require_POST
def periode_update(request, pk):
    periode = get_object_or_404(PeriodeBLT, pk=pk)
    if periode.status_periode == 'SELESAI':
        messages.error(request, 'Periode yang sudah ditutup tidak dapat diubah.')
        return redirect(f"/periode-kuota/?periode={periode.pk}")

    errors, cleaned = _validate_periode_payload(request.POST, exclude_pk=periode.pk)
    if errors:
        for err in errors:
            messages.error(request, err)
        return redirect(f"/periode-kuota/?periode={periode.pk}")

    for field, value in cleaned.items():
        setattr(periode, field, value)
    periode.save()
    messages.success(request, f'Periode "{periode.nama_periode}" berhasil diperbarui.')
    return redirect(f"/periode-kuota/?periode={periode.pk}")


@role_required('STAF_DESA')
@require_POST
def periode_close(request, pk):
    periode = get_object_or_404(PeriodeBLT, pk=pk)
    if periode.status_periode == 'SELESAI':
        messages.info(request, f'Periode "{periode.nama_periode}" sudah berstatus Ditutup.')
    else:
        periode.status_periode = 'SELESAI'
        periode.save(update_fields=['status_periode'])
        messages.success(
            request,
            f'Periode "{periode.nama_periode}" berhasil ditutup. Data kuota pada periode ini kini hanya dapat dilihat.'
        )
    return redirect(f"/periode-kuota/?periode={periode.pk}")


@role_required('STAF_DESA')
@require_POST
def kuota_dusun_create(request):
    periode_id = request.POST.get('periode', '').strip()
    dusun_id = request.POST.get('dusun', '').strip()
    kuota_raw = request.POST.get('jumlah_kuota', '').strip()

    periode = PeriodeBLT.objects.filter(pk=periode_id).first() if periode_id.isdigit() else None
    if periode is None:
        messages.error(request, 'Periode tidak ditemukan.')
        return redirect('periode_kuota')

    if periode.status_periode == 'SELESAI':
        messages.error(request, 'Kuota pada periode yang sudah ditutup tidak dapat ditambah.')
        return redirect(f"/periode-kuota/?periode={periode.pk}")

    dusun = Dusun.objects.filter(pk=dusun_id).first() if dusun_id.isdigit() else None
    if dusun is None:
        messages.error(request, 'Dusun wajib dipilih.')
        return redirect(f"/periode-kuota/?periode={periode.pk}")

    if KuotaDusun.objects.filter(periode=periode, dusun=dusun).exists():
        messages.error(request, f'Kuota untuk {dusun.nama_dusun} pada periode ini sudah ada.')
        return redirect(f"/periode-kuota/?periode={periode.pk}")

    try:
        jumlah_kuota = int(kuota_raw)
        if jumlah_kuota < 0:
            raise ValueError
    except (TypeError, ValueError):
        messages.error(request, 'Nilai kuota harus berupa angka bulat non-negatif (0 atau lebih).')
        return redirect(f"/periode-kuota/?periode={periode.pk}")

    KuotaDusun.objects.create(periode=periode, dusun=dusun, jumlah_kuota=jumlah_kuota)
    messages.success(request, f'Kuota {dusun.nama_dusun} ({jumlah_kuota} KK) berhasil disimpan.')
    return redirect(f"/periode-kuota/?periode={periode.pk}")


@role_required('STAF_DESA')
@require_POST
def kuota_dusun_update(request, pk):
    kuota = get_object_or_404(KuotaDusun, pk=pk)
    if kuota.periode.status_periode == 'SELESAI':
        messages.error(request, 'Kuota pada periode yang sudah ditutup tidak dapat diubah.')
        return redirect(f"/periode-kuota/?periode={kuota.periode_id}")

    kuota_raw = request.POST.get('jumlah_kuota', '').strip()
    try:
        jumlah_kuota = int(kuota_raw)
        if jumlah_kuota < 0:
            raise ValueError
    except (TypeError, ValueError):
        messages.error(request, 'Nilai kuota harus berupa angka bulat non-negatif (0 atau lebih).')
        return redirect(f"/periode-kuota/?periode={kuota.periode_id}")

    kuota.jumlah_kuota = jumlah_kuota
    kuota.save(update_fields=['jumlah_kuota'])
    messages.success(request, f'Kuota {kuota.dusun.nama_dusun} berhasil diperbarui menjadi {jumlah_kuota} KK.')
    return redirect(f"/periode-kuota/?periode={kuota.periode_id}")


@role_required('STAF_DESA')
@require_POST
def kuota_dusun_delete(request, pk):
    kuota = get_object_or_404(KuotaDusun, pk=pk)
    periode_id = kuota.periode_id
    if kuota.periode.status_periode == 'SELESAI':
        messages.error(request, 'Kuota pada periode yang sudah ditutup tidak dapat dihapus.')
        return redirect(f"/periode-kuota/?periode={periode_id}")

    nama_dusun = kuota.dusun.nama_dusun
    kuota.delete()
    messages.success(request, f'Kuota {nama_dusun} berhasil dihapus.')
    return redirect(f"/periode-kuota/?periode={periode_id}")

