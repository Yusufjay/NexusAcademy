import time
from django.shortcuts import render, get_object_or_404
from django.http import JsonResponse
from django.db.models import Count, Min, Max, Avg
from django.contrib.auth.models import User
from .models import Course, CourseMember, CourseContent, Comment

# PENGENALAN DJANGO & DASHBOARD UTAMA 


def dashboard_home(request):
    """Menampilkan Dashboard Utama NexusAcademy"""
    return render(request, "academy/dashboard.html")

def analytics_page(request):
    """Menampilkan Halaman Visualisasi Analitik & Benchmark ORM"""
    return render(request, "academy/analytics.html")



#  DASAR ORM - OPERASI CRUD & FILTER 


def orm_Catalog_list(request):
    """Select & Filter: Menampilkan daftar kursus dengan filter pencarian & kategori"""
    keyword = request.GET.get('q', '')
    category = request.GET.get('category', '')
    
    courses = Course.objects.select_related('teacher').annotate(
        total_members=Count('coursemember', distinct=True),
        total_contents=Count('coursecontent', distinct=True)
    )
    if keyword:
        courses = courses.filter(name__icontains=keyword)
    if category:
        courses = courses.filter(category__iexact=category)

    data = [{
        'id': c.id,
        'name': c.name,
        'category': c.category,
        'level': c.get_level_display(),
        'price': c.price,
        'mentor': f"{c.teacher.first_name} {c.teacher.last_name}".strip() or c.teacher.username,
        'mentor_email': c.teacher.email,
        'total_members': c.total_members,
        'total_contents': c.total_contents,
    } for c in courses]
    
    return JsonResponse({'status': 'success', 'count': len(data), 'results': data})

def orm_quick_crud_demo(request):
    """Demonstrasi Dasar ORM Dinamis: Insert, Update, dan Delete"""
    action = request.GET.get('action', 'status')
    teacher = User.objects.first()

    if action == 'create':
        # Menerima nama kursus dari input user
        course_name = request.GET.get('name', 'Kursus Demo Baru')
        new_course = Course.objects.create(
            name=course_name,
            category="Demo Category",
            level="beg",
            price=100000,
            description="Kursus dibuat secara dinamis melalui ORM Simulator.",
            teacher=teacher
        )
        return JsonResponse({'message': f'✅ [CREATE] Kursus "{new_course.name}" (ID: {new_course.id}) berhasil dibuat!'})

    elif action == 'update':
        # Menerima ID kursus dan nominal harga dari user
        course_id = request.GET.get('id')
        add_price = request.GET.get('price', 0)
        
        course = Course.objects.filter(id=course_id).first()
        if course:
            old_price = course.price
            course.price = old_price + int(add_price)
            course.save()
            return JsonResponse({'message': f'✅ [UPDATE] Harga kursus (ID: {course.id}) naik menjadi Rp {course.price}!'})
        return JsonResponse({'message': f'❌ [ERROR] Kursus dengan ID {course_id} tidak ditemukan!'})

    elif action == 'delete':
        # Menerima ID kursus yang akan dihapus
        course_id = request.GET.get('id')
        course = Course.objects.filter(id=course_id).first()
        if course:
            name = course.name
            course.delete()
            return JsonResponse({'message': f'✅ [DELETE] Kursus "{name}" berhasil dihapus dari database.'})
        return JsonResponse({'message': f'❌ [ERROR] Kursus dengan ID {course_id} tidak ditemukan!'})

    return JsonResponse({'message': 'Aksi tidak valid'})


# BAGIAN 3: PROFILING & OPTIMASI ORM 


def course_statistics_api(request):
    """Statistik Komprehensif Kursus (Agregasi & Annotate)"""
    courses = Course.objects.all()
    stats = courses.aggregate(
        max_price=Max('price'),
        min_price=Min('price'),
        avg_price=Avg('price')
    )

    cheapest = list(Course.objects.filter(price=stats['min_price']).values('id', 'name', 'category', 'price'))
    expensive = list(Course.objects.filter(price=stats['max_price']).values('id', 'name', 'category', 'price'))

    popular_qs = (
        Course.objects
        .annotate(member_count=Count('coursemember'))
        .order_by('-member_count')[:5]
    )
    unpopular_qs = (
        Course.objects
        .annotate(member_count=Count('coursemember'))
        .order_by('member_count')[:5]
    )

    popular = [{'id': c.id, 'name': c.name, 'category': c.category, 'price': c.price, 'member_count': c.member_count} for c in popular_qs]
    unpopular = [{'id': c.id, 'name': c.name, 'category': c.category, 'price': c.price, 'member_count': c.member_count} for c in unpopular_qs]

    return JsonResponse({
        'course_count': courses.count(),
        'total_comments': Comment.objects.count(),
        'total_modules': CourseContent.objects.count(),
        'stats': stats,
        'cheapest': cheapest,
        'expensive': expensive,
        'popular': popular,
        'unpopular': unpopular,
    })

def user_statistics_api(request):
    """Statistik Komprehensif Pengguna & Partisipasi Kelas"""
    non_admin_users = User.objects.filter(is_staff=False, is_superuser=False)
    users_with_courses = User.objects.filter(course__isnull=False).distinct()
    users_without_courses = non_admin_users.exclude(
        id__in=users_with_courses.values_list('id', flat=True)
    )

    avg_courses_per_user = (
        CourseMember.objects.values('user_id')
        .annotate(total=Count('course_id'))
        .aggregate(avg_courses=Avg('total'))['avg_courses'] or 0
    )

    top_user = (
        CourseMember.objects.values('user_id')
        .annotate(total=Count('course_id'))
        .order_by('-total')
        .first()
    )

    top_user_data = {}
    if top_user:
        u = User.objects.get(id=top_user['user_id'])
        top_user_data = {
            "id": u.id,
            "username": u.username,
            "fullname": f"{u.first_name} {u.last_name}".strip(),
            "email": u.email,
            "total_courses": top_user['total']
        }

    users_no_courses = non_admin_users.exclude(
        id__in=CourseMember.objects.values_list('user_id', flat=True)
    )

    return JsonResponse({
        "total_non_admin_users": non_admin_users.count(),
        "total_mentors_creating_courses": users_with_courses.count(),
        "total_users_not_creating_courses": users_without_courses.count(),
        "average_courses_joined_per_user": round(avg_courses_per_user, 2),
        "top_active_student": top_user_data,
        "un enrolled_users": list(users_no_courses.values('id', 'username', 'email')),
    })

def course_detail_stats_api(request, course_id):
    """Detail Statistik Spesifik per Kursus (Sesuai Materi 7 Halaman 2)"""
    course = get_object_or_404(
        Course.objects.select_related('teacher').annotate(
            member_count=Count('coursemember', distinct=True),
            content_count=Count('coursecontent', distinct=True),
            comment_count=Count('coursecontent__comment', distinct=True)
        ),
        pk=course_id
    )

    top_contents = (
        CourseContent.objects.filter(course_id=course.id)
        .annotate(count_comment=Count('comment'))
        .order_by('-count_comment')[:3]
    )

    return JsonResponse({
        'id': course.id,
        'name': course.name,
        'category': course.category,
        'description': course.description,
        'price': course.price,
        'member_count': course.member_count,
        'content_count': course.content_count,
        'teacher': {
            'username': course.teacher.username,
            'fullname': f"{course.teacher.first_name} {course.teacher.last_name}".strip(),
            'email': course.teacher.email,
        },
        'comment_stat': {
            'total_comments': course.comment_count,
            'most_commented_modules': [
                {'name': item.name, 'comment_count': item.count_comment}
                for item in top_contents
            ]
        }
    })


# =========================================================
# BAGIAN 4: BENCHMARK N+1 PROBLEM VS OPTIMIZED ORM
# =========================================================

def benchmark_unoptimized_n_plus_1(request):
    """
    CONTOH BURUK (N+1 Problem):
    Mengambil data Course, Teacher, dan Content tanpa select_related / prefetch_related.
    Akan memicu belasan query berulang di Django Silk.
    """
    start_time = time.perf_counter()
    courses = Course.objects.all()  # Query 1
    payload = []
    for c in courses:
        # Memicu query tambahan tiap iterasi untuk teacher dan coursecontent_set!
        modules = [m.name for m in c.coursecontent_set.all()]
        payload.append({
            'course': c.name,
            'mentor': c.teacher.username,
            'modules': modules
        })
    elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
    return JsonResponse({
        'mode': 'UNOPTIMIZED (N+1 Problem)',
        'execution_time_ms': elapsed_ms,
        'note': 'Cek di /silk/ — Endpoint ini mengeksekusi banyak query berulang!',
        'data': payload
    })

def benchmark_optimized_orm(request):
    """
    CONTOH TEROPTIMASI (Select Related & Prefetch Related):
    Mengambil seluruh relasi hanya dalam 2 Query Database!
    """
    start_time = time.perf_counter()
    courses = Course.objects.select_related('teacher').prefetch_related('coursecontent_set').all()
    payload = []
    for c in courses:
        modules = [m.name for m in c.coursecontent_set.all()]
        payload.append({
            'course': c.name,
            'mentor': c.teacher.username,
            'modules': modules
        })
    elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
    return JsonResponse({
        'mode': 'OPTIMIZED (select_related + prefetch_related)',
        'execution_time_ms': elapsed_ms,
        'note': 'Cek di /silk/ — Endpoint ini hanya mengeksekusi tepat 2 query SQL!',
        'data': payload
    })
# =========================================================
# BAGIAN 5: ENDPOINT EXPLORER INTERAKTIF (TAMBAHAN DOSEN)
# =========================================================

def explorer_data_api(request):
    """Mengambil daftar Users, Modules, dan Comments untuk ditampilkan di tabel Dashboard"""
    tab = request.GET.get('tab', 'users')
    q = request.GET.get('q', '')

    if tab == 'users':
        users = User.objects.annotate(
            joined_courses=Count('coursemember', distinct=True),
            taught_courses=Count('course', distinct=True)
        )
        if q:
            users = users.filter(username__icontains=q)
        data = [{
            'id': u.id,
            'username': u.username,
            'fullname': f"{u.first_name} {u.last_name}".strip() or u.username,
            'email': u.email or 'user@nexus.dev',
            'role': 'Superadmin' if u.is_superuser else ('Mentor / Teacher' if u.taught_courses > 0 else 'Student'),
            'joined_courses': u.joined_courses,
            'taught_courses': u.taught_courses,
        } for u in users]
        return JsonResponse({'tab': 'users', 'results': data})

    elif tab == 'modules':
        modules = CourseContent.objects.select_related('course_id', 'course_id__teacher').annotate(
            comment_count=Count('comment')
        )
        if q:
            modules = modules.filter(name__icontains=q)
        data = [{
            'id': m.id,
            'name': m.name,
            'description': m.description,
            'course_id': m.course_id.id,
            'course_name': m.course_id.name,
            'mentor': m.course_id.teacher.username,
            'video_url': m.video_url or '-',
            'comment_count': m.comment_count
        } for m in modules]
        return JsonResponse({'tab': 'modules', 'results': data})

    elif tab == 'comments':
        comments = Comment.objects.select_related(
            'content_id', 'content_id__course_id', 'member_id__user_id'
        ).order_by('-created_at')
        if q:
            comments = comments.filter(comment__icontains=q)
        data = [{
            'id': c.id,
            'user': c.member_id.user_id.username,
            'email': c.member_id.user_id.email,
            'comment': c.comment,
            'module_name': c.content_id.name,
            'course_id': c.content_id.course_id.id,
            'course_name': c.content_id.course_id.name,
            'created_at': c.created_at.strftime("%d %b %Y, %H:%M")
        } for c in comments]
        return JsonResponse({'tab': 'comments', 'results': data})

    return JsonResponse({'results': []})


def course_full_modal_api(request, course_id):
    """Mengambil seluruh isi detail Course (Modul, Member, Komentar) saat baris Course diklik"""
    course = get_object_or_404(
        Course.objects.select_related('teacher').annotate(
            member_count=Count('coursemember', distinct=True),
            content_count=Count('coursecontent', distinct=True),
            comment_count=Count('coursecontent__comment', distinct=True)
        ),
        pk=course_id
    )

    modules = [{
        'id': m.id,
        'name': m.name,
        'description': m.description,
        'video_url': m.video_url,
        'comment_count': m.comment_set.count()
    } for m in course.coursecontent_set.all()]

    members = [{
        'id': cm.user_id.id,
        'username': cm.user_id.username,
        'fullname': f"{cm.user_id.first_name} {cm.user_id.last_name}".strip() or cm.user_id.username,
        'email': cm.user_id.email,
        'role': cm.get_roles_display()
    } for cm in course.coursemember_set.select_related('user_id').all()]

    comments = [{
        'id': c.id,
        'user': c.member_id.user_id.username,
        'module': c.content_id.name,
        'comment': c.comment,
        'date': c.created_at.strftime("%d %b %Y")
    } for c in Comment.objects.filter(content_id__course_id=course).select_related('member_id__user_id', 'content_id').order_by('-created_at')[:10]]

    return JsonResponse({
        'id': course.id,
        'name': course.name,
        'category': course.category,
        'level': course.get_level_display(),
        'description': course.description,
        'price': course.price,
        'member_count': course.member_count,
        'content_count': course.content_count,
        'comment_count': course.comment_count,
        'teacher': {
            'username': course.teacher.username,
            'fullname': f"{course.teacher.first_name} {course.teacher.last_name}".strip() or course.teacher.username,
            'email': course.teacher.email,
        },
        'modules': modules,
        'members': members,
        'comments': comments
    })
def courses_api_view(request):
    return render(request, 'academy/courses_api.html')


def login_view(request):
    return render(request, 'academy/login.html')


def register_view(request):
    return render(request, 'academy/register.html')


def my_courses_view(request):
    return render(request, 'academy/my_courses.html')


def learn_view(request, course_id):
    return render(request, 'academy/learn.html', {'course_id': course_id})


def quiz_view(request, course_id, content_id):
    return render(request, 'academy/quiz.html', {'course_id': course_id, 'content_id': content_id})


def certificate_view(request, code):
    return render(request, 'academy/certificate.html', {'certificate_code': code})


def admin_dashboard_view(request):
    return render(request, 'academy/admin_dashboard.html')


def settings_view(request):
    return render(request, 'academy/settings.html')


def pricing_view(request):
    return render(request, 'academy/pricing.html')


AUDIENCE_PAGES = {
    'individu': {
        'title': 'Untuk Individu',
        'short_label': 'Individu',
        'badge': 'NexusAcademy untuk Individu',
        'hero_bg': 'bg-gradient-to-br from-[#0F2A56] via-[#133A78] to-[#0056D2]',
        'headline': 'Bangun Karier Teknologi Impian Anda Sesuai Kecepatan Sendiri',
        'subheadline': 'Pelajari keterampilan yang paling dibutuhkan industri melalui modul video, studi kasus nyata, kalender target belajar, dan sertifikat resmi terverifikasi.',
        'cta_primary_label': 'Daftar Gratis Sekarang',
        'cta_primary_href': '/register/',
        'cta_secondary_label': 'Jelajahi Katalog Kursus',
        'cta_secondary_href': '/courses-api/#katalog-kursus',
        'metrics_title': 'Dampak bagi Pembelajar',
        'metrics': [
            {'value': '94%', 'label': 'Lulusan melaporkan peningkatan kepercayaan diri teknis'},
            {'value': '24/7', 'label': 'Akses fleksibel semua modul video & lampiran'},
            {'value': '100%', 'label': 'Sertifikat otomatis dengan kode verifikasi publik'},
            {'value': '4.9/5', 'label': 'Rata-rata kepuasan peserta NexusAcademy'},
        ],
        'features_badge': 'Keunggulan Personal',
        'features_title': 'Semua yang Anda Butuhkan untuk Bertumbuh',
        'features_subtitle': 'Dirancang untuk mahasiswa, fresh graduate, dan profesional yang ingin meningkatkan kompetensi secara terstruktur.',
        'features': [
            {'title': 'Jalur Belajar Terarah', 'desc': 'Setiap kursus disusun berurutan dari dasar hingga arsitektur produksi agar mudah diikuti.'},
            {'title': 'Kalender & Target Harian', 'desc': 'Pantau konsistensi belajar 4 minggu terakhir langsung dari halaman Pembelajaran Saya.'},
            {'title': 'Sertifikat Siap LinkedIn', 'desc': 'Bagikan sertifikat kursus maupun sertifikat spesialisasi langsung ke profil LinkedIn Anda.'},
        ],
        'quote_text': 'NexusAcademy membuat proses belajar mandiri saya jauh lebih disiplin dan terukur. Sertifikat spesialisasinya membantu saya lolos wawancara sebagai Backend Engineer.',
        'quote_author': 'Dimas Saputra, S.Kom.',
        'quote_role': 'Backend Engineer • Alumni NexusAcademy',
    },
    'universitas': {
        'title': 'Untuk Universitas',
        'short_label': 'Universitas',
        'badge': 'NexusAcademy untuk Kampus & Perguruan Tinggi',
        'hero_bg': 'bg-gradient-to-br from-[#102A43] via-[#1D3E78] to-[#2563EB]',
        'headline': 'Siapkan Mahasiswa Anda Menghadapi Standar Industri Global',
        'subheadline': 'Integrasikan kurikulum teknologi modern, praktikum terstruktur, dan sertifikasi profesional langsung ke dalam ekosistem akademik universitas.',
        'cta_primary_label': 'Mulai Program Kampus',
        'cta_primary_href': '/register/',
        'cta_secondary_label': 'Lihat Kurikulum',
        'cta_secondary_href': '/courses-api/#katalog-kursus',
        'metrics_title': 'Ekosistem Kampus',
        'metrics': [
            {'value': '350+', 'label': 'Fakultas & mitra akademik terhubung'},
            {'value': '18K+', 'label': 'Mahasiswa aktif menyelesaikan modul'},
            {'value': '6 Jalur', 'label': 'Spesialisasi inti teknologi & data'},
            {'value': 'Real-time', 'label': 'Pelacakan progres & diskusi akademik'},
        ],
        'features_badge': 'Solusi Pendidikan Tinggi',
        'features_title': 'Dukung Dosen dan Mahasiswa dalam Satu Platform',
        'features_subtitle': 'Selaraskan capaian pembelajaran mata kuliah dengan kebutuhan rekayasa perangkat lunak, AI, dan cloud masa kini.',
        'features': [
            {'title': 'Integrasi Mata Kuliah', 'desc': 'Lengkapi perkuliahan dengan video, lampiran modul (.docx/.pdf), dan ruang diskusi terfokus.'},
            {'title': 'Kredensial Spesialisasi', 'desc': 'Mahasiswa memperoleh sertifikat spesialisasi resmi setelah menyelesaikan seluruh kursus.'},
            {'title': 'Monitoring Transparan', 'desc': 'Dashboard admin membantu memantau jumlah peserta terdaftar dan tingkat kelulusan secara akurat.'},
        ],
        'quote_text': 'Mahasiswa kami menunjukkan peningkatan signifikan pada pemahaman arsitektur microservices dan optimasi ORM setelah menggunakan kurikulum NexusAcademy.',
        'quote_author': 'Dr. Ratna Wijaya, M.Kom.',
        'quote_role': 'Dosen Ilmu Komputer & Peneliti Sistem Terdistribusi',
    },
    'bisnis': {
        'title': 'Untuk Bisnis',
        'short_label': 'Bisnis',
        'badge': 'NexusAcademy untuk Perusahaan & Tim',
        'hero_bg': 'bg-gradient-to-br from-[#0B1F3A] via-[#0F3D5E] to-[#0284C7]',
        'headline': 'Tingkatkan Kompetensi Tim Teknologi untuk Mempercepat Inovasi',
        'subheadline': 'Bekali tim engineering, data, dan keamanan siber perusahaan Anda dengan pelatihan berbasis peran yang langsung dapat diterapkan di produksi.',
        'cta_primary_label': 'Daftarkan Tim Anda',
        'cta_primary_href': '/register/',
        'cta_secondary_label': 'Jelajahi Jalur Pelatihan',
        'cta_secondary_href': '/courses-api/#katalog-kursus',
        'metrics_title': 'Kinerja Pelatihan Tim',
        'metrics': [
            {'value': '3.2x', 'label': 'Lebih cepat onboarding engineer baru'},
            {'value': '89%', 'label': 'Tingkat penyelesaian modul karyawan'},
            {'value': 'Zero', 'label': 'Biaya setup infrastruktur pelatihan'},
            {'value': 'Audit Ready', 'label': 'Verifikasi sertifikat tim secara online'},
        ],
        'features_badge': 'Pelatihan Korporat Modern',
        'features_title': 'Upskilling Terukur untuk Organisasi Anda',
        'features_subtitle': 'Tutup kesenjangan keterampilan teknis dengan kurikulum yang selalu relevan terhadap kebutuhan bisnis digital.',
        'features': [
            {'title': 'Jalur Berbasis Peran', 'desc': 'Fokus pada keahlian Backend, Frontend, Data Science, Cyber Security, hingga Kubernetes.'},
            {'title': 'Efisiensi Waktu Belajar', 'desc': 'Format modular memungkinkan karyawan belajar di sela jadwal kerja tanpa mengganggu sprint.'},
            {'title': 'Analitik & Verifikasi', 'desc': 'Pantau statistik pendaftaran dan kelulusan tim melalui dashboard administrator terpusat.'},
        ],
        'quote_text': 'Kami menggunakan NexusAcademy untuk menyamakan standar arsitektur API dan keamanan jaringan di seluruh squad engineering kami.',
        'quote_author': 'Ir. Aditya Pratama, S.T., M.Eng.',
        'quote_role': 'Principal Cloud Architect',
    },
    'pemerintah': {
        'title': 'Untuk Pemerintah',
        'short_label': 'Pemerintah',
        'badge': 'NexusAcademy untuk Sektor Publik',
        'hero_bg': 'bg-gradient-to-br from-[#0F172A] via-[#1E3A5F] to-[#0056D2]',
        'headline': 'Percepat Transformasi Digital Aparatur dan Talenta Nasional',
        'subheadline': 'Program pengembangan kapasitas digital yang transparan, terukur, dan mudah diaudit untuk kementerian, dinas daerah, dan lembaga publik.',
        'cta_primary_label': 'Ajukan Program Publik',
        'cta_primary_href': '/register/',
        'cta_secondary_label': 'Tinjau Katalog',
        'cta_secondary_href': '/courses-api/#katalog-kursus',
        'metrics_title': 'Akuntabilitas Program',
        'metrics': [
            {'value': '100%', 'label': 'Sertifikat memiliki URL verifikasi unik'},
            {'value': 'Skalabel', 'label': 'Siap mendukung ribuan peserta ASN'},
            {'value': 'Multi-Role', 'label': 'Kontrol akses admin & peserta jelas'},
            {'value': 'Bilingual', 'label': 'Dukungan Bahasa Indonesia & English'},
        ],
        'features_badge': 'Transformasi Digital Publik',
        'features_title': 'Transparansi dan Standar Tinggi untuk Sektor Publik',
        'features_subtitle': 'Dukung program literasi data, keamanan informasi, dan tata kelola sistem elektronik pemerintahan.',
        'features': [
            {'title': 'Upskilling Keamanan & Data', 'desc': 'Bangun kesadaran keamanan siber dan kemampuan analisis data di lingkungan instansi.'},
            {'title': 'Pelacakan Terverifikasi', 'desc': 'Setiap capaian peserta dapat diverifikasi keasliannya oleh unit kepegawaian kapan saja.'},
            {'title': 'Akses Mudah & Responsif', 'desc': 'Dapat diakses dari perangkat desktop maupun mobile dengan tampilan ramah pengguna.'},
        ],
        'quote_text': 'Transparansi pelaporan dan sertifikat yang dapat diverifikasi publik menjadikan platform seperti NexusAcademy sangat ideal untuk program talenta digital.',
        'quote_author': 'Nadia Hartono, M.Sc.',
        'quote_role': 'Lead Data Scientist & Advisor Transformasi Digital',
    },
}


def audience_page_view(request, segment):
    page = AUDIENCE_PAGES.get(segment, AUDIENCE_PAGES['individu'])
    courses = Course.objects.all().order_by('id')[:3]
    return render(request, 'academy/audience.html', {
        'segment_key': segment,
        'page': page,
        'courses': courses,
    })