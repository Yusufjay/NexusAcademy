from django.contrib import admin
from .models import (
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

admin.site.site_header = "NexusAcademy Server Administration"
admin.site.site_title = "NexusAcademy Portal"
admin.site.index_title = "Manajemen Data Akademik & Kurikulum"

@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ('name', 'category', 'level', 'price', 'teacher', 'created_at')
    list_filter = ('category', 'level')
    search_fields = ('name', 'description')

@admin.register(CourseMember)
class CourseMemberAdmin(admin.ModelAdmin):
    list_display = ('user_id', 'course_id', 'roles', 'created_at')
    list_filter = ('roles', 'course_id')

@admin.register(CourseContent)
class CourseContentAdmin(admin.ModelAdmin):
    list_display = ('name', 'course_id', 'video_url', 'created_at')
    list_filter = ('course_id',)

@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ('member_id', 'content_id', 'comment', 'created_at')

@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ('student', 'course', 'status', 'created_at')
    list_filter = ('status', 'course')

@admin.register(LessonProgress)
class LessonProgressAdmin(admin.ModelAdmin):
    list_display = ('user', 'content', 'is_completed', 'completed_at')
    list_filter = ('is_completed', 'content__course_id')

@admin.register(Certificate)
class CertificateAdmin(admin.ModelAdmin):
    list_display = ('user', 'course', 'certificate_code', 'issued_at')
    search_fields = ('certificate_code', 'user__username', 'course__name')

@admin.register(SavedCourse)
class SavedCourseAdmin(admin.ModelAdmin):
    list_display = ('user', 'course', 'created_at')

@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'language', 'theme', 'two_factor_enabled')

@admin.register(SpecializationCertificate)
class SpecializationCertificateAdmin(admin.ModelAdmin):
    list_display = ('user', 'title', 'category', 'certificate_code', 'issued_at')
    search_fields = ('certificate_code', 'user__username', 'title')

@admin.register(QuizQuestion)
class QuizQuestionAdmin(admin.ModelAdmin):
    list_display = ('content', 'question_text', 'correct_option')
    list_filter = ('content__course_id', 'correct_option')

@admin.register(QuizSubmission)
class QuizSubmissionAdmin(admin.ModelAdmin):
    list_display = ('user', 'content', 'score', 'passed', 'submitted_at')
    list_filter = ('passed', 'content__course_id')

@admin.register(SubscriptionPlan)
class SubscriptionPlanAdmin(admin.ModelAdmin):
    list_display = ('tier', 'duration_months', 'price')
    list_filter = ('tier', 'duration_months')

@admin.register(UserSubscription)
class UserSubscriptionAdmin(admin.ModelAdmin):
    list_display = ('user', 'plan', 'start_date', 'end_date', 'is_active')
    list_filter = ('is_active', 'plan__tier')