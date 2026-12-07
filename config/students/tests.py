from datetime import timedelta
from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from .models import Grade, PortalProfile, Student, StudentGroup, Subject, Teacher, TrialBooking, TrialSlot

User = get_user_model()


class PortalSmokeTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        with connection.schema_editor() as schema_editor:
            for model in (StudentGroup, Student, Subject, Grade):
                if model._meta.db_table not in connection.introspection.table_names():
                    schema_editor.create_model(model)
    def test_register_teacher_creates_profile_and_teacher(self):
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
        self.assertEqual(resp.status_code, 302)
        user = User.objects.get(username="teacher1")
        self.assertEqual(user.portal_profile.role, PortalProfile.TEACHER)
        self.assertTrue(Teacher.objects.filter(user=user).exists())

    def test_cabinet_requires_login(self):
        resp = self.client.get(reverse("cabinet"))
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/login/", resp.url)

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
        # Главная витрина доступна всем
        resp_home = self.client.get(reverse("home"))
        self.assertEqual(resp_home.status_code, 200)

        # Реестр, расписание и ДЗ требуют авторизации
        self.assertEqual(self.client.get(reverse("student_list")).status_code, 302)
        self.assertEqual(self.client.get(reverse("schedule")).status_code, 302)
        self.assertEqual(self.client.get(reverse("homework_list")).status_code, 302)

        # Авторизованный пользователь открывает все разделы без ошибок
        user = User.objects.create_user(username="stud1", password="Password123!")
        PortalProfile.objects.create(user=user, role=PortalProfile.STUDENT)
        self.client.force_login(user)

        for route in ["student_list", "schedule", "homework_list", "cabinet", "analytics", "trial_list"]:
            resp = self.client.get(reverse(route))
            self.assertEqual(resp.status_code, 200, f"Route {route} failed")
