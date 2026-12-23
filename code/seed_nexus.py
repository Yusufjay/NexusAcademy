import os
import django
import random

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'nexus_lms.settings')
django.setup()

from django.contrib.auth.models import User
from academy.models import Course, CourseMember, CourseContent, Comment

def run_seeder():
    print("Memulai proses Seeding Data NexusAcademy...")

    # 1. Buat Superuser (Admin) untuk login ke /admin/
    if not User.objects.filter(username='admin').exists():
        User.objects.create_superuser('admin', 'admin@nexus.dev', 'admin123')
        print("-> Superuser dibuat (User: admin | Pass: admin123)")

    # ---  OTOMASI GRUP ---
    from django.contrib.auth.models import Group
    Group.objects.get_or_create(name='1. Administrator Utama')
    Group.objects.get_or_create(name='2. Mentor / Pengajar')
    Group.objects.get_or_create(name='3. Student / Peserta')
    print("-> 3 Grup hak akses berhasil di-generate secara otomatis.")
    
    # 2. Buat Data Mentor & Student
    users_data = [
        ('yusuf_dev', 'Yusuf', 'Saputra', 'yusuf@nexus.dev'),
        ('budi_arch', 'Budi', 'Santoso', 'budi@nexus.dev'),
        ('citra_ai', 'Citra', 'Lestari', 'citra@nexus.dev'),
        ('dimas_sec', 'Dimas', 'Pratama', 'dimas@nexus.dev'),
        ('eka_cloud', 'Eka', 'Wijaya', 'eka@nexus.dev'),
        ('fajar_fe', 'Fajar', 'Nugroho', 'fajar@nexus.dev'),
        ('gina_data', 'Gina', 'Permata', 'gina@nexus.dev'),
        ('hendra_ops', 'Hendra', 'Kusuma', 'hendra@nexus.dev'),
    ]
    created_users = []
    for uname, fname, lname, email in users_data:
        u, created = User.objects.get_or_create(
            username=uname,
            defaults={'first_name': fname, 'last_name': lname, 'email': email}
        )
        if created:
            u.set_password('nexus123')
            u.save()
        created_users.append(u)

    # 3. Buat Data Kursus Teknologi
    courses_info = [
        ("Arsitektur Microservices dengan Django & Docker", "Backend Engineering", "adv", 450000, "Membangun layanan backend terdistribusi dan containerization.", created_users[0]),
        ("Full-Stack Next.js & TypeScript Modern", "Frontend Development", "int", 380000, "Pengembangan antarmuka web modern yang cepat dan responsif.", created_users[5]),
        ("Machine Learning & Predictive Modeling", "Data Science & AI", "adv", 550000, "Implementasi algoritma Random Forest dan Deep Learning dengan Python.", created_users[2]),
        ("Fundamental RESTful API & ORM Optimization", "Backend Engineering", "beg", 150000, "Memahami dasar query ORM, indexing, dan pencegahan N+1 Problem.", created_users[0]),
        ("Cyber Security & Network Packet Analysis", "Network & Security", "int", 420000, "Analisis trafik HTTP/HTTPS dan pengamanan infrastruktur server.", created_users[3]),
        ("Cloud Native & Kubernetes Deployment", "DevOps & Cloud", "adv", 600000, "Otomatisasi CI/CD pipeline dan orkestrasi container skala produksi.", created_users[4]),
    ]

    course_objs = []
    for name, cat, lvl, price, desc, teacher in courses_info:
        c, _ = Course.objects.get_or_create(
            name=name,
            defaults={'category': cat, 'level': lvl, 'price': price, 'description': desc, 'teacher': teacher}
        )
        course_objs.append(c)

    # 4. Buat Data Member Kursus (Distribusi Bervariasi agar Statistik Menarik)
    CourseMember.objects.all().delete()
    member_objs = []
    # Kursus 1 sampai 5 memiliki jumlah member berbeda, manusia terakhir sengaja tidak ikut kursus
    active_students = created_users[:-1]
    enrollment_map = [
        (course_objs[0], active_students[:6]),
        (course_objs[1], active_students[:4]),
        (course_objs[2], active_students[:7]),
        (course_objs[3], active_students[:2]),
        (course_objs[4], active_students[:3]),
        (course_objs[5], active_students[:1]),
    ]
    for course, students in enrollment_map:
        for stu in students:
            m = CourseMember.objects.create(course_id=course, user_id=stu, roles='std')
            member_objs.append(m)

    # 5. Bulk Create Konten & Komentar (Implementasi Optimasi Bulk Insert Materi 3)
    CourseContent.objects.all().delete()
    module_catalog = {
        "Arsitektur Microservices dengan Django & Docker": [
            ("Fondasi Microservices & Pemecahan Monolith", "Merancang service boundaries, domain-driven design, dan kontrak API antar layanan."),
            ("Containerisasi Layanan Django dengan Docker & Compose", "Membuat Dockerfile multi-stage, jaringan internal container, dan orchestration lokal."),
            ("Komunikasi Asinkron, Message Broker & API Gateway", "Implementasi event-driven communication, health check, dan skalabilitas layanan."),
        ],
        "Full-Stack Next.js & TypeScript Modern": [
            ("Arsitektur App Router, React Server Components & TypeScript", "Menyusun struktur halaman modern dengan strict typing dan server-side rendering."),
            ("Pengelolaan State, Formulir & Validasi End-to-End", "Membangun interaksi antarmuka reaktif serta validasi skema tipe data."),
            ("Integrasi REST API JWT & Optimasi Performa Produksi", "Autentikasi sisi klien, caching strategis, dan deployment aplikasi full-stack."),
        ],
        "Machine Learning & Predictive Modeling": [
            ("Exploratory Data Analysis & Feature Engineering", "Membersihkan dataset, menangani missing values, dan mengekstrak fitur prediktif."),
            ("Supervised Learning dengan Random Forest & Gradient Boosting", "Melatih model klasifikasi dan regresi serta menyetel hyperparameter."),
            ("Evaluasi Model, Cross-Validation & Deployment Prediksi", "Mengukur metrik akurasi, ROC-AUC, dan menyajikan model sebagai endpoint API."),
        ],
        "Fundamental RESTful API & ORM Optimization": [
            ("Desain Endpoint RESTful & Serialisasi Skema Data", "Membangun endpoint terstandar dengan Django Ninja dan validasi input yang aman."),
            ("QuerySet ORM, Indexing & Profiling dengan Django Silk", "Menganalisis eksekusi SQL query dan merancang indeks database yang efisien."),
            ("Mengatasi N+1 Problem dengan Select & Prefetch Related", "Teknik eager loading dan optimasi agregasi untuk menurunkan latensi server."),
        ],
        "Cyber Security & Network Packet Analysis": [
            ("Anatomi Protokol TCP/IP, HTTP/HTTPS & TLS Handshake", "Memahami lapisan jaringan dan mekanisme enkripsi lalu lintas web."),
            ("Inspeksi Paket Jaringan & Deteksi Anomali Trafik", "Analisis paket untuk mengidentifikasi scanning, spoofing, dan pola serangan."),
            ("Pengamanan Infrastruktur Server & Mitigasi Serangan OWASP", "Penerapan firewall, rate limiting, dan hardening konfigurasi server produksi."),
        ],
        "Cloud Native & Kubernetes Deployment": [
            ("Arsitektur Cluster Kubernetes, Pods, Services & Ingress", "Mengelola workload container secara deklaratif dengan manifest YAML."),
            ("Otomatisasi Pipeline CI/CD & Rolling Deployment", "Membangun alur build, pengujian otomatis, dan rilis tanpa downtime."),
            ("Observabilitas, Auto-Scaling & Manajemen Secret Produksi", "Mengatur Horizontal Pod Autoscaler, logging terpusat, dan keamanan konfigurasi."),
        ],
    }
    content_bulk = []
    for course in course_objs:
        mods = module_catalog.get(course.name, [
            (f"Pengenalan & Konsep Dasar {course.name[:30]}", "Memahami fondasi teori dan arsitektur utama."),
            (f"Implementasi Praktis {course.name[:30]}", "Studi kasus penerapan kode dan best practices."),
            (f"Evaluasi, Optimasi & Studi Kasus Produksi", "Pengujian menyeluruh serta kesiapan sistem di produksi."),
        ])
        for i, (mod_title, mod_desc) in enumerate(mods, start=1):
            content_bulk.append(CourseContent(
                name=mod_title,
                description=mod_desc,
                video_url=f"https://nexus.dev/watch/{course.id}/mod-{i}",
                course_id=course
            ))
    CourseContent.objects.bulk_create(content_bulk)

    all_contents = list(CourseContent.objects.all())
    comment_bulk = []
    sample_comments = [
        "Penjelasan tentang optimasi query sangat mudah dipahami!",
        "Apakah konfigurasi Docker ini bisa dijalankan di server Linux produksi?",
        "Contoh studi kasus ORM-nya sangat relevan dengan proyek nyata.",
        "Terima kasih mentor, performa API saya meningkat drastis setelah pakai select_related.",
    ]
    for _ in range(35):
        comment_bulk.append(Comment(
            content_id=random.choice(all_contents),
            member_id=random.choice(member_objs),
            comment=random.choice(sample_comments)
        ))
    Comment.objects.bulk_create(comment_bulk)

    from django.core.management import call_command
    call_command('seed_quiz_and_plans')

    print("Seeding Selesai! Data Kursus, Member, Modul, Kuis, Paket Langganan, dan Diskusi berhasil dibuat.")

if __name__ == '__main__':
    run_seeder()