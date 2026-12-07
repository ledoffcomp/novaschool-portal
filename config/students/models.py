from django.conf import settings
from django.db import models
from django.db.models import Q

class StudentGroup(models.Model):
    id = models.AutoField(primary_key=True)
    name = models.TextField(unique=True, verbose_name="Название")

    class Meta:
        managed = False
        db_table = "student_groups"
        verbose_name = "Группа студентов"
        verbose_name_plural = "Группы студентов"

    def __str__(self):
        return self.name


class Student(models.Model):
    id = models.AutoField(primary_key=True)
    full_name = models.TextField(verbose_name="ФИО")
    city = models.TextField(null=True, blank=True, verbose_name="Город")
    country = models.TextField(null=True, blank=True, verbose_name="Страна")
    birth_date = models.DateField(null=True, blank=True, verbose_name="Дата рождения")
    email = models.TextField(null=True, blank=True, unique=True, verbose_name="Email")
    phone = models.TextField(null=True, blank=True, verbose_name="Телефон")

    group = models.ForeignKey(
        StudentGroup,
        on_delete=models.DO_NOTHING,
        db_column="group_id",
        null=True,
        blank=True,
        verbose_name="Группа",
    )

    class Meta:
        managed = False
        db_table = "students"
        verbose_name = "Студент"
        verbose_name_plural = "Студенты"

    def __str__(self):
        return self.full_name


class Subject(models.Model):
    id = models.AutoField(primary_key=True)
    name = models.TextField(unique=True, verbose_name="Название")

    class Meta:
        managed = False
        db_table = "subjects"
        verbose_name = "Предмет"
        verbose_name_plural = "Предметы"

    def __str__(self):
        return self.name


class Grade(models.Model):
    id = models.AutoField(primary_key=True)

    student = models.ForeignKey(
        Student,
        on_delete=models.DO_NOTHING,
        db_column="student_id",
        verbose_name="Студент",
    )
    subject = models.ForeignKey(
        "Subject",
        on_delete=models.DO_NOTHING,
        db_column="subject_id",
        verbose_name="Предмет",
    )

    academic_year = models.TextField(verbose_name="Учебный год")
    grade = models.DecimalField(max_digits=5, decimal_places=2, verbose_name="Оценка")

    class Meta:
        managed = False
        db_table = "grades"
        verbose_name = "Оценка"
        verbose_name_plural = "Оценки"

    def __str__(self):
        return f"{self.student} — {self.subject} ({self.academic_year}): {self.grade}"


class PortalProfile(models.Model):
    STUDENT = "student"
    PARENT = "parent"
    TEACHER = "teacher"
    ROLE_CHOICES = [
        (STUDENT, "Ученик"),
        (PARENT, "Родитель"),
        (TEACHER, "Преподаватель"),
    ]
    PUBLIC_ROLE_CHOICES = [
        (STUDENT, "Ученик"),
        (PARENT, "Родитель"),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="portal_profile",
        verbose_name="Пользователь",
    )
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, verbose_name="Роль")
    linked_student = models.ForeignKey(
        Student,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        db_constraint=False,
        related_name="parent_profiles",
        verbose_name="Привязанный ученик",
    )

    class Meta:
        verbose_name = "Профиль портала"
        verbose_name_plural = "Профили портала"

    def __str__(self):
        return f"{self.user.username} — {self.get_role_display()}"


class TrialSlot(models.Model):
    starts_at = models.DateTimeField(verbose_name="Начало")
    ends_at = models.DateTimeField(verbose_name="Окончание")
    subject = models.CharField(max_length=150, verbose_name="Предмет")
    teacher = models.CharField(
        max_length=150,
        blank=True,
        verbose_name="Преподаватель",
    )
    is_open = models.BooleanField(default=True, verbose_name="Открыт для записи")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_trial_slots",
        verbose_name="Создал",
    )

    class Meta:
        ordering = ["starts_at"]
        verbose_name = "Слот пробного урока"
        verbose_name_plural = "Слоты пробных уроков"

    def __str__(self):
        return f"{self.subject}: {self.starts_at:%d.%m.%Y %H:%M}"


class TrialBooking(models.Model):
    BOOKED = "booked"
    CANCELLED = "cancelled"
    STATUS_CHOICES = [
        (BOOKED, "Записан"),
        (CANCELLED, "Отменён"),
    ]

    slot = models.ForeignKey(
        TrialSlot,
        on_delete=models.PROTECT,
        related_name="bookings",
        verbose_name="Слот",
    )
    booked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="trial_bookings",
        verbose_name="Записал",
    )
    attendee_name = models.CharField(
        max_length=200,
        verbose_name="Имя ученика, который придёт",
    )
    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default=BOOKED,
        verbose_name="Статус",
    )
    booked_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата записи")

    class Meta:
        ordering = ["slot__starts_at"]
        verbose_name = "Запись на пробный урок"
        verbose_name_plural = "Записи на пробные уроки"
        constraints = [
            models.UniqueConstraint(
                fields=["slot"],
                condition=Q(status="booked"),
                name="one_active_booking_per_trial_slot",
            )
        ]

    def __str__(self):
        return f"{self.attendee_name} — {self.slot}"


class Teacher(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="teacher_profile",
        verbose_name="Пользователь",
    )
    full_name = models.CharField(max_length=200, verbose_name="ФИО")
    email = models.EmailField(unique=True, verbose_name="Email")
    specialization = models.CharField(max_length=160, blank=True, verbose_name="Специализация")
    avatar_url = models.CharField(max_length=300, blank=True, verbose_name="Фото (URL или /static/...)")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")

    class Meta:
        db_table = "teachers"
        ordering = ["full_name"]
        verbose_name = "Преподаватель"
        verbose_name_plural = "Преподаватели"

    def __str__(self):
        return self.full_name


class Course(models.Model):
    LEVEL_BEGINNER = "beginner"
    LEVEL_INTERMEDIATE = "intermediate"
    LEVEL_ADVANCED = "advanced"
    LEVEL_CHOICES = [
        (LEVEL_BEGINNER, "Начальный"),
        (LEVEL_INTERMEDIATE, "Базовый / Средний"),
        (LEVEL_ADVANCED, "Продвинутый"),
    ]

    title = models.CharField(max_length=180, verbose_name="Название курса")
    slug = models.SlugField(max_length=180, unique=True, verbose_name="Слаг")
    category = models.CharField(max_length=100, verbose_name="Направление")
    level = models.CharField(
        max_length=20,
        choices=LEVEL_CHOICES,
        default=LEVEL_BEGINNER,
        verbose_name="Уровень",
    )
    description = models.TextField(verbose_name="Описание")
    duration_text = models.CharField(max_length=80, default="3 месяца", verbose_name="Длительность")
    price_monthly = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Цена в месяц (₽)")
    teacher = models.ForeignKey(
        "Teacher",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="courses",
        verbose_name="Преподаватель",
    )
    accent_color = models.CharField(max_length=20, default="#2563EB", verbose_name="Цвет акцента")
    is_featured = models.BooleanField(default=True, verbose_name="Показывать на главной")
    is_active = models.BooleanField(default=True, verbose_name="Активен")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Создан")

    class Meta:
        ordering = ["-is_featured", "title"]
        verbose_name = "Курс"
        verbose_name_plural = "Курсы"

    def __str__(self):
        return self.title


class Review(models.Model):
    author_name = models.CharField(max_length=150, verbose_name="Автор")
    author_role = models.CharField(max_length=150, default="Родитель ученика", verbose_name="Роль автора")
    avatar_url = models.CharField(max_length=300, blank=True, verbose_name="Фото автора (URL или /static/...)")
    course = models.ForeignKey(
        Course,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviews",
        verbose_name="Курс",
    )
    rating = models.PositiveSmallIntegerField(default=5, verbose_name="Оценка (1–5)")
    text = models.TextField(verbose_name="Текст отзыва")
    is_published = models.BooleanField(default=True, verbose_name="Опубликован")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата")

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Отзыв"
        verbose_name_plural = "Отзывы"

    def __str__(self):
        return f"{self.author_name} ({self.rating}/5)"


class ScheduleSession(models.Model):
    WEEKDAY_CHOICES = [
        (0, "Понедельник"),
        (1, "Вторник"),
        (2, "Среда"),
        (3, "Четверг"),
        (4, "Пятница"),
        (5, "Суббота"),
        (6, "Воскресенье"),
    ]

    group = models.ForeignKey(
        StudentGroup,
        on_delete=models.DO_NOTHING,
        db_constraint=False,
        related_name="schedule_sessions",
        verbose_name="Группа",
    )
    subject = models.ForeignKey(
        "Subject",
        on_delete=models.DO_NOTHING,
        db_constraint=False,
        related_name="schedule_sessions",
        verbose_name="Предмет",
    )
    teacher = models.ForeignKey(
        "Teacher",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="schedule_sessions",
        verbose_name="Преподаватель",
    )
    weekday = models.PositiveSmallIntegerField(choices=WEEKDAY_CHOICES, verbose_name="День недели")
    start_time = models.TimeField(verbose_name="Начало")
    end_time = models.TimeField(verbose_name="Окончание")
    room = models.CharField(max_length=120, default="Ауд. 204", verbose_name="Кабинет / ссылка")
    topic = models.CharField(max_length=200, blank=True, verbose_name="Тема занятия")

    class Meta:
        ordering = ["weekday", "start_time"]
        verbose_name = "Занятие в расписании"
        verbose_name_plural = "Расписание занятий"

    def __str__(self):
        return f"{self.get_weekday_display()} {self.start_time:%H:%M} — {self.subject} ({self.group})"


class AttendanceRecord(models.Model):
    STATUS_PRESENT = "present"
    STATUS_LATE = "late"
    STATUS_ABSENT = "absent"
    STATUS_EXCUSED = "excused"
    STATUS_CHOICES = [
        (STATUS_PRESENT, "Присутствовал"),
        (STATUS_LATE, "Опоздал"),
        (STATUS_ABSENT, "Отсутствовал"),
        (STATUS_EXCUSED, "Уважительная причина"),
    ]

    session = models.ForeignKey(
        ScheduleSession,
        on_delete=models.CASCADE,
        related_name="attendance_records",
        verbose_name="Занятие",
    )
    student = models.ForeignKey(
        Student,
        on_delete=models.DO_NOTHING,
        db_constraint=False,
        related_name="attendance_records",
        verbose_name="Студент",
    )
    lesson_date = models.DateField(verbose_name="Дата занятия")
    status = models.CharField(
        max_length=12,
        choices=STATUS_CHOICES,
        default=STATUS_PRESENT,
        verbose_name="Статус",
    )
    note = models.CharField(max_length=255, blank=True, verbose_name="Примечание")
    marked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="marked_attendance",
        verbose_name="Отметил",
    )

    class Meta:
        ordering = ["-lesson_date", "student__full_name"]
        verbose_name = "Запись посещаемости"
        verbose_name_plural = "Журнал посещаемости"
        constraints = [
            models.UniqueConstraint(
                fields=["session", "student", "lesson_date"],
                name="unique_attendance_per_session_student_date",
            )
        ]

    def __str__(self):
        return f"{self.student} — {self.lesson_date:%d.%m.%Y}: {self.get_status_display()}"


class Homework(models.Model):
    group = models.ForeignKey(
        StudentGroup,
        on_delete=models.DO_NOTHING,
        db_constraint=False,
        related_name="homeworks",
        verbose_name="Группа",
    )
    subject = models.ForeignKey(
        "Subject",
        on_delete=models.DO_NOTHING,
        db_constraint=False,
        related_name="homeworks",
        verbose_name="Предмет",
    )
    teacher = models.ForeignKey(
        "Teacher",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="homeworks",
        verbose_name="Преподаватель",
    )
    title = models.CharField(max_length=200, verbose_name="Заголовок")
    description = models.TextField(verbose_name="Задание и инструкции")
    material_url = models.URLField(blank=True, verbose_name="Ссылка на материалы")
    due_date = models.DateField(verbose_name="Срок сдачи")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Создано")

    class Meta:
        ordering = ["due_date", "-created_at"]
        verbose_name = "Домашнее задание"
        verbose_name_plural = "Домашние задания"

    def __str__(self):
        return f"{self.title} ({self.group})"


class HomeworkSubmission(models.Model):
    STATUS_SUBMITTED = "submitted"
    STATUS_REVIEWED = "reviewed"
    STATUS_REVISION = "needs_revision"
    STATUS_CHOICES = [
        (STATUS_SUBMITTED, "На проверке"),
        (STATUS_REVIEWED, "Проверено"),
        (STATUS_REVISION, "На доработку"),
    ]

    homework = models.ForeignKey(
        Homework,
        on_delete=models.CASCADE,
        related_name="submissions",
        verbose_name="Домашнее задание",
    )
    student = models.ForeignKey(
        Student,
        on_delete=models.DO_NOTHING,
        db_constraint=False,
        related_name="homework_submissions",
        verbose_name="Студент",
    )
    answer_text = models.TextField(verbose_name="Ответ ученика")
    attachment_url = models.URLField(blank=True, verbose_name="Ссылка на работу")
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_SUBMITTED,
        verbose_name="Статус",
    )
    score = models.DecimalField(
        max_digits=4,
        decimal_places=1,
        null=True,
        blank=True,
        verbose_name="Оценка",
    )
    teacher_comment = models.TextField(blank=True, verbose_name="Комментарий преподавателя")
    submitted_at = models.DateTimeField(auto_now_add=True, verbose_name="Отправлено")
    reviewed_at = models.DateTimeField(null=True, blank=True, verbose_name="Проверено")

    class Meta:
        ordering = ["-submitted_at"]
        verbose_name = "Сдача ДЗ"
        verbose_name_plural = "Сдачи ДЗ"
        constraints = [
            models.UniqueConstraint(
                fields=["homework", "student"],
                name="unique_submission_per_homework_student",
            )
        ]

    def __str__(self):
        return f"{self.student} — {self.homework.title}"


class Announcement(models.Model):
    AUDIENCE_ALL = "all"
    AUDIENCE_STUDENTS = "students"
    AUDIENCE_TEACHERS = "teachers"
    AUDIENCE_PARENTS = "parents"
    AUDIENCE_CHOICES = [
        (AUDIENCE_ALL, "Все пользователи"),
        (AUDIENCE_STUDENTS, "Ученики"),
        (AUDIENCE_TEACHERS, "Преподаватели"),
        (AUDIENCE_PARENTS, "Родители"),
    ]

    title = models.CharField(max_length=200, verbose_name="Заголовок")
    body = models.TextField(verbose_name="Текст объявления")
    audience = models.CharField(
        max_length=15,
        choices=AUDIENCE_CHOICES,
        default=AUDIENCE_ALL,
        verbose_name="Аудитория",
    )
    is_pinned = models.BooleanField(default=False, verbose_name="Закреплено")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="announcements",
        verbose_name="Автор",
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Опубликовано")

    class Meta:
        ordering = ["-is_pinned", "-created_at"]
        verbose_name = "Объявление"
        verbose_name_plural = "Объявления"

    def __str__(self):
        return self.title


class Notification(models.Model):
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
        verbose_name="Получатель",
    )
    title = models.CharField(max_length=180, verbose_name="Заголовок")
    message = models.TextField(verbose_name="Сообщение")
    link = models.CharField(max_length=255, blank=True, verbose_name="Ссылка")
    is_read = models.BooleanField(default=False, verbose_name="Прочитано")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Создано")

    class Meta:
        ordering = ["is_read", "-created_at"]
        verbose_name = "Уведомление"
        verbose_name_plural = "Уведомления"

    def __str__(self):
        return f"{self.recipient.username}: {self.title}"


class Subscription(models.Model):
    STATUS_ACTIVE = "active"
    STATUS_PENDING = "pending"
    STATUS_EXPIRED = "expired"
    STATUS_CHOICES = [
        (STATUS_ACTIVE, "Активен"),
        (STATUS_PENDING, "Ожидает оплаты"),
        (STATUS_EXPIRED, "Завершён"),
    ]

    student = models.ForeignKey(
        Student,
        on_delete=models.DO_NOTHING,
        db_constraint=False,
        related_name="subscriptions",
        verbose_name="Студент",
    )
    course = models.ForeignKey(
        Course,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="subscriptions",
        verbose_name="Курс",
    )
    plan_name = models.CharField(max_length=150, verbose_name="Тариф / абонемент")
    lessons_total = models.PositiveIntegerField(default=8, verbose_name="Всего занятий")
    lessons_remaining = models.PositiveIntegerField(default=8, verbose_name="Осталось занятий")
    amount = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Сумма (₽)")
    status = models.CharField(
        max_length=15,
        choices=STATUS_CHOICES,
        default=STATUS_ACTIVE,
        verbose_name="Статус",
    )
    paid_at = models.DateField(null=True, blank=True, verbose_name="Дата оплаты")
    valid_until = models.DateField(null=True, blank=True, verbose_name="Действует до")

    class Meta:
        ordering = ["-paid_at", "student__full_name"]
        verbose_name = "Абонемент и оплата"
        verbose_name_plural = "Абонементы и оплаты"

    def __str__(self):
        return f"{self.student} — {self.plan_name} ({self.get_status_display()})"

