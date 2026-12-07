from django.db.models import Avg
from django.template.response import TemplateResponse
from django_smartbase_admin.engine.actions import sbadmin_action
from django_smartbase_admin.engine.configuration import (
    SBAdminConfigurationBase,
    SBAdminRoleConfiguration,
)
from django_smartbase_admin.engine.menu_item import SBAdminMenuItem
from django_smartbase_admin.views.dashboard_view import SBAdminDashboardView


class PortalDashboardView(SBAdminDashboardView):
    @sbadmin_action
    def dashboard(self, request, modifier, object_id=None):
        from students.models import (
            Grade,
            Student,
            StudentGroup,
            Subject,
            Teacher,
            TrialBooking,
        )

        context = self.get_global_context(request)
        context["title"] = self.get_title()
        context["students_count"] = Student.objects.count()
        context["teachers_count"] = Teacher.objects.count()
        context["groups_count"] = StudentGroup.objects.count()
        context["subjects_count"] = Subject.objects.count()
        context["avg_grade"] = Grade.objects.aggregate(avg=Avg("grade"))["avg"]
        context["bookings_count"] = TrialBooking.objects.filter(
            status=TrialBooking.BOOKED
        ).count()
        context["top_students"] = (
            Student.objects.select_related("group")
            .annotate(avg_grade=Avg("grade__grade"))
            .filter(avg_grade__isnull=False)
            .order_by("-avg_grade")[:5]
        )
        return TemplateResponse(
            request,
            "students/admin_dashboard.html",
            context=context,
        )


config = SBAdminRoleConfiguration(
    default_view=SBAdminMenuItem(view_id="dashboard", label="Панель управления"),
    menu_items=[
        SBAdminMenuItem(view_id="dashboard", label="Панель управления", icon="All-application"),
        SBAdminMenuItem(view_id="students_student", label="Студенты"),
        SBAdminMenuItem(view_id="students_studentgroup", label="Группы студентов"),
        SBAdminMenuItem(view_id="students_subject", label="Предметы"),
        SBAdminMenuItem(view_id="students_grade", label="Оценки"),
        SBAdminMenuItem(view_id="students_teacher", label="Преподаватели"),
        SBAdminMenuItem(view_id="students_portalprofile", label="Профили портала"),
        SBAdminMenuItem(view_id="students_trialslot", label="Слоты пробных уроков"),
        SBAdminMenuItem(view_id="students_trialbooking", label="Записи на пробные уроки"),
    ],
    registered_views=[
        PortalDashboardView(title="Панель управления"),
    ],
)


class SBAdminConfiguration(SBAdminConfigurationBase):
    def get_configuration_for_roles(self, user_roles):
        return config
