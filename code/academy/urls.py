from django.urls import path
from . import views

urlpatterns = [
    # Halaman Antarmuka E-Learning (UI)
    path('', views.courses_api_view, name='home'),
    path('courses-api/', views.courses_api_view, name='courses_api'),
    path('login/', views.login_view, name='login_page'),
    path('register/', views.register_view, name='register_page'),
    path('my-courses/', views.my_courses_view, name='my_courses_page'),
    path('learn/<int:course_id>/', views.learn_view, name='learn_page'),
    path('learn/<int:course_id>/quiz/<int:content_id>/', views.quiz_view, name='quiz_page'),
    path('certificate/<str:code>/', views.certificate_view, name='certificate_page'),
    path('dashboard/', views.admin_dashboard_view, name='admin_dashboard_page'),
    path('settings/', views.settings_view, name='settings_page'),
    path('pricing/', views.pricing_view, name='pricing_page'),
    path('individu/', views.audience_page_view, {'segment': 'individu'}, name='audience_individu'),
    path('bisnis/', views.audience_page_view, {'segment': 'bisnis'}, name='audience_bisnis'),
    path('universitas/', views.audience_page_view, {'segment': 'universitas'}, name='audience_universitas'),
    path('pemerintah/', views.audience_page_view, {'segment': 'pemerintah'}, name='audience_pemerintah'),
    path('orm-dashboard/', views.dashboard_home, name='dashboard_home'),
    path('analytics/', views.analytics_page, name='analytics_page'),

    # Endpoint Materi 2: Dasar ORM (Katalog & Simulasi CRUD)
    path('api/catalog/', views.orm_Catalog_list, name='orm_catalog_list'),
    path('api/crud-demo/', views.orm_quick_crud_demo, name='orm_quick_crud_demo'),

    # Endpoint Materi 3: Agregasi, Relasi & Optimasi ORM
    path('api/course-stat/', views.course_statistics_api, name='course_stat'),
    path('api/user-stats/', views.user_statistics_api, name='user_stats'),
    path('api/course-detail/<int:course_id>/', views.course_detail_stats_api, name='course_detail_stats'),

    # Endpoint Explorer & Modal Detail (Fitur Tambahan Dosen)
    path('api/explorer/', views.explorer_data_api, name='explorer_data_api'),
    path('api/course-full/<int:course_id>/', views.course_full_modal_api, name='course_full_modal_api'),

    # Endpoint Benchmark N+1 vs Optimized untuk Django Silk
    path('api/courses-unoptimized/', views.benchmark_unoptimized_n_plus_1, name='courses_unoptimized'),
    path('api/courses-optimized/', views.benchmark_optimized_orm, name='courses_optimized'),
]