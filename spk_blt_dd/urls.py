from django.urls import path
from . import views, views_fitur1, views_fitur2

urlpatterns = [
    path('', views.login_view, name='login'),
    path('login/', views.login_view, name='login_alt'),
    path('logout/', views.logout_view, name='logout'),
    path('dashboard/', views.dashboard_view, name='dashboard'),

    # Fitur 1: Data Kepala Keluarga & Impor Excel/SIAK
    path('kepala-keluarga/', views_fitur1.kepala_keluarga_list, name='kepala_keluarga_list'),
    path('kepala-keluarga/tambah/', views_fitur1.kepala_keluarga_create, name='kepala_keluarga_create'),
    path('kepala-keluarga/<int:pk>/ubah/', views_fitur1.kepala_keluarga_update, name='kepala_keluarga_update'),
    path('kepala-keluarga/<int:pk>/hapus/', views_fitur1.kepala_keluarga_delete, name='kepala_keluarga_delete'),
    path('kepala-keluarga/impor/', views_fitur1.kepala_keluarga_import, name='kepala_keluarga_import'),
    path('kepala-keluarga/template-excel/', views_fitur1.kepala_keluarga_template_excel, name='kepala_keluarga_template_excel'),
    path('kepala-keluarga/ekspor-excel/', views_fitur1.kepala_keluarga_export_excel, name='kepala_keluarga_export_excel'),

    # Fitur 1: Periode BLT-DD & Kuota Dusun
    path('periode-kuota/', views_fitur1.periode_kuota_view, name='periode_kuota'),
    path('periode-kuota/periode/tambah/', views_fitur1.periode_create, name='periode_create'),
    path('periode-kuota/periode/<int:pk>/ubah/', views_fitur1.periode_update, name='periode_update'),
    path('periode-kuota/periode/<int:pk>/tutup/', views_fitur1.periode_close, name='periode_close'),
    path('periode-kuota/kuota/tambah/', views_fitur1.kuota_dusun_create, name='kuota_dusun_create'),
    path('periode-kuota/kuota/<int:pk>/ubah/', views_fitur1.kuota_dusun_update, name='kuota_dusun_update'),
    path('periode-kuota/kuota/<int:pk>/hapus/', views_fitur1.kuota_dusun_delete, name='kuota_dusun_delete'),

    # Fitur 2: Kriteria & Sub Kriteria (Perangkat Desa)
    path('kriteria/', views_fitur2.kriteria_list, name='kriteria_list'),
    path('kriteria/tambah/', views_fitur2.kriteria_create, name='kriteria_create'),
    path('kriteria/<int:pk>/ubah/', views_fitur2.kriteria_update, name='kriteria_update'),
    path('kriteria/<int:pk>/hapus/', views_fitur2.kriteria_delete, name='kriteria_delete'),
    path('sub-kriteria/tambah/', views_fitur2.sub_kriteria_create, name='sub_kriteria_create'),
    path('sub-kriteria/<int:pk>/ubah/', views_fitur2.sub_kriteria_update, name='sub_kriteria_update'),
    path('sub-kriteria/<int:pk>/hapus/', views_fitur2.sub_kriteria_delete, name='sub_kriteria_delete'),
]
