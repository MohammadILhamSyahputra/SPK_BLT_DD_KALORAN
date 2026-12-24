from functools import wraps
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect


def get_user_role(user):
    """Ambil role pengguna dari ProfilPengguna."""
    profil = getattr(user, 'profil', None)
    if profil:
        return profil.role
    return 'PERANGKAT_DESA' if user.is_superuser else 'STAF_DESA'


def role_required(*allowed_roles):
    """Batasi akses view hanya untuk role yang diizinkan."""
    def decorator(view_func):
        @login_required(login_url='login')
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            role = get_user_role(request.user)
            if role not in allowed_roles:
                messages.error(request, 'Anda tidak memiliki hak akses untuk halaman tersebut.')
                return redirect('dashboard')
            return view_func(request, *args, **kwargs)
        return _wrapped
    return decorator

