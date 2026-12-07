import csv
import json
from datetime import date
from decimal import Decimal
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.db.models import Avg, Count, Exists, OuterRef, Q
from django.http import HttpResponse, HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from .forms import (
    AnnouncementForm,
    GradeForm,
    HomeworkForm,
    HomeworkSubmissionForm,
    RegisterForm,
    ScheduleSessionForm,
    TrialSlotForm,
)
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


def _get_user_role(user):
    if not user.is_authenticated:
        return None
    profile = getattr(user, "portal_profile", None)
    return profile.role if profile else None


def _is_teacher_or_staff(user):
    return user.is_authenticated and (
        user.is_staff or _get_user_role(user) == PortalProfile.TEACHER
    )


def _get_student_for_user(user):
    if not user.is_authenticated or not getattr(user, "email", None):
        return None
    return Student.objects.filter(email__iexact=user.email.strip()).first()


def _can_view_student(user, student):
    if not user.is_authenticated or student is None:
        return False
    if _is_teacher_or_staff(user):
        return True
    profile = getattr(user, "portal_profile", None)
    if not profile:
        return False
    if profile.role == PortalProfile.STUDENT:
        return bool(
            user.email
            and student.email
            and user.email.strip().lower() == student.email.strip().lower()
        )
    if profile.role == PortalProfile.PARENT:
        return profile.linked_student_id == student.id
    return False


def _decorate_trial_slots(slots):
    slots_list = list(slots)
    teacher_avatars = {t.full_name.lower(): t.avatar_url for t in Teacher.objects.all()}
    styles = [
        ("python", "#2563EB", "🐍"),
        ("frontend", "#059669", "🎨"),
        ("математ", "#0284C7", "📐"),
        ("данн", "#7C3AED", "🤖"),
        ("ии", "#7C3AED", "🤖"),
        ("англий", "#0D9488", "🌍"),
        ("unity", "#D97706", "🎮"),
        ("3d", "#D97706", "🎮"),
    ]
    for slot in slots_list:
        subj_l = (slot.subject or "").lower()
        color, icon = "#2563EB", "✨"
        for kw, c, ic in styles:
            if kw in subj_l:
                color, icon = c, ic
                break
        slot.accent_color = color
        slot.icon = icon
        slot.teacher_avatar = teacher_avatars.get((slot.teacher or "").strip().lower(), "")
    return slots_list


def home_view(request):
    """Публичная витрина школы: курсы, преподаватели, отзывы, пробные уроки."""
    courses = Course.objects.filter(is_active=True).select_related("teacher")[:6]
    teachers = Teacher.objects.all()[:6]
    reviews = Review.objects.filter(is_published=True).select_related("course")[:4]
    active_booking_exists = TrialBooking.objects.filter(
        slot=OuterRef("pk"),
        status=TrialBooking.BOOKED,
    )
    upcoming_trials = _decorate_trial_slots(
        TrialSlot.objects.filter(is_open=True, starts_at__gte=timezone.now())
        .annotate(is_taken=Exists(active_booking_exists))
        .filter(is_taken=False)[:4]
    )
    return render(
        request,
        "students/home.html",
        {
            "courses": courses,
            "teachers": teachers,
            "reviews": reviews,
            "upcoming_trials": upcoming_trials,
            "stats": {
                "students_count": Student.objects.count(),
                "courses_count": Course.objects.filter(is_active=True).count(),
                "teachers_count": Teacher.objects.count(),
                "groups_count": StudentGroup.objects.count(),
            },
        },
    )


@login_required
def student_list(request):
    if _is_teacher_or_staff(request.user):
        students_qs = Student.objects.all()
    else:
        profile = getattr(request.user, "portal_profile", None)
        if profile and profile.role == PortalProfile.STUDENT and request.user.email:
            students_qs = Student.objects.filter(email__iexact=request.user.email.strip())
        elif profile and profile.role == PortalProfile.PARENT and profile.linked_student_id:
            students_qs = Student.objects.filter(pk=profile.linked_student_id)
        else:
            students_qs = Student.objects.none()

    students = (
        students_qs.select_related("group")
        .annotate(average_grade=Avg("grade__grade"))
        .order_by("full_name")
    )
    groups = StudentGroup.objects.order_by("name")
    return render(
        request,
        "students/student_list.html",
        {
            "students": students,
            "groups": groups,
            "can_export": _is_teacher_or_staff(request.user),
        },
    )


def student_grades_api(request, student_id):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Требуется авторизация."}, status=401)
    student = get_object_or_404(Student, pk=student_id)
    if not _can_view_student(request.user, student):
        return JsonResponse({"error": "Недостаточно прав для просмотра оценок этого ученика."}, status=403)
    grades_qs = (
        Grade.objects.filter(student=student)
        .select_related("subject")
        .order_by("-academic_year", "subject__name")
    )
    grades_data = [
        {
            "subject": g.subject.name,
            "academic_year": g.academic_year,
            "grade": float(g.grade),
        }
        for g in grades_qs
    ]
    avg_val = (
        round(sum(item["grade"] for item in grades_data) / len(grades_data), 2)
        if grades_data
        else None
    )
    return JsonResponse(
        {
            "student": student.full_name,
            "grades": grades_data,
            "average": avg_val,
        }
    )


@login_required
def export_students_csv(request):
    if not _is_teacher_or_staff(request.user):
        return HttpResponseForbidden("Недостаточно прав для экспорта.")

    students = (
        Student.objects.select_related("group")
        .annotate(average_grade=Avg("grade__grade"))
        .order_by("full_name")
    )
    response = HttpResponse(content_type="text/csv; charset=utf-8-sig")
    response["Content-Disposition"] = 'attachment; filename="students.csv"'

    writer = csv.writer(response)
    writer.writerow(["ФИО", "Email", "Город", "Страна", "Группа", "Средний балл"])
    for s in students:
        writer.writerow(
            [
                s.full_name,
                s.email or "",
                s.city or "",
                s.country or "",
                s.group.name if s.group else "",
                f"{s.average_grade:.2f}" if s.average_grade is not None else "",
            ]
        )
    return response


def trial_list_view(request):
    q = request.GET.get("q", "").strip()
    active_booking_qs = TrialBooking.objects.filter(
        slot=OuterRef("pk"),
        status=TrialBooking.BOOKED,
    )
    slots = TrialSlot.objects.filter(is_open=True).annotate(
        has_active_booking=Exists(active_booking_qs)
    )
    if q:
        slots = slots.filter(Q(subject__icontains=q) | Q(teacher__icontains=q))
    slots = _decorate_trial_slots(slots)

    my_bookings = []
    if request.user.is_authenticated:
        my_bookings = (
            TrialBooking.objects.filter(
                booked_by=request.user,
                status=TrialBooking.BOOKED,
            )
            .select_related("slot")
            .order_by("slot__starts_at")
        )

    return render(
        request,
        "students/trials.html",
        {
            "slots": slots,
            "q": q,
            "my_bookings": my_bookings,
        },
    )


@login_required
@require_POST
def trial_book_view(request, slot_id):
    slot = get_object_or_404(TrialSlot, pk=slot_id, is_open=True)
    attendee_name = (
        request.POST.get("attendee_name", "").strip()
        or request.user.get_full_name()
        or request.user.username
    )
    try:
        TrialBooking.objects.create(
            slot=slot,
            booked_by=request.user,
            attendee_name=attendee_name,
            status=TrialBooking.BOOKED,
        )
    except IntegrityError:
        messages.error(request, "Этот слот уже занят другим участником.")
        return redirect("trial_list")

    if request.user.email:
        send_mail(
            subject=f"Запись на пробный урок: {slot.subject}",
            message=(
                f"Вы записаны на пробный урок «{slot.subject}» "
                f"({slot.starts_at:%d.%m.%Y %H:%M}). Ученик: {attendee_name}."
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[request.user.email],
            fail_silently=True,
        )

    messages.success(request, f"Вы успешно записались на «{slot.subject}».")
    return redirect("trial_list")


@login_required
@require_POST
def trial_cancel_view(request, booking_id):
    booking = get_object_or_404(TrialBooking, pk=booking_id)
    if booking.booked_by != request.user and not request.user.is_staff:
        return HttpResponseForbidden("Недостаточно прав для отмены записи.")

    if booking.status != TrialBooking.CANCELLED:
        booking.status = TrialBooking.CANCELLED
        booking.save(update_fields=["status"])
        messages.info(request, "Запись на пробный урок отменена.")

    next_url = request.POST.get("next") or "cabinet"
    return redirect(next_url)


@login_required
def cabinet_view(request):
    role = _get_user_role(request.user)
    is_teacher = _is_teacher_or_staff(request.user)

    slot_form = TrialSlotForm()
    grade_form = GradeForm()

    if request.method == "POST":
        if not is_teacher:
            return HttpResponseForbidden("Недостаточно прав для выполнения этого действия.")
        action = request.POST.get("action")
        if action == "create_slot":
            slot_form = TrialSlotForm(request.POST)
            if slot_form.is_valid():
                slot = slot_form.save(commit=False)
                slot.created_by = request.user
                slot.save()
                messages.success(request, "Слот пробного урока создан.")
                return redirect("cabinet")
        elif action == "add_grade":
            grade_form = GradeForm(request.POST)
            if grade_form.is_valid():
                grade_form.save()
                messages.success(request, "Оценка выставлена.")
                return redirect("cabinet")

    my_bookings = (
        TrialBooking.objects.filter(booked_by=request.user)
        .select_related("slot")
        .order_by("-booked_at")
    )

    student_record = None
    student_grades = []
    student_avg = None
    if role == PortalProfile.STUDENT and request.user.email:
        student_record = (
            Student.objects.filter(email__iexact=request.user.email)
            .select_related("group")
            .first()
        )
        if student_record:
            student_grades = (
                Grade.objects.filter(student=student_record)
                .select_related("subject")
                .order_by("-academic_year", "subject__name")
            )
            student_avg = student_grades.aggregate(avg=Avg("grade"))["avg"]

    created_slots = []
    recent_grades = []
    if is_teacher:
        created_slots = TrialSlot.objects.filter(
            created_by=request.user
        ).prefetch_related("bookings")
        recent_grades = (
            Grade.objects.select_related("student", "subject")
            .order_by("-id")[:15]
        )

    child_student = None
    child_grades = []
    child_avg = None
    if role == PortalProfile.PARENT:
        profile = getattr(request.user, "portal_profile", None)
        if profile and profile.linked_student_id:
            child_student = (
                Student.objects.filter(pk=profile.linked_student_id)
                .select_related("group")
                .first()
            )
            if child_student:
                child_grades = (
                    Grade.objects.filter(student=child_student)
                    .select_related("subject")
                    .order_by("-academic_year", "subject__name")
                )
                child_avg = child_grades.aggregate(avg=Avg("grade"))["avg"]

    announcements = Announcement.objects.all()[:5]
    notifications = Notification.objects.filter(recipient=request.user)[:8]
    unread_notifications_count = Notification.objects.filter(recipient=request.user, is_read=False).count()

    student_schedule = []
    student_attendance = []
    attendance_rate = None
    student_homeworks = []
    student_subscriptions = []

    target_student = student_record or child_student
    if target_student:
        if target_student.group:
            student_schedule = ScheduleSession.objects.filter(group=target_student.group).select_related("subject", "teacher")
            student_homeworks = Homework.objects.filter(group=target_student.group).select_related("subject")[:6]
        student_attendance = AttendanceRecord.objects.filter(student=target_student).select_related("session__subject")[:8]
        total_att = AttendanceRecord.objects.filter(student=target_student).count()
        if total_att:
            present_att = AttendanceRecord.objects.filter(
                student=target_student,
                status__in=[AttendanceRecord.STATUS_PRESENT, AttendanceRecord.STATUS_LATE],
            ).count()
            attendance_rate = round(present_att * 100 / total_att)
        student_subscriptions = Subscription.objects.filter(student=target_student).select_related("course")

    teacher_pending_submissions = []
    if is_teacher:
        teacher_pending_submissions = HomeworkSubmission.objects.filter(
            status=HomeworkSubmission.STATUS_SUBMITTED
        ).select_related("homework", "student")[:8]

    return render(
        request,
        "students/cabinet.html",
        {
            "role": role,
            "is_teacher_or_staff": is_teacher,
            "my_bookings": my_bookings,
            "student_record": student_record,
            "student_grades": student_grades,
            "student_avg": student_avg,
            "slot_form": slot_form,
            "grade_form": grade_form,
            "created_slots": created_slots,
            "recent_grades": recent_grades,
            "child_q": "",
            "child_student": child_student,
            "child_grades": child_grades,
            "child_avg": child_avg,
            "announcements": announcements,
            "notifications": notifications,
            "unread_notifications_count": unread_notifications_count,
            "student_schedule": student_schedule,
            "student_attendance": student_attendance,
            "attendance_rate": attendance_rate,
            "student_homeworks": student_homeworks,
            "student_subscriptions": student_subscriptions,
            "teacher_pending_submissions": teacher_pending_submissions,
        },
    )


def analytics_view(request):
    students_count = Student.objects.count()
    teachers_count = Teacher.objects.count()
    groups_count = StudentGroup.objects.count()
    subjects_count = Subject.objects.count()
    overall_avg = Grade.objects.aggregate(avg=Avg("grade"))["avg"]
    active_bookings_count = TrialBooking.objects.filter(
        status=TrialBooking.BOOKED
    ).count()

    group_stats = list(
        StudentGroup.objects.annotate(
            students_count=Count("student", distinct=True),
            avg_grade=Avg("student__grade__grade"),
        ).order_by("-avg_grade", "name")
    )

    subject_stats = list(
        Subject.objects.annotate(
            grades_count=Count("grade"),
            avg_grade=Avg("grade__grade"),
        ).order_by("-avg_grade", "name")
    )

    top_students = (
        Student.objects.select_related("group")
        .annotate(average_grade=Avg("grade__grade"))
        .filter(average_grade__isnull=False)
        .order_by("-average_grade", "full_name")[:10]
    )

    att_counts = {
        "present": AttendanceRecord.objects.filter(status=AttendanceRecord.STATUS_PRESENT).count(),
        "late": AttendanceRecord.objects.filter(status=AttendanceRecord.STATUS_LATE).count(),
        "absent": AttendanceRecord.objects.filter(status=AttendanceRecord.STATUS_ABSENT).count(),
        "excused": AttendanceRecord.objects.filter(status=AttendanceRecord.STATUS_EXCUSED).count(),
    }

    chart_data = {
        "groups": {
            "labels": [g.name for g in group_stats[:8]],
            "values": [round(float(g.avg_grade), 2) if g.avg_grade else 0 for g in group_stats[:8]],
        },
        "subjects": {
            "labels": [s.name for s in subject_stats[:8]],
            "values": [round(float(s.avg_grade), 2) if s.avg_grade else 0 for s in subject_stats[:8]],
        },
        "attendance": att_counts,
    }

    return render(
        request,
        "students/analytics.html",
        {
            "students_count": students_count,
            "teachers_count": teachers_count,
            "groups_count": groups_count,
            "subjects_count": subjects_count,
            "overall_avg": overall_avg,
            "active_bookings_count": active_bookings_count,
            "group_stats": group_stats,
            "subject_stats": subject_stats,
            "top_students": top_students,
            "chart_data_json": json.dumps(chart_data, ensure_ascii=False),
        },
    )


@login_required
def schedule_view(request):
    is_teacher = _is_teacher_or_staff(request.user)
    group_id = request.GET.get("group", "").strip()
    groups = StudentGroup.objects.order_by("name")

    session_form = ScheduleSessionForm(request.POST or None)
    if request.method == "POST" and is_teacher and session_form.is_valid():
        sess = session_form.save(commit=False)
        sess.teacher = getattr(request.user, "teacher_profile", None)
        sess.save()
        messages.success(request, "Занятие добавлено в расписание.")
        return redirect("schedule")

    sessions = ScheduleSession.objects.select_related("group", "subject", "teacher")
    if group_id.isdigit():
        sessions = sessions.filter(group_id=int(group_id))

    days = []
    for wd_num, wd_label in ScheduleSession.WEEKDAY_CHOICES:
        day_sessions = [s for s in sessions if s.weekday == wd_num]
        if day_sessions:
            days.append({"num": wd_num, "label": wd_label, "sessions": day_sessions})

    students = Student.objects.select_related("group").order_by("full_name")[:60]
    recent_attendance = AttendanceRecord.objects.select_related(
        "student", "session__subject", "session__group"
    )[:15]

    return render(
        request,
        "students/schedule.html",
        {
            "days": days,
            "sessions": sessions,
            "groups": groups,
            "selected_group": group_id,
            "is_teacher_or_staff": is_teacher,
            "session_form": session_form,
            "students": students,
            "recent_attendance": recent_attendance,
            "today_iso": date.today().isoformat(),
            "attendance_choices": AttendanceRecord.STATUS_CHOICES,
        },
    )


@login_required
@require_POST
def mark_attendance_view(request):
    if not _is_teacher_or_staff(request.user):
        return HttpResponseForbidden("Только преподаватели и администраторы могут отмечать посещаемость.")

    session_id = request.POST.get("session_id")
    student_id = request.POST.get("student_id")
    lesson_date = request.POST.get("lesson_date") or date.today().isoformat()
    status = request.POST.get("status", AttendanceRecord.STATUS_PRESENT)
    note = request.POST.get("note", "").strip()

    session = get_object_or_404(ScheduleSession, pk=session_id)
    student = get_object_or_404(Student, pk=student_id)
    AttendanceRecord.objects.update_or_create(
        session=session,
        student=student,
        lesson_date=lesson_date,
        defaults={
            "status": status,
            "note": note,
            "marked_by": request.user,
        },
    )
    messages.success(request, f"Посещаемость для {student.full_name} сохранена.")
    return redirect("schedule")


@login_required
def homework_list_view(request):
    is_teacher = _is_teacher_or_staff(request.user)
    role = _get_user_role(request.user)
    group_id = request.GET.get("group", "").strip()
    groups = StudentGroup.objects.order_by("name")

    hw_form = HomeworkForm(request.POST or None)
    if request.method == "POST" and is_teacher and hw_form.is_valid():
        hw = hw_form.save(commit=False)
        hw.teacher = getattr(request.user, "teacher_profile", None)
        hw.save()
        messages.success(request, f"Домашнее задание «{hw.title}» опубликовано.")
        return redirect("homework_list")

    homeworks = Homework.objects.select_related("group", "subject", "teacher").prefetch_related(
        "submissions__student"
    )
    if group_id.isdigit():
        homeworks = homeworks.filter(group_id=int(group_id))

    student_record = None
    if role == PortalProfile.STUDENT and request.user.email:
        student_record = Student.objects.filter(email__iexact=request.user.email).first()

    submission_form = HomeworkSubmissionForm()
    return render(
        request,
        "students/homework.html",
        {
            "homeworks": homeworks,
            "groups": groups,
            "selected_group": group_id,
            "is_teacher_or_staff": is_teacher,
            "hw_form": hw_form,
            "submission_form": submission_form,
            "student_record": student_record,
        },
    )


@login_required
@require_POST
def homework_submit_view(request, hw_id):
    hw = get_object_or_404(Homework, pk=hw_id)
    student = _get_student_for_user(request.user)
    if not student:
        return HttpResponseForbidden("Профиль ученика не привязан к вашей учётной записи.")

    form = HomeworkSubmissionForm(request.POST)
    if form.is_valid():
        HomeworkSubmission.objects.update_or_create(
            homework=hw,
            student=student,
            defaults={
                "answer_text": form.cleaned_data["answer_text"],
                "attachment_url": form.cleaned_data["attachment_url"],
                "status": HomeworkSubmission.STATUS_SUBMITTED,
            },
        )
        messages.success(request, f"Ответ на «{hw.title}» отправлен на проверку.")
    return redirect("homework_list")


@login_required
@require_POST
def homework_review_view(request, sub_id):
    if not _is_teacher_or_staff(request.user):
        return HttpResponseForbidden("Только преподаватели могут проверять ДЗ.")
    sub = get_object_or_404(HomeworkSubmission, pk=sub_id)
    score_raw = request.POST.get("score", "").strip()
    comment = request.POST.get("teacher_comment", "").strip()
    status = request.POST.get("status", HomeworkSubmission.STATUS_REVIEWED)
    if score_raw:
        try:
            sub.score = Decimal(score_raw.replace(",", "."))
        except Exception:
            pass
    sub.teacher_comment = comment
    sub.status = status
    sub.reviewed_at = timezone.now()
    sub.save()
    messages.success(request, f"Работа ученика {sub.student.full_name} проверена.")
    return redirect("homework_list")


@login_required
@require_POST
def mark_notifications_read(request):
    Notification.objects.filter(recipient=request.user, is_read=False).update(is_read=True)
    return JsonResponse({"ok": True})


def register_view(request):
    if request.user.is_authenticated:
        return redirect("student_list")

    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            user = form.save(commit=False)
            email = form.cleaned_data["email"]
            full_name = form.cleaned_data["full_name"].strip()
            role = form.cleaned_data["role"]
            if role == PortalProfile.TEACHER and not getattr(settings, "ALLOW_DEMO_SELF_TEACHER_REGISTRATION", False):
                return HttpResponseForbidden("Самостоятельная регистрация преподавателя отключена.")
            user.email = email
            user.save()

            PortalProfile.objects.create(user=user, role=role)
            if role == PortalProfile.STUDENT:
                Student.objects.create(full_name=full_name, email=email)
            elif role == PortalProfile.TEACHER:
                Teacher.objects.create(user=user, full_name=full_name, email=email)

        send_mail(
            subject="Добро пожаловать на портал студентов",
            message=f"Здравствуйте, {full_name}! Вы успешно зарегистрировались на портале.",
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[email],
            fail_silently=True,
        )

        login(request, user)
        return redirect("student_list")

    return render(request, "students/register.html", {"form": form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect("student_list")

    form = AuthenticationForm(request, data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        login(request, form.get_user())
        return redirect("student_list")

    return render(request, "students/login.html", {"form": form})


def logout_view(request):
    if request.method == "POST":
        logout(request)
    return redirect("home")
