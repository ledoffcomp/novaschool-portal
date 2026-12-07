from django.contrib import admin
from django_smartbase_admin.admin.admin_base import SBAdmin
from django_smartbase_admin.admin.site import sb_admin_site
from .models import (
    Announcement,
    AttendanceRecord,
    Course,
    Grade,
    Homework,
    HomeworkSubmission,
    Notification,
    PortalProfile,
    Review,
    ScheduleSession,
    Student,
    StudentGroup,
    Subject,
    Subscription,
    Teacher,
    TrialBooking,
    TrialSlot,
)


@admin.register(StudentGroup, site=sb_admin_site)
class StudentGroupAdmin(SBAdmin):
    list_display = ("id", "name")
    search_fields = ("name",)
    fieldsets = ((None, {"fields": ("name",)}),)


@admin.register(Student, site=sb_admin_site)
class StudentAdmin(SBAdmin):
    list_display = ("id", "full_name", "group", "city", "country", "email")
    list_filter = ("group", "country", "city")
    search_fields = ("full_name", "email", "phone")
    fieldsets = (
        ("Основная информация", {"fields": ("full_name", "group", "birth_date")}),
        ("Контакты и адрес", {"fields": ("email", "phone", "city", "country")}),
    )


@admin.register(Subject, site=sb_admin_site)
class SubjectAdmin(SBAdmin):
    list_display = ("id", "name")
    search_fields = ("name",)
    fieldsets = ((None, {"fields": ("name",)}),)


@admin.register(Grade, site=sb_admin_site)
class GradeAdmin(SBAdmin):
    list_display = ("id", "student", "subject", "academic_year", "grade")
    list_filter = ("academic_year", "subject")
    search_fields = ("student__full_name", "subject__name")
    fieldsets = ((None, {"fields": ("student", "subject", "academic_year", "grade")}),)


@admin.register(PortalProfile, site=sb_admin_site)
class PortalProfileAdmin(SBAdmin):
    list_display = ("user", "role")
    list_filter = ("role",)
    search_fields = ("user__username", "user__email")
    fieldsets = ((None, {"fields": ("user", "role")}),)


@admin.register(TrialSlot, site=sb_admin_site)
class TrialSlotAdmin(SBAdmin):
    list_display = ("subject", "starts_at", "ends_at", "teacher", "is_open")
    list_filter = ("subject", "is_open")
    ordering = ("starts_at",)
    fieldsets = (
        (None, {"fields": ("subject", "teacher", "starts_at", "ends_at", "is_open", "created_by")}),
    )


@admin.register(TrialBooking, site=sb_admin_site)
class TrialBookingAdmin(SBAdmin):
    list_display = ("attendee_name", "slot", "booked_by", "status", "booked_at")
    list_filter = ("status", "slot__subject")
    search_fields = ("attendee_name", "booked_by__username")
    fieldsets = ((None, {"fields": ("slot", "booked_by", "attendee_name", "status")}),)


@admin.register(Teacher, site=sb_admin_site)
class TeacherAdmin(SBAdmin):
    list_display = ("id", "full_name", "specialization", "email", "user", "created_at")
    search_fields = ("full_name", "specialization", "email", "user__username")
    fieldsets = ((None, {"fields": ("user", "full_name", "specialization", "avatar_url", "email")}),)


@admin.register(Course, site=sb_admin_site)
class CourseAdmin(SBAdmin):
    list_display = ("id", "title", "category", "level", "price_monthly", "teacher", "is_featured", "is_active")
    list_filter = ("level", "category", "is_featured", "is_active")
    search_fields = ("title", "category", "description")
    fieldsets = (
        ("Основное", {"fields": ("title", "slug", "category", "level", "teacher")}),
        ("Детали и публикация", {"fields": ("description", "duration_text", "price_monthly", "accent_color", "is_featured", "is_active")}),
    )


@admin.register(Review, site=sb_admin_site)
class ReviewAdmin(SBAdmin):
    list_display = ("id", "author_name", "author_role", "course", "rating", "is_published", "created_at")
    list_filter = ("rating", "is_published", "course")
    search_fields = ("author_name", "text")
    fieldsets = ((None, {"fields": ("author_name", "author_role", "avatar_url", "course", "rating", "text", "is_published")}),)


@admin.register(ScheduleSession, site=sb_admin_site)
class ScheduleSessionAdmin(SBAdmin):
    list_display = ("id", "weekday", "start_time", "end_time", "group", "subject", "teacher", "room")
    list_filter = ("weekday", "group", "subject")
    search_fields = ("topic", "room", "group__name", "subject__name")
    fieldsets = ((None, {"fields": ("group", "subject", "teacher", "weekday", "start_time", "end_time", "room", "topic")}),)


@admin.register(AttendanceRecord, site=sb_admin_site)
class AttendanceRecordAdmin(SBAdmin):
    list_display = ("id", "lesson_date", "student", "session", "status", "marked_by")
    list_filter = ("status", "lesson_date", "session__group")
    search_fields = ("student__full_name", "note")
    fieldsets = ((None, {"fields": ("session", "student", "lesson_date", "status", "note", "marked_by")}),)


@admin.register(Homework, site=sb_admin_site)
class HomeworkAdmin(SBAdmin):
    list_display = ("id", "title", "group", "subject", "due_date", "teacher")
    list_filter = ("group", "subject", "due_date")
    search_fields = ("title", "description")
    fieldsets = ((None, {"fields": ("group", "subject", "teacher", "title", "description", "material_url", "due_date")}),)


@admin.register(HomeworkSubmission, site=sb_admin_site)
class HomeworkSubmissionAdmin(SBAdmin):
    list_display = ("id", "homework", "student", "status", "score", "submitted_at")
    list_filter = ("status", "homework__group")
    search_fields = ("student__full_name", "homework__title", "answer_text")
    fieldsets = ((None, {"fields": ("homework", "student", "answer_text", "attachment_url", "status", "score", "teacher_comment")}),)


@admin.register(Announcement, site=sb_admin_site)
class AnnouncementAdmin(SBAdmin):
    list_display = ("id", "title", "audience", "is_pinned", "author", "created_at")
    list_filter = ("audience", "is_pinned")
    search_fields = ("title", "body")
    fieldsets = ((None, {"fields": ("title", "body", "audience", "is_pinned", "author")}),)


@admin.register(Notification, site=sb_admin_site)
class NotificationAdmin(SBAdmin):
    list_display = ("id", "recipient", "title", "is_read", "created_at")
    list_filter = ("is_read",)
    search_fields = ("recipient__username", "title", "message")
    fieldsets = ((None, {"fields": ("recipient", "title", "message", "link", "is_read")}),)


@admin.register(Subscription, site=sb_admin_site)
class SubscriptionAdmin(SBAdmin):
    list_display = ("id", "student", "plan_name", "lessons_remaining", "lessons_total", "amount", "status", "valid_until")
    list_filter = ("status", "course")
    search_fields = ("student__full_name", "plan_name")
    fieldsets = ((None, {"fields": ("student", "course", "plan_name", "lessons_total", "lessons_remaining", "amount", "status", "paid_at", "valid_until")}),)
