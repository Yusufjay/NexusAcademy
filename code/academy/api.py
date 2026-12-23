import json
import time
from typing import List, Optional, Any
from datetime import datetime, timedelta
from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.contrib.auth.signals import user_logged_in
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from ninja import NinjaAPI, Schema, FilterSchema, Query, Field
from ninja.errors import HttpError
from ninja.pagination import paginate, PaginationBase
from ninja.throttling import AnonRateThrottle
from ninja_simple_jwt.auth.views.api import mobile_token_refresh
from ninja_simple_jwt.auth.views.schemas import (
    MobileSignInResponse,
    MobileTokenRefreshRequest,
    MobileTokenRefreshResponse,
    SignInRequest,
)
from ninja_simple_jwt.auth.ninja_auth import HttpJwtAuth
from ninja_simple_jwt.jwt.token_operations import (
    get_access_token_for_user,
    get_refresh_token_for_user,
)
from ninja_simple_jwt.utils import make_authentication_params
from academy.models import (
    Course,
    CourseMember,
    CourseContent,
    Comment,
    Enrollment,
    LessonProgress,
    Certificate,
    SavedCourse,
    UserProfile,
    SpecializationCertificate,
    QuizQuestion,
    QuizSubmission,
    SubscriptionPlan,
    UserSubscription,
)

# Inisialisasi NinjaAPI (JWT Auth & Pertemuan 10)
api = NinjaAPI(title="NexusAcademy Auth API (JWT)", urls_namespace="api_jwt")
apiAuth = HttpJwtAuth()

LOGIN_MAX_FAILED_ATTEMPTS = 5
LOGIN_LOCKOUT_SECONDS = 120  # 2 menit blokir jika salah login > 5 kali


def _get_client_ip(request) -> str:
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "unknown")


@api.post("/auth/sign-in", response=MobileSignInResponse, tags=["Auth"])
def sign_in_with_throttling(request, payload: SignInRequest):
    ip = _get_client_ip(request)
    lock_key = f"login_lock:{ip}"
    fail_key = f"login_fail:{ip}"

    lock_until = cache.get(lock_key)
    now_ts = time.time()
    if lock_until and lock_until > now_ts:
        remaining = max(1, int(lock_until - now_ts))
        return JsonResponse(
            {
                "detail": f"Terlalu banyak percobaan login yang gagal (> 5 kali). Akses login diblokir sementara selama {remaining} detik.",
                "retry_after": remaining,
            },
            status=429,
            headers={"Retry-After": str(remaining)},
        )

    user = authenticate(request, **make_authentication_params(payload.dict()))
    if user is None:
        fail_count = cache.get(fail_key, 0) + 1
        cache.set(fail_key, fail_count, timeout=900)

        if fail_count > LOGIN_MAX_FAILED_ATTEMPTS:
            lock_until_ts = now_ts + LOGIN_LOCKOUT_SECONDS
            cache.set(lock_key, lock_until_ts, timeout=LOGIN_LOCKOUT_SECONDS)
            cache.delete(fail_key)
            return JsonResponse(
                {
                    "detail": f"Anda telah salah login lebih dari 5 kali. Akses login diblokir sementara selama 2 menit ({LOGIN_LOCKOUT_SECONDS} detik).",
                    "retry_after": LOGIN_LOCKOUT_SECONDS,
                },
                status=429,
                headers={"Retry-After": str(LOGIN_LOCKOUT_SECONDS)},
            )

        return JsonResponse(
            {
                "detail": f"Username atau password salah. (Percobaan gagal {fail_count}/{LOGIN_MAX_FAILED_ATTEMPTS})"
            },
            status=401,
        )

    cache.delete(fail_key)
    cache.delete(lock_key)
    user_logged_in.send(sender=user.__class__, request=request, user=user)
    refresh_token, _ = get_refresh_token_for_user(user)
    access_token, _ = get_access_token_for_user(user)
    return {"refresh": refresh_token, "access": access_token}


@api.post("/auth/token-refresh", response=MobileTokenRefreshResponse, tags=["Auth"])
def token_refresh_view(request, payload: MobileTokenRefreshRequest):
    return mobile_token_refresh(request, payload)

# SCHEMAS

class CourseMiniOut(Schema):
    id: int
    name: str
    category: str
    price: int

class UserMiniOut(Schema):
    id: int
    username: str
    email: str

class CourseMemberOut(Schema):
    id: int
    roles: str
    course_id: CourseMiniOut
    user_id: UserMiniOut

class CommentIn(Schema):
    content_id: int
    comment: str

class CourseDetailOut(Schema):
    id: int
    name: str
    category: str
    level: str
    description: str
    price: int
    image: Optional[str] = None
    teacher: UserMiniOut
    created_at: datetime
    updated_at: datetime

# CUSTOM PAGINATION & FILTERING 


class CustomPagination(PaginationBase):
    class Input(Schema):
        skip: int = 0
        limit: int = 5

    class Output(Schema):
        items: List[Any]
        total: int
        per_page: int

    def paginate_queryset(self, queryset, pagination: Input, **params):
        skip = pagination.skip
        limit = pagination.limit
        return {
            'items': queryset[skip : skip + limit],
            'total': queryset.count(),
            'per_page': limit,
        }

class CourseFilter(FilterSchema):
    search: Optional[str] = Field(None, q=['name__icontains', 'description__icontains'])
    price: Optional[int] = None
    price_gte: Optional[int] = None
    price_lte: Optional[int] = None

    def filter_price(self, value: int):
        return Q(price=value) if value is not None else Q()

    def filter_price_gte(self, value: int):
        return Q(price__gte=value) if value is not None else Q()

    def filter_price_lte(self, value: int):
        return Q(price__lte=value) if value is not None else Q()

# ENDPOINTS TERPROTEKSI JWT

# 1. List course yang diikuti oleh user yang sedang login
@api.get("/mycourses/", auth=apiAuth, response=List[CourseMemberOut])
def getMyCourses(request):
    user_id = User.objects.get(pk=request.user.id)
    mycourses = CourseMember.objects.filter(user_id=user_id).select_related('course_id', 'user_id')
    return mycourses

# 2. Enroll (mendaftar) ke course tertentu
@api.post("/course/{id}/enroll/", auth=apiAuth, response=CourseMemberOut)
def courseEnrollment(request, id: int):
    user_id = User.objects.get(pk=request.user.id)
    course = get_object_or_404(Course, pk=id)
    enrollment, created = CourseMember.objects.get_or_create(
        user_id=user_id,
        course_id=course,
        defaults={'roles': 'std'}
    )
    return enrollment

# 3. Posting komentar (hanya jika user sudah enroll di course tersebut)
@api.post("/comments/", auth=apiAuth)
def postComment(request, data: CommentIn):
    user_id = User.objects.get(pk=request.user.id)
    content = CourseContent.objects.filter(id=data.content_id).first()
    if not content:
        raise HttpError(404, "Konten modul tidak ditemukan")

    coursemember = CourseMember.objects.filter(
        user_id=user_id,
        course_id=content.course_id
    ).first()

    if coursemember:
        Comment.objects.create(
            comment=data.comment,
            member_id=coursemember,
            content_id=content
        )
        return {"status": "berhasil", "message": "Komentar berhasil ditambahkan"}
    else:
        return {"status": "ditolak", "message": "tidak boleh komentar di sini (Anda belum enroll di kursus ini)"}

# ENDPOINT THROTTLING, PAGINATION, FILTERING & SORTING (PERTEMUAN 10)

@api.get("/courses", response=List[CourseDetailOut], throttle=[AnonRateThrottle('10/m')])
@paginate(CustomPagination)
def list_courses_v2(
    request,
    filters: CourseFilter = Query(...),
    sort: Optional[str] = "id"
):
    courses = Course.objects.select_related('teacher').all()
    courses = filters.filter(courses)

    allowed_sorts = ["id", "-id", "name", "-name", "price", "-price", "created_at", "-created_at"]
    if sort in allowed_sorts:
        courses = courses.order_by(sort)

    return courses


# HELPERS & SCHEMAS E-LEARNING (COURSERA FLOW)


def _get_auth_user(request) -> User:
    """Resolve the authenticated database User from request.user."""
    return get_object_or_404(User, pk=request.user.id)


def _require_admin(request) -> User:
    """Ensure the authenticated user has admin/staff privileges."""
    user = _get_auth_user(request)
    if not (user.is_staff or user.is_superuser):
        raise HttpError(403, "Akses ditolak: hanya Admin yang diizinkan")
    return user


def _is_user_enrolled(user: User, course: Course) -> bool:
    """Check whether the user is enrolled via CourseMember or paid Enrollment."""
    return (
        CourseMember.objects.filter(user_id=user, course_id=course).exists()
        or Enrollment.objects.filter(student=user, course=course, status="paid").exists()
    )


def _compute_progress_percent(completed_count: int, total_count: int) -> float:
    """Calculate rounded completion percentage."""
    if total_count <= 0:
        return 0.0
    return round((completed_count / total_count) * 100, 2)


def _calculate_course_progress(user: User, course: Course) -> tuple[int, int, float]:
    """Return (completed_count, total_count, progress_percent) for a user in a course."""
    total_count = CourseContent.objects.filter(course_id=course).count()
    if total_count == 0:
        return 0, 0, 0.0
    completed_count = LessonProgress.objects.filter(
        user=user,
        content__course_id=course,
        is_completed=True,
    ).count()
    return completed_count, total_count, _compute_progress_percent(completed_count, total_count)


class StudentRegisterIn(Schema):
    username: str
    email: str
    password: str
    first_name: Optional[str] = ""
    last_name: Optional[str] = ""


class AuthMeOut(Schema):
    id: int
    username: str
    email: str
    role: str
    first_name: str
    last_name: str
    full_name: str
    timezone: str
    language: str
    theme: str
    sound_effects: bool
    recovery_email: str
    two_factor_enabled: bool
    avatar_data: str


class ProfileUpdateIn(Schema):
    full_name: Optional[str] = None
    email: Optional[str] = None
    timezone: Optional[str] = None
    language: Optional[str] = None
    theme: Optional[str] = None
    sound_effects: Optional[bool] = None
    recovery_email: Optional[str] = None
    two_factor_enabled: Optional[bool] = None
    avatar_data: Optional[str] = None


class ChangePasswordIn(Schema):
    current_password: str
    new_password: str
    confirm_password: str


class DeleteAccountIn(Schema):
    password: str


class QuizSubmitIn(Schema):
    answers: dict[str, str]


class AdminCourseIn(Schema):
    name: str
    category: str = "Software Engineering"
    level: str = "int"
    description: str
    price: int = 150000
    max_students: int = 0
    teacher_id: Optional[int] = None


class AdminCourseContentIn(Schema):
    name: str
    description: str = "-"
    video_url: Optional[str] = None
    parent_id: Optional[int] = None


# ENDPOINTS AUTH & E-LEARNING


@api.post("/auth/register")
def register_student(request, data: StudentRegisterIn):
    username = data.username.strip()
    email = data.email.strip()
    if not username or not data.password:
        raise HttpError(400, "Username dan password wajib diisi")
    if User.objects.filter(username=username).exists():
        raise HttpError(400, "Username sudah terdaftar")

    user = User.objects.create_user(
        username=username,
        email=email,
        password=data.password,
        first_name=(data.first_name or "").strip(),
        last_name=(data.last_name or "").strip(),
    )
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "role": "student",
        "message": "Registrasi berhasil",
    }


def _get_or_create_profile(user: User) -> UserProfile:
    profile, _ = UserProfile.objects.get_or_create(user=user)
    return profile


def _serialize_auth_me(user: User) -> dict:
    profile = _get_or_create_profile(user)
    role = "admin" if (user.is_staff or user.is_superuser) else "student"
    full_name = user.get_full_name() or user.username
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "role": role,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "full_name": full_name,
        "timezone": profile.timezone,
        "language": profile.language,
        "theme": profile.theme,
        "sound_effects": profile.sound_effects,
        "recovery_email": profile.recovery_email,
        "two_factor_enabled": profile.two_factor_enabled,
        "avatar_data": profile.avatar_data,
    }


@api.get("/auth/me", auth=apiAuth, response=AuthMeOut)
def get_auth_me(request):
    user = _get_auth_user(request)
    return _serialize_auth_me(user)


@api.put("/auth/profile", auth=apiAuth, response=AuthMeOut)
def update_auth_profile(request, data: ProfileUpdateIn):
    user = _get_auth_user(request)
    profile = _get_or_create_profile(user)

    if data.full_name is not None:
        cleaned = data.full_name.strip()
        parts = cleaned.split(" ", 1) if cleaned else [""]
        user.first_name = parts[0][:150]
        user.last_name = (parts[1] if len(parts) > 1 else "")[:150]
    if data.email is not None:
        user.email = data.email.strip()
    user.save()

    if data.timezone is not None:
        profile.timezone = data.timezone.strip() or "Asia/Jakarta"
    if data.language is not None and data.language in {"id", "en"}:
        profile.language = data.language
    if data.theme is not None and data.theme in {"light", "dark"}:
        profile.theme = data.theme
    if data.sound_effects is not None:
        profile.sound_effects = data.sound_effects
    if data.recovery_email is not None:
        profile.recovery_email = data.recovery_email.strip()
    if data.two_factor_enabled is not None:
        profile.two_factor_enabled = data.two_factor_enabled
    if data.avatar_data is not None:
        if data.avatar_data == "":
            profile.avatar_data = ""
        else:
            if not data.avatar_data.startswith("data:image/"):
                raise HttpError(400, "Format gambar profil tidak valid")
            if len(data.avatar_data) > 1_500_000:
                raise HttpError(400, "Ukuran foto profil melebihi batas 1 MB")
            profile.avatar_data = data.avatar_data

    profile.save()
    return _serialize_auth_me(user)


@api.post("/auth/change-password", auth=apiAuth)
def change_password(request, data: ChangePasswordIn):
    user = _get_auth_user(request)
    if not user.check_password(data.current_password):
        raise HttpError(400, "Password saat ini tidak sesuai")
    if len(data.new_password) < 8 or len(data.new_password) > 72:
        raise HttpError(400, "Password baru harus antara 8 dan 72 karakter")
    if data.new_password != data.confirm_password:
        raise HttpError(400, "Konfirmasi password baru tidak cocok")
    user.set_password(data.new_password)
    user.save()
    return {"status": "success", "message": "Kata sandi berhasil diperbarui"}


@api.delete("/auth/account", auth=apiAuth)
def delete_account(request, data: DeleteAccountIn):
    user = _get_auth_user(request)
    if not user.check_password(data.password):
        raise HttpError(400, "Kata sandi konfirmasi salah")
    if Course.objects.filter(teacher=user).exists():
        raise HttpError(400, "Akun mentor yang masih memiliki kursus aktif tidak dapat dihapus langsung")

    with transaction.atomic():
        member_ids = list(CourseMember.objects.filter(user_id=user).values_list("id", flat=True))
        if member_ids:
            Comment.objects.filter(member_id_id__in=member_ids).delete()
            CourseMember.objects.filter(id__in=member_ids).delete()
        SavedCourse.objects.filter(user=user).delete()
        LessonProgress.objects.filter(user=user).delete()
        Certificate.objects.filter(user=user).delete()
        SpecializationCertificate.objects.filter(user=user).delete()
        Enrollment.objects.filter(student=user).delete()
        UserProfile.objects.filter(user=user).delete()
        user.delete()

    return {"status": "deleted", "message": "Akun Anda telah dihapus secara permanen"}


@api.post("/course/{id}/save/", auth=apiAuth)
def toggle_save_course(request, id: int):
    user = _get_auth_user(request)
    course = get_object_or_404(Course, pk=id)
    saved_obj = SavedCourse.objects.filter(user=user, course=course).first()
    if saved_obj:
        saved_obj.delete()
        return {"course_id": course.id, "saved": False, "message": "Dihapus dari Tersimpan"}
    SavedCourse.objects.create(user=user, course=course)
    return {"course_id": course.id, "saved": True, "message": "Kursus disimpan"}


def _sync_specialization_certificates(user: User) -> list[SpecializationCertificate]:
    """Issue SpecializationCertificate when user completes all courses in a category or all courses."""
    earned_certs = list(Certificate.objects.filter(user=user).select_related("course"))
    earned_course_ids = {c.course_id for c in earned_certs}
    all_courses = list(Course.objects.all().order_by("id"))

    if not all_courses or not earned_course_ids:
        return list(SpecializationCertificate.objects.filter(user=user).order_by("-issued_at"))

    by_category: dict[str, list[Course]] = {}
    for c in all_courses:
        by_category.setdefault(c.category, []).append(c)

    # Category specialization (when a category has >= 2 courses and all are completed)
    for cat, cat_courses in by_category.items():
        if len(cat_courses) >= 2 and all(c.id in earned_course_ids for c in cat_courses):
            spec_title = f"Spesialisasi {cat}"
            course_names = [c.name for c in cat_courses]
            spec, created = SpecializationCertificate.objects.get_or_create(
                user=user,
                title=spec_title,
                defaults={
                    "category": cat,
                    "completed_courses_json": json.dumps(course_names),
                },
            )
            if not created and spec.completed_courses_json != json.dumps(course_names):
                spec.completed_courses_json = json.dumps(course_names)
                spec.save(update_fields=["completed_courses_json"])

    # Full-catalog mastery specialization when all courses (>= 2) are completed
    if len(all_courses) >= 2 and all(c.id in earned_course_ids for c in all_courses):
        master_title = "NexusAcademy Full-Stack & Technology Mastery"
        all_names = [c.name for c in all_courses]
        spec, created = SpecializationCertificate.objects.get_or_create(
            user=user,
            title=master_title,
            defaults={
                "category": "Master Specialization",
                "completed_courses_json": json.dumps(all_names),
            },
        )
        if not created and spec.completed_courses_json != json.dumps(all_names):
            spec.completed_courses_json = json.dumps(all_names)
            spec.save(update_fields=["completed_courses_json"])

    return list(SpecializationCertificate.objects.filter(user=user).order_by("-issued_at"))


def _get_active_subscription(user: User) -> Optional[UserSubscription]:
    now = timezone.now()
    return (
        UserSubscription.objects.filter(user=user, is_active=True, end_date__gt=now)
        .select_related("plan")
        .order_by("-end_date")
        .first()
    )


def _serialize_subscription(sub: Optional[UserSubscription], user: User) -> dict:
    if sub is not None:
        return {
            "active": True,
            "expired": False,
            "id": sub.id,
            "plan_id": sub.plan_id,
            "tier": sub.plan.tier,
            "tier_display": sub.plan.get_tier_display(),
            "duration_months": sub.plan.duration_months,
            "duration_display": sub.plan.get_duration_months_display(),
            "price": sub.plan.price,
            "start_date": sub.start_date,
            "end_date": sub.end_date,
        }
    last_sub = UserSubscription.objects.filter(user=user).select_related("plan").order_by("-end_date").first()
    return {
        "active": False,
        "expired": last_sub is not None,
        "id": last_sub.id if last_sub else None,
        "plan_id": last_sub.plan_id if last_sub else None,
        "tier": last_sub.plan.tier if last_sub else None,
        "tier_display": last_sub.plan.get_tier_display() if last_sub else None,
        "duration_months": last_sub.plan.duration_months if last_sub else None,
        "duration_display": last_sub.plan.get_duration_months_display() if last_sub else None,
        "price": last_sub.plan.price if last_sub else None,
        "start_date": last_sub.start_date if last_sub else None,
        "end_date": last_sub.end_date if last_sub else None,
    }


def _check_course_completion_and_issue_cert(user: User, course: Course) -> tuple[bool, Optional[str], float]:
    """
    Check if all modules in `course` are completed and all module quizzes are passed (>= 70).
    If so, compute average_score and issue/update Certificate.
    """
    modules = list(CourseContent.objects.filter(course_id=course).order_by("id"))
    if not modules:
        return False, None, 0.0

    completed_ids = set(
        LessonProgress.objects.filter(user=user, content__in=modules, is_completed=True)
        .values_list("content_id", flat=True)
    )
    if len(completed_ids) < len(modules):
        return False, None, 0.0

    submissions = {
        s.content_id: s
        for s in QuizSubmission.objects.filter(user=user, content__in=modules)
    }

    scores = []
    for mod in modules:
        has_questions = mod.questions.exists()
        sub = submissions.get(mod.id)
        if has_questions:
            if sub is None or not sub.passed or sub.score < 70:
                return False, None, 0.0
            scores.append(float(sub.score))
        elif sub is not None:
            scores.append(float(sub.score))

    avg_score = round(sum(scores) / len(scores), 1) if scores else 100.0
    cert, created = Certificate.objects.get_or_create(
        user=user,
        course=course,
        defaults={"average_score": avg_score},
    )
    if not created and cert.average_score != avg_score:
        cert.average_score = avg_score
        cert.save(update_fields=["average_score"])

    _sync_specialization_certificates(user)
    return True, cert.certificate_code, avg_score


@api.get("/plans/")
def list_subscription_plans(request):
    plans = list(SubscriptionPlan.objects.all().order_by("price"))
    items = [
        {
            "id": p.id,
            "tier": p.tier,
            "tier_display": p.get_tier_display(),
            "duration_months": p.duration_months,
            "duration_display": p.get_duration_months_display(),
            "price": p.price,
            "features": [f.strip() for f in p.features.split("|") if f.strip()],
        }
        for p in plans
    ]
    grouped = {}
    for item in items:
        grouped.setdefault(item["tier"], []).append(item)
    return {"plans": items, "grouped": grouped}


@api.post("/plans/{plan_id}/subscribe/", auth=apiAuth)
def subscribe_to_plan(request, plan_id: int):
    user = _get_auth_user(request)
    plan = get_object_or_404(SubscriptionPlan, pk=plan_id)
    now = timezone.now()
    end_date = now + timedelta(days=30 * plan.duration_months)

    with transaction.atomic():
        UserSubscription.objects.filter(user=user, is_active=True).update(is_active=False)
        sub = UserSubscription.objects.create(
            user=user,
            plan=plan,
            start_date=now,
            end_date=end_date,
            is_active=True,
        )

    return {
        "status": "subscribed",
        "message": f"Paket {plan.get_tier_display()} ({plan.get_duration_months_display()}) berhasil diaktifkan!",
        "subscription": _serialize_subscription(sub, user),
    }


@api.get("/my-subscription/", auth=apiAuth)
def get_my_subscription(request):
    user = _get_auth_user(request)
    active_sub = _get_active_subscription(user)
    return _serialize_subscription(active_sub, user)


@api.get("/my-learning/", auth=apiAuth)
def get_my_learning(request):
    user = _get_auth_user(request)
    members = list(
        CourseMember.objects.filter(user_id=user)
        .select_related("course_id", "course_id__teacher")
        .order_by("-created_at")
    )
    course_ids = [m.course_id_id for m in members]
    saved_ids = set(SavedCourse.objects.filter(user=user).values_list("course_id", flat=True))
    certs_by_course = {
        c.course_id: c
        for c in Certificate.objects.filter(user=user).select_related("course")
    }
    completed_progress = list(
        LessonProgress.objects.filter(user=user, is_completed=True)
        .select_related("content")
    )
    completed_content_ids = {lp.content_id for lp in completed_progress}

    contents_by_course = {}
    for content in CourseContent.objects.filter(course_id_id__in=course_ids).order_by("id"):
        contents_by_course.setdefault(content.course_id_id, []).append(content)

    enrollments_data = []
    for member in members:
        course = member.course_id
        mods = contents_by_course.get(course.id, [])
        total_modules = len(mods)
        completed_modules = sum(1 for mod in mods if mod.id in completed_content_ids)
        progress_percent = _compute_progress_percent(completed_modules, total_modules)
        is_completed = total_modules > 0 and completed_modules >= total_modules

        cert = certs_by_course.get(course.id)
        if is_completed and cert is None:
            cert, _ = Certificate.objects.get_or_create(user=user, course=course)
            certs_by_course[course.id] = cert

        next_module = next((mod for mod in mods if mod.id not in completed_content_ids), None)
        est_date = (member.created_at + timedelta(days=30)).strftime("%d %b %Y")
        teacher_name = course.teacher.get_full_name() or course.teacher.username

        enrollments_data.append({
            "course_id": course.id,
            "course_name": course.name,
            "category": course.category,
            "level": course.get_level_display(),
            "price": course.price,
            "teacher_name": teacher_name,
            "enrolled_at": member.created_at,
            "estimated_completion": est_date,
            "total_modules": total_modules,
            "completed_modules": completed_modules,
            "progress_percent": progress_percent,
            "is_completed": is_completed,
            "is_saved": course.id in saved_ids,
            "certificate_code": cert.certificate_code if cert else None,
            "issued_at": cert.issued_at if cert else None,
            "next_module": {
                "id": next_module.id,
                "name": next_module.name,
            } if next_module else None,
            "modules": [
                {
                    "id": mod.id,
                    "name": mod.name,
                    "description": mod.description,
                    "is_completed": mod.id in completed_content_ids,
                }
                for mod in mods
            ],
        })

    saved_courses = []
    for saved in SavedCourse.objects.filter(user=user).select_related("course", "course__teacher").order_by("-created_at"):
        c = saved.course
        saved_courses.append({
            "course_id": c.id,
            "course_name": c.name,
            "category": c.category,
            "level": c.get_level_display(),
            "price": c.price,
            "description": c.description,
            "teacher_name": c.teacher.get_full_name() or c.teacher.username,
            "is_enrolled": c.id in course_ids,
            "saved_at": saved.created_at,
        })

    certificates_list = [
        {
            "course_id": cert.course_id,
            "course_title": cert.course.name,
            "category": cert.course.category,
            "teacher_name": cert.course.teacher.get_full_name() or cert.course.teacher.username,
            "certificate_code": cert.certificate_code,
            "issued_at": cert.issued_at,
            "student_name": user.get_full_name() or user.username,
        }
        for cert in sorted(certs_by_course.values(), key=lambda x: x.issued_at, reverse=True)
    ]

    spec_certs = _sync_specialization_certificates(user)
    specialization_certificates = [
        {
            "title": sc.title,
            "category": sc.category,
            "completed_courses": json.loads(sc.completed_courses_json or "[]"),
            "certificate_code": sc.certificate_code,
            "issued_at": sc.issued_at,
            "student_name": user.get_full_name() or user.username,
        }
        for sc in spec_certs
    ]

    # Calendar & 4-week study activity metrics
    now = timezone.now()
    four_weeks_ago = now - timedelta(days=28)
    active_dates_set = set()
    items_4w = 0
    for lp in completed_progress:
        dt = lp.completed_at or now
        active_dates_set.add(dt.date().isoformat())
        if dt >= four_weeks_ago:
            items_4w += 1
    for m in members:
        active_dates_set.add(m.created_at.date().isoformat())

    active_dates_4w = {
        (lp.completed_at or now).date().isoformat()
        for lp in completed_progress
        if (lp.completed_at or now) >= four_weeks_ago
    }

    active_sub = _get_active_subscription(user)
    sub_info = _serialize_subscription(active_sub, user)
    has_expired_sub = sub_info["expired"] and not sub_info["active"]

    return {
        "subscription": sub_info,
        "has_expired_subscription": has_expired_sub,
        "enrollments": enrollments_data,
        "saved_courses": saved_courses,
        "certificates": certificates_list,
        "specialization_certificates": specialization_certificates,
        "calendar": {
            "active_dates": sorted(active_dates_set),
            "daily_goals_done": len(active_dates_4w),
            "items_completed": items_4w,
            "study_minutes": items_4w * 15,
        },
    }


@api.get("/notifications/", auth=apiAuth)
def get_notifications(request):
    user = _get_auth_user(request)
    items = []
    for cert in Certificate.objects.filter(user=user).select_related("course").order_by("-issued_at")[:3]:
        items.append({
            "id": f"cert-{cert.id}",
            "title": "Sertifikat Kelulusan Terbit!",
            "body": f"Selamat, sertifikat untuk kursus '{cert.course.name}' telah tersedia.",
            "link": f"/certificate/{cert.certificate_code}/",
            "time": cert.issued_at,
            "type": "certificate",
        })
    for enr in CourseMember.objects.filter(user_id=user).select_related("course_id").order_by("-created_at")[:3]:
        items.append({
            "id": f"enroll-{enr.id}",
            "title": "Pendaftaran Kursus Berhasil",
            "body": f"Anda terdaftar pada '{enr.course_id.name}'. Lanjutkan belajar modul Anda.",
            "link": f"/learn/{enr.course_id_id}/",
            "time": enr.created_at,
            "type": "enrollment",
        })
    if not items:
        items.append({
            "id": "welcome",
            "title": "Selamat Datang di NexusAcademy",
            "body": "Jelajahi katalog kursus dan mulai target belajar harian Anda hari ini.",
            "link": "/courses-api/",
            "time": user.date_joined,
            "type": "info",
        })
    return {"unread_count": len(items), "items": items}


@api.post("/course/{id}/checkout/", auth=apiAuth)
def checkout_course(request, id: int):
    user = _get_auth_user(request)
    course = get_object_or_404(Course, pk=id)
    active_sub = _get_active_subscription(user)
    has_any_sub = UserSubscription.objects.filter(user=user).exists()

    if has_any_sub and active_sub is None and not (user.is_staff or user.is_superuser):
        raise HttpError(402, "Langganan Anda sudah berakhir. Silakan perpanjang paket langganan di halaman Paket.")

    try:
        with transaction.atomic():
            enrollment = Enrollment.objects.filter(course=course, student=user).first()
            if enrollment is not None:
                if enrollment.status != "paid":
                    enrollment.status = "paid"
                    enrollment.save()
            else:
                if course.max_students > 0:
                    current_count = Enrollment.objects.filter(course=course).count()
                    if current_count >= course.max_students:
                        raise HttpError(400, "Kuota kursus sudah penuh")
                enrollment = Enrollment.objects.create(
                    course=course,
                    student=user,
                    status="paid",
                )

            member, _ = CourseMember.objects.get_or_create(
                user_id=user,
                course_id=course,
                defaults={"roles": "std"},
            )
    except ValidationError as exc:
        raise HttpError(400, str(exc)) from exc

    return {
        "status": "paid",
        "message": "Kursus berhasil diaktifkan dengan paket langganan Anda!" if active_sub else "Pendaftaran kursus berhasil",
        "covered_by_subscription": active_sub is not None,
        "course_id": course.id,
        "course_name": course.name,
        "enrollment_id": enrollment.id,
        "member_id": member.id,
    }


def _require_course_access(user: User, course: Course) -> None:
    if user.is_staff or user.is_superuser:
        return
    if not _is_user_enrolled(user, course):
        raise HttpError(403, "Anda harus mendaftar atau membeli kursus ini untuk mengakses modul")
    has_cert = Certificate.objects.filter(user=user, course=course).exists()
    if not has_cert and UserSubscription.objects.filter(user=user).exists() and _get_active_subscription(user) is None:
        raise HttpError(403, "Langganan Anda telah berakhir. Perpanjang paket langganan untuk melanjutkan kursus.")


@api.get("/course/{id}/contents/", auth=apiAuth)
def get_course_contents(request, id: int):
    user = _get_auth_user(request)
    course = get_object_or_404(Course, pk=id)
    _require_course_access(user, course)

    contents = list(CourseContent.objects.filter(course_id=course).prefetch_related("questions").order_by("id"))
    completed_ids = set(
        LessonProgress.objects.filter(
            user=user,
            content__in=contents,
            is_completed=True,
        ).values_list("content_id", flat=True)
    )
    submissions = {
        s.content_id: s
        for s in QuizSubmission.objects.filter(user=user, content__in=contents)
    }
    total_modules = len(contents)
    completed_modules = len(completed_ids)
    progress_percent = _compute_progress_percent(completed_modules, total_modules)
    cert = Certificate.objects.filter(user=user, course=course).first()
    if cert is None:
        _, cert_code, avg_score = _check_course_completion_and_issue_cert(user, course)
    else:
        cert_code = cert.certificate_code
        avg_score = cert.average_score

    return {
        "course_id": course.id,
        "course_name": course.name,
        "total_modules": total_modules,
        "completed_modules": completed_modules,
        "progress_percent": progress_percent,
        "certificate_code": cert_code,
        "average_score": avg_score,
        "contents": [
            {
                "id": content.id,
                "name": content.name,
                "description": content.description,
                "video_url": content.video_url,
                "file_attachment": content.file_attachment.url if content.file_attachment else None,
                "parent_id": content.parent_id_id,
                "is_completed": content.id in completed_ids,
                "has_quiz": content.questions.count() > 0,
                "question_count": content.questions.count(),
                "quiz_score": submissions[content.id].score if content.id in submissions else None,
                "quiz_passed": submissions[content.id].passed if content.id in submissions else False,
            }
            for content in contents
        ],
    }


@api.get("/content/{content_id}/quiz/", auth=apiAuth)
def get_module_quiz(request, content_id: int):
    user = _get_auth_user(request)
    content = get_object_or_404(CourseContent.objects.select_related("course_id"), pk=content_id)
    _require_course_access(user, content.course_id)

    course_mod_ids = list(CourseContent.objects.filter(course_id=content.course_id).order_by("id").values_list("id", flat=True))
    module_number = course_mod_ids.index(content.id) + 1 if content.id in course_mod_ids else 1

    questions = list(content.questions.all().order_by("id")[:10])
    sub = QuizSubmission.objects.filter(user=user, content=content).first()
    return {
        "content_id": content.id,
        "content_name": content.name,
        "module_number": module_number,
        "course_id": content.course_id_id,
        "course_name": content.course_id.name,
        "total_questions": len(questions),
        "last_submission": {
            "score": sub.score,
            "passed": sub.passed,
            "submitted_at": sub.submitted_at,
        } if sub else None,
        "questions": [
            {
                "id": q.id,
                "question_text": q.question_text,
                "option_a": q.option_a,
                "option_b": q.option_b,
                "option_c": q.option_c,
                "option_d": q.option_d,
                "option_e": q.option_e,
            }
            for q in questions
        ],
    }


@api.post("/content/{content_id}/quiz/submit/", auth=apiAuth)
def submit_module_quiz(request, content_id: int, data: QuizSubmitIn):
    user = _get_auth_user(request)
    content = get_object_or_404(CourseContent.objects.select_related("course_id"), pk=content_id)
    course = content.course_id
    _require_course_access(user, course)

    questions = list(content.questions.all().order_by("id")[:10])
    if not questions:
        raise HttpError(400, "Modul ini belum memiliki soal kuis")

    total_questions = len(questions)
    correct_count = 0
    results = []
    for q in questions:
        ans = (data.answers.get(str(q.id)) or "").strip().upper()
        is_correct = ans == q.correct_option
        if is_correct:
            correct_count += 1
            feedback = f"Pilihan {ans} tepat. Pemahaman Anda mengenai konsep inti pada modul '{content.name}' sudah sesuai."
        else:
            feedback = f"Jawaban Anda belum tepat. Silakan tinjau kembali materi '{content.name}' pada modul ini."
        results.append({
            "question_id": q.id,
            "selected_option": ans,
            "is_correct": is_correct,
            "feedback": feedback,
        })

    score = round((correct_count / total_questions) * 100, 1)
    passed = score >= 70.0

    existing = QuizSubmission.objects.filter(user=user, content=content).first()
    if existing:
        highest_score = max(float(existing.score), score)
        existing.score = highest_score
        existing.passed = existing.passed or passed
        existing.save()
    else:
        highest_score = score
        QuizSubmission.objects.create(
            user=user,
            content=content,
            score=score,
            passed=passed,
        )

    if passed:
        progress, _ = LessonProgress.objects.get_or_create(user=user, content=content)
        if not progress.is_completed:
            progress.is_completed = True
            progress.completed_at = timezone.now()
            progress.save()

    course_completed, certificate_code, average_score = _check_course_completion_and_issue_cert(user, course)

    return {
        "score": score,
        "highest_score": highest_score,
        "passed": passed,
        "correct_count": correct_count,
        "total_questions": total_questions,
        "course_completed": course_completed,
        "certificate_code": certificate_code,
        "average_score": average_score,
        "results": results,
    }


@api.get("/content/{content_id}/comments/", auth=apiAuth)
def get_content_comments(request, content_id: int):
    user = _get_auth_user(request)
    content = get_object_or_404(CourseContent.objects.select_related("course_id"), pk=content_id)
    course = content.course_id

    if not (user.is_staff or user.is_superuser or _is_user_enrolled(user, course)):
        raise HttpError(403, "Anda harus terdaftar di kursus ini untuk melihat diskusi")

    comments = (
        Comment.objects.filter(content_id=content)
        .select_related("member_id__user_id")
        .order_by("-created_at")
    )
    return {
        "content_id": content.id,
        "comments": [
            {
                "id": c.id,
                "username": c.member_id.user_id.username,
                "full_name": c.member_id.user_id.get_full_name() or c.member_id.user_id.username,
                "comment": c.comment,
                "created_at": c.created_at,
            }
            for c in comments
        ],
    }


@api.post("/content/{content_id}/complete/", auth=apiAuth)
def complete_content(request, content_id: int):
    user = _get_auth_user(request)
    content = get_object_or_404(CourseContent.objects.select_related("course_id"), pk=content_id)
    course = content.course_id
    _require_course_access(user, course)

    if content.questions.exists():
        sub = QuizSubmission.objects.filter(user=user, content=content, passed=True).first()
        if sub is None:
            raise HttpError(400, "Selesaikan dan lulus Kuis Modul (minimal nilai 70) untuk menandai modul ini selesai.")

    progress, _ = LessonProgress.objects.get_or_create(user=user, content=content)
    if not progress.is_completed:
        progress.is_completed = True
        progress.completed_at = timezone.now()
        progress.save()

    completed_modules, total_modules, progress_percent = _calculate_course_progress(user, course)
    _, certificate_code, average_score = _check_course_completion_and_issue_cert(user, course)

    return {
        "status": "completed",
        "content_id": content.id,
        "course_id": course.id,
        "is_completed": True,
        "completed_modules": completed_modules,
        "total_modules": total_modules,
        "progress_percent": progress_percent,
        "certificate_code": certificate_code,
        "average_score": average_score,
    }


def _serialize_certificate(cert: Certificate, valid: Optional[bool] = None) -> dict:
    """Serialize certificate details consistently across certificate endpoints."""
    profile = UserProfile.objects.filter(user=cert.user).first()
    modules = list(
        CourseContent.objects.filter(course_id=cert.course).order_by("id").values_list("name", flat=True)
    )
    teacher_name = cert.course.teacher.get_full_name() or cert.course.teacher.username
    payload = {
        "certificate_type": "course",
        "student_name": cert.user.get_full_name() or cert.user.username,
        "username": cert.user.username,
        "student_avatar": profile.avatar_data if profile else "",
        "course_id": cert.course_id,
        "course_title": cert.course.name,
        "category": cert.course.category,
        "teacher_name": teacher_name,
        "modules_learned": modules,
        "completed_courses": [],
        "estimated_hours": max(len(modules) * 3, 4),
        "average_score": round(float(cert.average_score or 0.0), 1),
        "certificate_code": cert.certificate_code,
        "issued_at": cert.issued_at,
    }
    if valid is not None:
        payload["valid"] = valid
    return payload


def _serialize_specialization_certificate(spec: SpecializationCertificate, valid: Optional[bool] = None) -> dict:
    """Serialize specialization certificate details."""
    profile = UserProfile.objects.filter(user=spec.user).first()
    completed_courses = json.loads(spec.completed_courses_json or "[]")
    payload = {
        "certificate_type": "specialization",
        "student_name": spec.user.get_full_name() or spec.user.username,
        "username": spec.user.username,
        "student_avatar": profile.avatar_data if profile else "",
        "course_id": 0,
        "course_title": spec.title,
        "category": spec.category,
        "teacher_name": "NexusAcademy Academic Board",
        "modules_learned": completed_courses,
        "completed_courses": completed_courses,
        "estimated_hours": max(len(completed_courses) * 10, 12),
        "certificate_code": spec.certificate_code,
        "issued_at": spec.issued_at,
    }
    if valid is not None:
        payload["valid"] = valid
    return payload


@api.get("/course/{id}/certificate/", auth=apiAuth)
def get_course_certificate(request, id: int):
    user = _get_auth_user(request)
    course = get_object_or_404(Course, pk=id)

    cert = Certificate.objects.select_related("user", "course", "course__teacher").filter(user=user, course=course).first()
    if cert is None:
        _require_course_access(user, course)
        completed, _, _ = _check_course_completion_and_issue_cert(user, course)
        if completed:
            cert = Certificate.objects.select_related("user", "course", "course__teacher").filter(user=user, course=course).first()
        else:
            raise HttpError(400, "Sertifikat belum tersedia. Selesaikan seluruh modul dan lulus kuis minimal 70 terlebih dahulu.")

    return _serialize_certificate(cert)


@api.get("/certificate/verify/{code}/")
def verify_certificate(request, code: str):
    cert = Certificate.objects.select_related("user", "course", "course__teacher").filter(certificate_code=code).first()
    if cert is not None:
        return _serialize_certificate(cert, valid=True)

    spec = SpecializationCertificate.objects.select_related("user").filter(certificate_code=code).first()
    if spec is not None:
        return _serialize_specialization_certificate(spec, valid=True)

    raise HttpError(404, "Sertifikat tidak ditemukan atau kode tidak valid")


# ENDPOINTS ADMIN


@api.get("/admin/stats/", auth=apiAuth)
def get_admin_stats(request):
    _require_admin(request)
    return {
        "total_courses": Course.objects.count(),
        "total_students": User.objects.filter(is_staff=False, is_superuser=False).count(),
        "total_paid_enrollments": Enrollment.objects.filter(status="paid").count(),
        "total_certificates": Certificate.objects.count(),
    }


@api.post("/admin/courses/", auth=apiAuth)
def admin_create_course(request, data: AdminCourseIn):
    admin_user = _require_admin(request)
    name = data.name.strip()
    if not name:
        raise HttpError(400, "Nama kursus wajib diisi")
    if data.level not in {"beg", "int", "adv"}:
        raise HttpError(400, "Level harus salah satu dari: beg, int, adv")
    if data.price < 0:
        raise HttpError(400, "Harga kursus tidak boleh negatif")
    if data.max_students < 0:
        raise HttpError(400, "Kuota maksimal tidak boleh negatif")

    teacher = get_object_or_404(User, pk=data.teacher_id) if data.teacher_id is not None else admin_user
    course = Course.objects.create(
        name=name,
        category=data.category.strip() or "Software Engineering",
        level=data.level,
        description=data.description,
        price=data.price,
        max_students=data.max_students,
        teacher=teacher,
    )
    return {
        "id": course.id,
        "name": course.name,
        "category": course.category,
        "level": course.level,
        "description": course.description,
        "price": course.price,
        "max_students": course.max_students,
        "teacher_id": course.teacher_id,
        "created_at": course.created_at,
    }


@api.post("/admin/course/{id}/contents/", auth=apiAuth)
def admin_create_course_content(request, id: int, data: AdminCourseContentIn):
    _require_admin(request)
    course = get_object_or_404(Course, pk=id)
    name = data.name.strip()
    if not name:
        raise HttpError(400, "Judul modul wajib diisi")

    parent = None
    if data.parent_id is not None:
        parent = get_object_or_404(CourseContent, pk=data.parent_id, course_id=course)

    content = CourseContent.objects.create(
        name=name,
        description=data.description,
        video_url=data.video_url,
        course_id=course,
        parent_id=parent,
    )
    return {
        "id": content.id,
        "name": content.name,
        "description": content.description,
        "video_url": content.video_url,
        "course_id": course.id,
        "parent_id": content.parent_id_id,
        "created_at": content.created_at,
    }