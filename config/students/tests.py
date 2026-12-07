from datetime import timedelta
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from .models import (
    Grade,
    Homework,
    HomeworkSubmission,
    PortalProfile,
    Student,
    StudentGroup,
    Subject,
    Teacher,
    TrialBooking,
    TrialSlot,
)

User = get_user_model()


class PortalSmokeTests(TestCase):
    @classmethod
    def setUpClass(cls):
        connection.disable_constraint_checking()
        try:
            with connection.schema_editor(atomic=False) as schema_editor:
                for model in (StudentGroup, Student, Subject, Grade):
                    if model._meta.db_table not in connection.introspection.table_names():
                        schema_editor.create_model(model)
        finally:
            connection.enable_constraint_checking()
        super().setUpClass()

    def test_register_teacher_blocked_by_default(self):
        resp = self.client.post(
            reverse("register"),
            {
                "username": "teacher1",
                "full_name": "Иванов Пётр",
                "email": "teacher1@example.com",
                "role": PortalProfile.TEACHER,
                "password1": "secret123",
                "password2": "secret123",
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(User.objects.filter(username="teacher1").exists())
        self.assertFalse(Teacher.objects.filter(email="teacher1@example.com").exists())

    def test_register_student_creates_profile_and_student(self):
        resp = self.client.post(
            reverse("register"),
            {
                "username": "student_reg",
                "full_name": "Сидоров Алексей",
                "email": "student_reg@example.com",
                "role": PortalProfile.STUDENT,
                "password1": "secret123",
                "password2": "secret123",
            },
        )
        self.assertEqual(resp.status_code, 302)
        user = User.objects.get(username="student_reg")
        self.assertEqual(user.portal_profile.role, PortalProfile.STUDENT)
        self.assertTrue(Student.objects.filter(email="student_reg@example.com").exists())

    def test_cabinet_requires_login(self):
        resp = self.client.get(reverse("cabinet"))
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/login/", resp.url)

    def test_student_cannot_add_grade_in_cabinet(self):
        student_user = User.objects.create_user(username="s_grade", email="sg@example.com", password="p2")
        PortalProfile.objects.create(user=student_user, role=PortalProfile.STUDENT)
        student = Student.objects.create(full_name="Тест Ученик", email="sg@example.com")
        subject = Subject.objects.create(name="Алгебра")

        self.client.force_login(student_user)
        resp = self.client.post(
            reverse("cabinet"),
            {
                "action": "add_grade",
                "student": student.id,
                "subject": subject.id,
                "academic_year": "2025/2026",
                "grade": "5.00",
            },
        )
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(Grade.objects.count(), 0)

    def test_student_grades_api_requires_login(self):
        student = Student.objects.create(full_name="Анонимный Тест", email="anon@example.com")
        resp = self.client.get(reverse("student_grades_api", args=[student.id]))
        self.assertEqual(resp.status_code, 401)

    def test_student_grades_api_allows_owner_and_blocks_other_student(self):
        u1 = User.objects.create_user(username="st1", email="st1@example.com", password="p1")
        PortalProfile.objects.create(user=u1, role=PortalProfile.STUDENT)
        s1 = Student.objects.create(full_name="Ученик 1", email="st1@example.com")
        s2 = Student.objects.create(full_name="Ученик 2", email="st2@example.com")
        subj = Subject.objects.create(name="Физика")
        Grade.objects.create(student=s1, subject=subj, academic_year="2025/2026", grade=Decimal("4.50"))
        Grade.objects.create(student=s2, subject=subj, academic_year="2025/2026", grade=Decimal("5.00"))

        self.client.force_login(u1)
        own_resp = self.client.get(reverse("student_grades_api", args=[s1.id]))
        self.assertEqual(own_resp.status_code, 200)

        other_resp = self.client.get(reverse("student_grades_api", args=[s2.id]))
        self.assertEqual(other_resp.status_code, 403)

    def test_parent_sees_only_linked_child_grades(self):
        child = Student.objects.create(full_name="Мой Ребёнок", email="child@example.com")
        stranger = Student.objects.create(full_name="Чужой Ребёнок", email="stranger@example.com")
        parent_user = User.objects.create_user(username="parent1", email="parent1@example.com", password="p1")
        PortalProfile.objects.create(user=parent_user, role=PortalProfile.PARENT, linked_student=child)

        self.client.force_login(parent_user)
        self.assertEqual(self.client.get(reverse("student_grades_api", args=[child.id])).status_code, 200)
        self.assertEqual(self.client.get(reverse("student_grades_api", args=[stranger.id])).status_code, 403)

        cab_resp = self.client.get(reverse("cabinet") + "?child_q=Чужой")
        self.assertEqual(cab_resp.status_code, 200)
        self.assertNotContains(cab_resp, "Чужой Ребёнок")

    def test_teacher_can_view_any_student_grades(self):
        teacher_user = User.objects.create_user(username="teach1", email="teach1@example.com", password="p1")
        PortalProfile.objects.create(user=teacher_user, role=PortalProfile.TEACHER)
        s = Student.objects.create(full_name="Любой Ученик", email="any@example.com")

        self.client.force_login(teacher_user)
        resp = self.client.get(reverse("student_grades_api", args=[s.id]))
        self.assertEqual(resp.status_code, 200)

    def test_homework_submit_blocks_unlinked_user(self):
        other_student = Student.objects.create(full_name="Чужой Ученик", email="other@example.com")
        unlinked_user = User.objects.create_user(username="unlinked", email="nobody@example.com", password="p1")
        PortalProfile.objects.create(user=unlinked_user, role=PortalProfile.STUDENT)
        group = StudentGroup.objects.create(name="Python-1")
        subj = Subject.objects.create(name="Python")
        hw = Homework.objects.create(
            group=group,
            subject=subj,
            title="ДЗ 1",
            due_date=timezone.localdate() + timedelta(days=3),
        )

        self.client.force_login(unlinked_user)
        resp = self.client.post(
            reverse("homework_submit", args=[hw.id]),
            {"answer_text": "Ответ"},
        )
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(HomeworkSubmission.objects.filter(student=other_student).count(), 0)

    def test_trial_booking_and_cancel_flow(self):
        teacher_user = User.objects.create_user(username="t2", password="p2")
        student_user = User.objects.create_user(username="s2", password="p2")
        PortalProfile.objects.create(user=student_user, role=PortalProfile.STUDENT)

        now = timezone.now()
        slot = TrialSlot.objects.create(
            starts_at=now + timedelta(days=1),
            ends_at=now + timedelta(days=1, hours=1),
            subject="Математика",
            teacher="Петров",
            is_open=True,
            created_by=teacher_user,
        )

        self.client.login(username="s2", password="p2")
        resp = self.client.post(
            reverse("trial_book", args=[slot.id]),
            {"attendee_name": "Алексей"},
        )
        self.assertEqual(resp.status_code, 302)
        booking = TrialBooking.objects.get(slot=slot, booked_by=student_user)
        self.assertEqual(booking.status, TrialBooking.BOOKED)

        resp_cancel = self.client.post(
            reverse("trial_cancel", args=[booking.id]),
            {"next": "trial_list"},
        )
        self.assertEqual(resp_cancel.status_code, 302)
        booking.refresh_from_db()
        self.assertEqual(booking.status, TrialBooking.CANCELLED)

    def test_public_home_and_protected_routes(self):
        resp_home = self.client.get(reverse("home"))
        self.assertEqual(resp_home.status_code, 200)

        self.assertEqual(self.client.get(reverse("student_list")).status_code, 302)
        self.assertEqual(self.client.get(reverse("schedule")).status_code, 302)
        self.assertEqual(self.client.get(reverse("homework_list")).status_code, 302)

        user = User.objects.create_user(username="stud1", password="Password123!")
        PortalProfile.objects.create(user=user, role=PortalProfile.STUDENT)
        self.client.force_login(user)

        for route in ["student_list", "schedule", "homework_list", "cabinet", "analytics", "trial_list"]:
            resp = self.client.get(reverse(route))
            self.assertEqual(resp.status_code, 200, f"Route {route} failed")
