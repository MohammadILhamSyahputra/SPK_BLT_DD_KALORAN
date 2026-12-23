from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout, get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Sum

from .models import (
    KartuKeluarga,
    PeriodeBLT,
    KuotaDusun,
    CalonPenerima,
    Kriteria,
    PerhitunganAHP,
    PerhitunganTOPSIS,
)

User = get_user_model()


def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')

    if request.method == 'POST':
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')

        # Cari user berdasarkan email
        user_obj = User.objects.filter(email__iexact=email).first()
        if user_obj is None:
            messages.error(request, 'Alamat email tidak terdaftar.')
            return render(request, 'spk_blt_dd/login.html')

        user = authenticate(request, username=user_obj.username, password=password)
        if user is not None:
            if not user.is_active:
                messages.error(request, 'Akun Anda tidak aktif.')
                return render(request, 'spk_blt_dd/login.html')
            login(request, user)
            return redirect('dashboard')
        else:
            messages.error(request, 'Kata sandi yang Anda masukkan salah.')

    return render(request, 'spk_blt_dd/login.html')


def logout_view(request):
    logout(request)
    return redirect('login')


@login_required(login_url='login')
def dashboard_view(request):
    # Ambil role dari ProfilPengguna (default ke STAF_DESA jika superuser belum punya profil)
    profil = getattr(request.user, 'profil', None)
    role = profil.role if profil else ('PERANGKAT_DESA' if request.user.is_superuser else 'STAF_DESA')

    periode_aktif = PeriodeBLT.objects.filter(status_periode='AKTIF').first()
    total_kk = KartuKeluarga.objects.filter(status_aktif=True).count()

    if periode_aktif:
        total_kuota = KuotaDusun.objects.filter(periode=periode_aktif).aggregate(
            total=Sum('jumlah_kuota')
        )['total'] or 0
        calon_terpilih = CalonPenerima.objects.filter(periode=periode_aktif).count()
        calon_terverifikasi = CalonPenerima.objects.filter(
            periode=periode_aktif, status_verifikasi='TERVERIFIKASI'
        ).count()
        sudah_topsis = PerhitunganTOPSIS.objects.filter(periode=periode_aktif).exists()
    else:
        total_kuota = 0
        calon_terpilih = 0
        calon_terverifikasi = 0
        sudah_topsis = False

    context = {
        'role': role,
        'profil': profil,
        'periode_aktif': periode_aktif,
        'total_kk': total_kk,
        'total_kuota': total_kuota,
        'calon_terpilih': calon_terpilih,
        'calon_terverifikasi': calon_terverifikasi,
        'total_kriteria': Kriteria.objects.filter(status_aktif=True).count(),
        'ahp_konsisten': PerhitunganAHP.objects.filter(status_konsisten=True).exists(),
        'sudah_topsis': sudah_topsis,
    }

    if role == 'PERANGKAT_DESA':
        return render(request, 'spk_blt_dd/dashboard_perangkat.html', context)
    return render(request, 'spk_blt_dd/dashboard_staf.html', context)
