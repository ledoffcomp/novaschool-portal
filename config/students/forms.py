from django import forms
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from .models import (
    Announcement,
    Grade,
    Homework,
    HomeworkSubmission,
    PortalProfile,
    ScheduleSession,
    Student,
    Teacher,
    TrialSlot,
)

User = get_user_model()


class RegisterForm(UserCreationForm):
    full_name = forms.CharField(max_length=200, label="ФИО")
    email = forms.EmailField(required=True, label="Email")
    role = forms.ChoiceField(choices=PortalProfile.PUBLIC_ROLE_CHOICES, label="Роль")

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "full_name", "email", "role", "password1", "password2")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        allow_teacher = getattr(settings, "ALLOW_DEMO_SELF_TEACHER_REGISTRATION", False)
        self.fields["role"].choices = (
            PortalProfile.ROLE_CHOICES if allow_teacher else PortalProfile.PUBLIC_ROLE_CHOICES
        )

    def clean_role(self):
        role = self.cleaned_data["role"]
        allow_teacher = getattr(settings, "ALLOW_DEMO_SELF_TEACHER_REGISTRATION", False)
        if role == PortalProfile.TEACHER and not allow_teacher:
            raise forms.ValidationError(
                "Самостоятельная регистрация преподавателя отключена. Обратитесь к администратору школы."
            )
        return role

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if (
            User.objects.filter(email__iexact=email).exists()
            or Student.objects.filter(email__iexact=email).exists()
            or Teacher.objects.filter(email__iexact=email).exists()
        ):
            raise forms.ValidationError("Пользователь с таким email уже зарегистрирован.")
        return email



class TrialSlotForm(forms.ModelForm):
    class Meta:
        model = TrialSlot
        fields = ("subject", "teacher", "starts_at", "ends_at", "is_open")
        widgets = {
            "starts_at": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "ends_at": forms.DateTimeInput(attrs={"type": "datetime-local"}),
        }


class GradeForm(forms.ModelForm):
    academic_year = forms.CharField(
        max_length=20,
        initial="2025/2026",
        label="Учебный год",
    )

    class Meta:
        model = Grade
        fields = ("student", "subject", "academic_year", "grade")


class ScheduleSessionForm(forms.ModelForm):
    class Meta:
        model = ScheduleSession
        fields = ("group", "subject", "weekday", "start_time", "end_time", "room", "topic")
        widgets = {
            "start_time": forms.TimeInput(attrs={"type": "time"}),
            "end_time": forms.TimeInput(attrs={"type": "time"}),
        }


class HomeworkForm(forms.ModelForm):
    class Meta:
        model = Homework
        fields = ("group", "subject", "title", "description", "material_url", "due_date")
        widgets = {
            "due_date": forms.DateInput(attrs={"type": "date"}),
            "description": forms.Textarea(attrs={"rows": 3}),
        }


class HomeworkSubmissionForm(forms.ModelForm):
    class Meta:
        model = HomeworkSubmission
        fields = ("answer_text", "attachment_url")
        widgets = {
            "answer_text": forms.Textarea(attrs={"rows": 3, "placeholder": "Опишите решение или прикрепите ссылку ниже..."}),
        }


class AnnouncementForm(forms.ModelForm):
    class Meta:
        model = Announcement
        fields = ("title", "body", "audience", "is_pinned")
        widgets = {
            "body": forms.Textarea(attrs={"rows": 3}),
        }
