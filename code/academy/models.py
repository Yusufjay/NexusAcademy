import uuid
from django.db import models
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError


def generate_certificate_code():
    return str(uuid.uuid4())

ROLE_CHOICES = [
    ('std', "Student"),
    ('ast', "Assistant")
]

LEVEL_CHOICES = [
    ('beg', "Beginner"),
    ('int', "Intermediate"),
    ('adv', "Advanced")
]

class Course(models.Model):
    name = models.CharField("Nama Kelas", max_length=255)
    category = models.CharField("Kategori Teknologi", max_length=100, default="Software Engineering")
    level = models.CharField("Tingkat Kesulitan", max_length=3, choices=LEVEL_CHOICES, default='int')
    description = models.TextField("Deskripsi Kurikulum")
    price = models.IntegerField("Harga (Rp)", default=150000)
    image = models.ImageField("Thumbnail", upload_to="course", blank=True, null=True)
    teacher = models.ForeignKey(User, verbose_name="Mentor", on_delete=models.RESTRICT)
    max_students = models.IntegerField("Kuota Maksimal", default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Program Kursus"
        verbose_name_plural = "Daftar Program Kursus"

    def __str__(self):
        return f"{self.name}:{self.price}"

class CourseMember(models.Model):
    course_id = models.ForeignKey(Course, verbose_name="Kursus", on_delete=models.RESTRICT)
    user_id = models.ForeignKey(User, verbose_name="Peserta", on_delete=models.RESTRICT)
    roles = models.CharField("Peran", max_length=3, choices=ROLE_CHOICES, default='std')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Peserta Kursus"
        verbose_name_plural = "Data Peserta Kursus"

    def __str__(self):
        return f"{self.user_id.username} -> {self.course_id.name}"

class CourseContent(models.Model):
    name = models.CharField("Judul Modul", max_length=200)
    description = models.TextField("Ringkasan Materi", default='-')
    video_url = models.CharField("Tautan Video", max_length=200, null=True, blank=True)
    file_attachment = models.FileField("Lampiran Modul", null=True, blank=True)
    course_id = models.ForeignKey(Course, verbose_name="Kursus", on_delete=models.RESTRICT)
    parent_id = models.ForeignKey("self", verbose_name="Induk Modul", on_delete=models.RESTRICT, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Konten Modul"
        verbose_name_plural = "Daftar Konten Modul"

    def __str__(self):
        return f"[{self.course_id}] {self.name}"

class Comment(models.Model):
    content_id = models.ForeignKey(CourseContent, verbose_name="Konten", on_delete=models.CASCADE)
    member_id = models.ForeignKey(CourseMember, verbose_name="Pengirim", on_delete=models.CASCADE)
    comment = models.TextField("Isi Diskusi")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Diskusi & Komentar"
        verbose_name_plural = "Data Diskusi & Komentar"

    def __str__(self):
        return f"{self.member_id.user_id.username}: {self.comment[:30]}"

class Enrollment(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="enrollments")
    student = models.ForeignKey(User, on_delete=models.CASCADE, related_name="enrollments")
    status = models.CharField(max_length=20, default="pending")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('course', 'student')

    def save(self, *args, **kwargs):
        if not self.pk and self.course.max_students > 0:
            current_count = Enrollment.objects.filter(course=self.course).count()
            if current_count >= self.course.max_students:
                raise ValidationError("Course is full")
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.student.username} - {self.course.name} ({self.status})"


class LessonProgress(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="lesson_progress")
    content = models.ForeignKey(CourseContent, on_delete=models.CASCADE, related_name="progress_records")
    is_completed = models.BooleanField(default=False)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ('user', 'content')
        verbose_name = "Progress Modul"
        verbose_name_plural = "Data Progress Modul"

    def __str__(self):
        status = "Selesai" if self.is_completed else "Belum"
        return f"{self.user.username} - {self.content.name} ({status})"


class Certificate(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="certificates")
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="certificates")
    certificate_code = models.CharField(max_length=64, unique=True, default=generate_certificate_code)
    average_score = models.FloatField(default=0.0)
    issued_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'course')
        verbose_name = "Sertifikat"
        verbose_name_plural = "Daftar Sertifikat"

    def __str__(self):
        return f"{self.user.username} - {self.course.name} ({self.certificate_code})"


class SavedCourse(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="saved_courses")
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="saved_by")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'course')
        verbose_name = "Kursus Tersimpan"
        verbose_name_plural = "Daftar Kursus Tersimpan"

    def __str__(self):
        return f"{self.user.username} saved {self.course.name}"


class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    timezone = models.CharField(max_length=64, default="Asia/Jakarta")
    language = models.CharField(max_length=16, default="id")
    theme = models.CharField(max_length=16, default="light")
    sound_effects = models.BooleanField(default=True)
    recovery_email = models.EmailField(blank=True, default="")
    two_factor_enabled = models.BooleanField(default=False)
    avatar_data = models.TextField(blank=True, default="")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Profil Pengguna"
        verbose_name_plural = "Data Profil Pengguna"

    def __str__(self):
        return f"Profile({self.user.username})"


class SpecializationCertificate(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="specialization_certificates")
    title = models.CharField(max_length=255)
    category = models.CharField(max_length=100, default="Technology")
    completed_courses_json = models.TextField(default="[]")
    certificate_code = models.CharField(max_length=64, unique=True, default=generate_certificate_code)
    issued_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'title')
        verbose_name = "Sertifikat Spesialisasi"
        verbose_name_plural = "Daftar Sertifikat Spesialisasi"

    def __str__(self):
        return f"{self.user.username} - {self.title} ({self.certificate_code})"


QUIZ_OPTION_CHOICES = [
    ('A', 'A'),
    ('B', 'B'),
    ('C', 'C'),
    ('D', 'D'),
    ('E', 'E'),
]


class QuizQuestion(models.Model):
    content = models.ForeignKey(CourseContent, on_delete=models.CASCADE, related_name="questions")
    question_text = models.TextField()
    option_a = models.CharField(max_length=255)
    option_b = models.CharField(max_length=255)
    option_c = models.CharField(max_length=255)
    option_d = models.CharField(max_length=255, blank=True, null=True)
    option_e = models.CharField(max_length=255, blank=True, null=True)
    correct_option = models.CharField(max_length=1, choices=QUIZ_OPTION_CHOICES)

    class Meta:
        verbose_name = "Soal Kuis"
        verbose_name_plural = "Bank Soal Kuis"

    def __str__(self):
        return f"[{self.content.name}] {self.question_text[:40]}"


class QuizSubmission(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="quiz_submissions")
    content = models.ForeignKey(CourseContent, on_delete=models.CASCADE, related_name="quiz_submissions")
    score = models.FloatField(default=0.0)
    passed = models.BooleanField(default=False)
    submitted_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('user', 'content')
        verbose_name = "Hasil Kuis"
        verbose_name_plural = "Data Hasil Kuis"

    def __str__(self):
        return f"{self.user.username} - {self.content.name}: {self.score}"


SUBSCRIPTION_TIER_CHOICES = [
    ('individu', 'Individu'),
    ('universitas', 'Universitas'),
    ('bisnis', 'Bisnis'),
    ('pemerintah', 'Pemerintah'),
]

DURATION_CHOICES = [
    (1, '1 Bulan'),
    (3, '3 Bulan'),
    (6, '6 Bulan'),
    (12, '1 Tahun'),
]


class SubscriptionPlan(models.Model):
    tier = models.CharField(max_length=20, choices=SUBSCRIPTION_TIER_CHOICES)
    duration_months = models.IntegerField(choices=DURATION_CHOICES)
    price = models.IntegerField()
    features = models.TextField()

    class Meta:
        unique_together = ('tier', 'duration_months')
        ordering = ['price']
        verbose_name = "Paket Berlangganan"
        verbose_name_plural = "Daftar Paket Berlangganan"

    def __str__(self):
        return f"{self.get_tier_display()} - {self.get_duration_months_display()} (Rp {self.price:,})"


class UserSubscription(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="subscriptions")
    plan = models.ForeignKey(SubscriptionPlan, on_delete=models.CASCADE, related_name="subscribers")
    start_date = models.DateTimeField()
    end_date = models.DateTimeField()
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['-end_date']
        verbose_name = "Langganan Pengguna"
        verbose_name_plural = "Data Langganan Pengguna"

    def __str__(self):
        return f"{self.user.username} - {self.plan.tier} ({self.plan.duration_months} bln)"