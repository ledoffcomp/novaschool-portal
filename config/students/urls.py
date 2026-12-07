from django.urls import path
from . import views

urlpatterns = [
    path("", views.home_view, name="home"),
    path("students/", views.student_list, name="student_list"),
    path("api/students/<int:student_id>/grades/", views.student_grades_api, name="student_grades_api"),
    path("api/notifications/read/", views.mark_notifications_read, name="mark_notifications_read"),
    path("export/csv/", views.export_students_csv, name="export_students_csv"),
    path("trials/", views.trial_list_view, name="trial_list"),
    path("trials/<int:slot_id>/book/", views.trial_book_view, name="trial_book"),
    path("trials/bookings/<int:booking_id>/cancel/", views.trial_cancel_view, name="trial_cancel"),
    path("schedule/", views.schedule_view, name="schedule"),
    path("schedule/attendance/", views.mark_attendance_view, name="mark_attendance"),
    path("homework/", views.homework_list_view, name="homework_list"),
    path("homework/<int:hw_id>/submit/", views.homework_submit_view, name="homework_submit"),
    path("homework/submissions/<int:sub_id>/review/", views.homework_review_view, name="homework_review"),
    path("cabinet/", views.cabinet_view, name="cabinet"),
    path("analytics/", views.analytics_view, name="analytics"),
    path("register/", views.register_view, name="register"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
]
