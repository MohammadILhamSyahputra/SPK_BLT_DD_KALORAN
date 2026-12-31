from decimal import Decimal, InvalidOperation
from django.contrib import messages
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .decorators import get_user_role, role_required
from .models import Kriteria, SubKriteria


def _base_context(request):
    return {
        'role': get_user_role(request.user),
        'profil': getattr(request.user, 'profil', None),
    }


# ==============================================================================
# KRITERIA & SUB KRITERIA (Aktor: Perangkat Desa)
# ==============================================================================
def _validate_kriteria_payload(post_data, exclude_pk=None):
    kode = post_data.get('kode_kriteria', '').strip().upper()
    nama = post_data.get('nama_kriteria', '').strip()
    jenis = post_data.get('jenis_kriteria', '').strip().lower()

    errors = []
    if not kode:
        errors.append('Kode kriteria wajib diisi.')
    elif len(kode) > 10:
        errors.append('Kode kriteria maksimal 10 karakter.')

    if not nama:
        errors.append('Nama kriteria wajib diisi.')
    elif len(nama) > 100:
        errors.append('Nama kriteria maksimal 100 karakter.')

    valid_jenis = {code for code, _ in Kriteria.JENIS_CHOICES}
    if jenis not in valid_jenis:
        errors.append('Jenis kriteria harus Benefit atau Cost.')

    qs = Kriteria.objects.all()
    if exclude_pk is not None:
        qs = qs.exclude(pk=exclude_pk)
    if kode and qs.filter(kode_kriteria__iexact=kode).exists():
        errors.append(f'Kode kriteria "{kode}" sudah digunakan.')

    cleaned = {
        'kode_kriteria': kode,
        'nama_kriteria': nama,
        'jenis_kriteria': jenis,
    }
    return errors, cleaned


def _validate_sub_kriteria_payload(post_data, kriteria, exclude_pk=None):
    nama = post_data.get('nama_sub_kriteria', '').strip()
    skor_raw = post_data.get('skor', '').strip().replace(',', '.')

    errors = []
    if not nama:
        errors.append('Nama sub kriteria wajib diisi.')
    elif len(nama) > 150:
        errors.append('Nama sub kriteria maksimal 150 karakter.')

    skor = None
    try:
        skor = Decimal(skor_raw)
        if skor <= 0 or skor > Decimal('999.99'):
            errors.append('Skor sub kriteria harus lebih dari 0 dan maksimal 999.99.')
    except (InvalidOperation, ValueError):
        errors.append('Skor sub kriteria harus berupa angka yang valid.')

    qs = SubKriteria.objects.filter(kriteria=kriteria)
    if exclude_pk is not None:
        qs = qs.exclude(pk=exclude_pk)
    if nama and qs.filter(nama_sub_kriteria__iexact=nama).exists():
        errors.append(f'Sub kriteria "{nama}" sudah ada pada kriteria {kriteria.kode_kriteria}.')

    cleaned = {
        'nama_sub_kriteria': nama,
        'skor': skor,
    }
    return errors, cleaned


@role_required('PERANGKAT_DESA')
def kriteria_list(request):
    status_filter = request.GET.get('status', 'semua').strip()
    kriteria_qs = Kriteria.objects.annotate(
        jumlah_sub=Count('sub_kriteria', filter=Q(sub_kriteria__status_aktif=True))
    ).order_by('kode_kriteria')

    if status_filter == 'aktif':
        kriteria_qs = kriteria_qs.filter(status_aktif=True)
    elif status_filter == 'nonaktif':
        kriteria_qs = kriteria_qs.filter(status_aktif=False)

    kriteria_items = list(kriteria_qs)
    selected_id = request.GET.get('kriteria', '').strip()
    selected_kriteria = None
    if selected_id.isdigit():
        selected_kriteria = Kriteria.objects.filter(pk=int(selected_id)).first()
    if selected_kriteria is None and kriteria_items:
        selected_kriteria = kriteria_items[0]

    if selected_kriteria:
        sub_list = SubKriteria.objects.filter(kriteria=selected_kriteria).order_by('-status_aktif', 'skor', 'nama_sub_kriteria')
    else:
        sub_list = SubKriteria.objects.none()

    context = {
        **_base_context(request),
        'active_menu': 'kriteria',
        'kriteria_list': kriteria_items,
        'selected_kriteria': selected_kriteria,
        'sub_list': sub_list,
        'status_filter': status_filter,
        'total_kriteria_aktif': Kriteria.objects.filter(status_aktif=True).count(),
    }
    return render(request, 'spk_blt_dd/kriteria_list.html', context)


@role_required('PERANGKAT_DESA')
@require_POST
def kriteria_create(request):
    errors, cleaned = _validate_kriteria_payload(request.POST)
    if errors:
        for err in errors:
            messages.error(request, err)
        return redirect('kriteria_list')

    kriteria = Kriteria.objects.create(**cleaned, status_aktif=True)
    messages.success(request, f'Kriteria "{kriteria.kode_kriteria} - {kriteria.nama_kriteria}" berhasil ditambahkan.')
    return redirect(f'/kriteria/?kriteria={kriteria.pk}')


@role_required('PERANGKAT_DESA')
@require_POST
def kriteria_update(request, pk):
    kriteria = get_object_or_404(Kriteria, pk=pk)
    errors, cleaned = _validate_kriteria_payload(request.POST, exclude_pk=kriteria.pk)
    if errors:
        for err in errors:
            messages.error(request, err)
        return redirect(f'/kriteria/?kriteria={kriteria.pk}')

    for field, value in cleaned.items():
        setattr(kriteria, field, value)
    kriteria.save()
    messages.success(request, f'Kriteria "{kriteria.kode_kriteria} - {kriteria.nama_kriteria}" berhasil diperbarui.')
    return redirect(f'/kriteria/?kriteria={kriteria.pk}')


@role_required('PERANGKAT_DESA')
@require_POST
def kriteria_delete(request, pk):
    kriteria = get_object_or_404(Kriteria, pk=pk)
    aksi = request.POST.get('aksi', 'hapus')

    if aksi == 'aktifkan':
        kriteria.status_aktif = True
        kriteria.save(update_fields=['status_aktif'])
        messages.success(request, f'Kriteria "{kriteria.kode_kriteria}" diaktifkan kembali.')
        return redirect(f'/kriteria/?kriteria={kriteria.pk}')

    sudah_dipakai = (
        kriteria.penilaian_calon.exists()
        or kriteria.riwayat_bobot.exists()
        or kriteria.perbandingan_baris.exists()
        or kriteria.perbandingan_kolom.exists()
    )
    if aksi == 'nonaktifkan' or sudah_dipakai:
        kriteria.status_aktif = False
        kriteria.save(update_fields=['status_aktif'])
        if aksi == 'hapus' and sudah_dipakai:
            messages.warning(
                request,
                f'Kriteria "{kriteria.kode_kriteria}" sudah digunakan dalam perhitungan/penilaian sehingga dinonaktifkan (bukan dihapus permanen).'
            )
        else:
            messages.success(request, f'Kriteria "{kriteria.kode_kriteria}" berhasil dinonaktifkan.')
        return redirect(f'/kriteria/?kriteria={kriteria.pk}')

    label = f'{kriteria.kode_kriteria} - {kriteria.nama_kriteria}'
    kriteria.delete()
    messages.success(request, f'Kriteria "{label}" berhasil dihapus.')
    return redirect('kriteria_list')


@role_required('PERANGKAT_DESA')
@require_POST
def sub_kriteria_create(request):
    kriteria_id = request.POST.get('kriteria', '').strip()
    kriteria = Kriteria.objects.filter(pk=kriteria_id).first() if kriteria_id.isdigit() else None
    if kriteria is None:
        messages.error(request, 'Kriteria induk tidak ditemukan.')
        return redirect('kriteria_list')

    errors, cleaned = _validate_sub_kriteria_payload(request.POST, kriteria)
    if errors:
        for err in errors:
            messages.error(request, err)
        return redirect(f'/kriteria/?kriteria={kriteria.pk}')

    sub = SubKriteria.objects.create(kriteria=kriteria, **cleaned, status_aktif=True)
    messages.success(request, f'Sub kriteria "{sub.nama_sub_kriteria}" berhasil ditambahkan.')
    return redirect(f'/kriteria/?kriteria={kriteria.pk}')


@role_required('PERANGKAT_DESA')
@require_POST
def sub_kriteria_update(request, pk):
    sub = get_object_or_404(SubKriteria, pk=pk)
    errors, cleaned = _validate_sub_kriteria_payload(request.POST, sub.kriteria, exclude_pk=sub.pk)
    if errors:
        for err in errors:
            messages.error(request, err)
        return redirect(f'/kriteria/?kriteria={sub.kriteria_id}')

    for field, value in cleaned.items():
        setattr(sub, field, value)
    sub.save()
    messages.success(request, f'Sub kriteria "{sub.nama_sub_kriteria}" berhasil diperbarui.')
    return redirect(f'/kriteria/?kriteria={sub.kriteria_id}')


@role_required('PERANGKAT_DESA')
@require_POST
def sub_kriteria_delete(request, pk):
    sub = get_object_or_404(SubKriteria, pk=pk)
    kriteria_id = sub.kriteria_id
    aksi = request.POST.get('aksi', 'hapus')

    if aksi == 'aktifkan':
        sub.status_aktif = True
        sub.save(update_fields=['status_aktif'])
        messages.success(request, f'Sub kriteria "{sub.nama_sub_kriteria}" diaktifkan kembali.')
        return redirect(f'/kriteria/?kriteria={kriteria_id}')

    sudah_dipakai = sub.penilaian_calon.exists()
    if aksi == 'nonaktifkan' or sudah_dipakai:
        sub.status_aktif = False
        sub.save(update_fields=['status_aktif'])
        if aksi == 'hapus' and sudah_dipakai:
            messages.warning(
                request,
                f'Sub kriteria "{sub.nama_sub_kriteria}" sudah digunakan pada penilaian calon sehingga dinonaktifkan.'
            )
        else:
            messages.success(request, f'Sub kriteria "{sub.nama_sub_kriteria}" berhasil dinonaktifkan.')
        return redirect(f'/kriteria/?kriteria={kriteria_id}')

    nama = sub.nama_sub_kriteria
    sub.delete()
    messages.success(request, f'Sub kriteria "{nama}" berhasil dihapus.')
    return redirect(f'/kriteria/?kriteria={kriteria_id}')

