from datetime import date, time, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from students.models import (
    Announcement,
    AttendanceRecord,
    Course,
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


class Command(BaseCommand):
    help = "Синхронизирует и наполняет БД консистентными данными NovaSchool (6 направлений, 5 преподавателей, расписание, ДЗ, пробные уроки)."

    def handle(self, *args, **options):
        User = get_user_model()
        today = date.today()
        now = timezone.now()

        # 1. Группы (переименовываем старые ИВТ-21 / ИВТ-22, чтобы сохранить связи, и создаём недостающие)
        rename_groups = {"ИВТ-21": "Python-Start", "ИВТ-22": "Frontend-UI"}
        for old_name, new_name in rename_groups.items():
            if StudentGroup.objects.filter(name=old_name).exists() and not StudentGroup.objects.filter(name=new_name).exists():
                StudentGroup.objects.filter(name=old_name).update(name=new_name)

        group_names = ["Python-Start", "Frontend-UI", "Math-Pro", "Data-AI", "IT-English", "Unity-3D"]
        groups = {}
        for gname in group_names:
            grp, _ = StudentGroup.objects.get_or_create(name=gname)
            groups[gname] = grp

        # 2. Предметы (синхронизируем 1-в-1 с 6 курсами витрины)
        rename_subjects = {
            "Информатика": "Python и алгоритмы",
            "История": "Frontend и UI-дизайн",
            "Математика": "Олимпиадная математика",
        }
        for old_s, new_s in rename_subjects.items():
            if Subject.objects.filter(name=old_s).exists() and not Subject.objects.filter(name=new_s).exists():
                Subject.objects.filter(name=old_s).update(name=new_s)

        subject_names = [
            "Python и алгоритмы",
            "Frontend и UI-дизайн",
            "Олимпиадная математика",
            "Data Science и ИИ",
            "Английский для IT",
            "Геймдев на Unity и C#",
        ]
        subjects = {}
        for sname in subject_names:
            subj, _ = Subject.objects.get_or_create(name=sname)
            subjects[sname] = subj

        # 3. Преподаватели (5 реальных наставников)
        Teacher.objects.filter(full_name="Мария Мария").update(full_name="Мария Белова")

        def ensure_teacher(username, full_name, email, specialization, avatar_url, is_staff=True):
            user, _ = User.objects.get_or_create(
                username=username,
                defaults={
                    "email": email,
                    "first_name": full_name.split()[0],
                    "last_name": full_name.split()[-1],
                    "is_staff": is_staff,
                },
            )
            if username == "teacher_demo":
                user.set_password("demo1234")
                user.is_staff = True
                user.save()
            PortalProfile.objects.update_or_create(user=user, defaults={"role": PortalProfile.TEACHER})
            t_obj = Teacher.objects.filter(full_name=full_name).first() or Teacher.objects.filter(user=user).first()
            if t_obj:
                t_obj.full_name = full_name
                t_obj.specialization = specialization
                t_obj.avatar_url = avatar_url
                t_obj.save()
            else:
                t_obj = Teacher.objects.create(
                    user=user,
                    full_name=full_name,
                    email=email,
                    specialization=specialization,
                    avatar_url=avatar_url,
                )
            return t_obj, user

        t_elena, teacher_user = ensure_teacher(
            "teacher_demo", "Елена Соколова", "teacher_demo@school.local",
            "Python, алгоритмы и Data Science", "/static/students/images/teacher_elena.jpg"
        )
        t_dmitry = Teacher.objects.filter(full_name="Ледовской Дмитрий").first()
        if t_dmitry:
            t_dmitry.specialization = "Frontend и UI-инжиниринг"
            t_dmitry.avatar_url = "/static/students/images/teacher_dmitry.jpg"
            t_dmitry.save()
        else:
            t_dmitry, _ = ensure_teacher(
                "teacher_dmitry", "Ледовской Дмитрий", "dmitry@school.local",
                "Frontend и UI-инжиниринг", "/static/students/images/teacher_dmitry.jpg"
            )

        t_maria = Teacher.objects.filter(full_name="Мария Белова").first()
        if t_maria:
            t_maria.specialization = "Разговорный английский для IT"
            t_maria.avatar_url = "/static/students/images/teacher_maria.jpg"
            t_maria.save()
        else:
            t_maria, _ = ensure_teacher(
                "teacher_maria", "Мария Белова", "maria@school.local",
                "Разговорный английский для IT", "/static/students/images/teacher_maria.jpg"
            )

        t_alexey, _ = ensure_teacher(
            "teacher_alexey", "Алексей Громов", "alexey.gromov@school.local",
            "Олимпиадная математика и логика", "/static/students/images/teacher_alexey.jpg"
        )
        t_artem, _ = ensure_teacher(
            "teacher_artem", "Артём Орлов", "artem.orlov@school.local",
            "Создание 3D-игр на Unity и C#", "/static/students/images/teacher_artem.jpg"
        )

        # 4. Равномерное распределение студентов по всем 6 группам
        all_students = list(Student.objects.order_by("id"))
        if not all_students:
            first_st = Student.objects.create(
                full_name="Алексей Смирнов",
                email="student_demo@school.local",
                city="Москва",
                country="Россия",
                group=groups["Python-Start"],
            )
            all_students = [first_st]
        else:
            ordered_groups = [groups[name] for name in group_names]
            for idx, st in enumerate(all_students):
                target_group = ordered_groups[idx % len(ordered_groups)]
                if st.group_id != target_group.id:
                    st.group = target_group
                    st.save(update_fields=["group"])

        student = all_students[0]
        if not student.email:
            student.email = "student_demo@school.local"
            student.save(update_fields=["email"])

        # Демо-аккаунты ученика и родителя
        student_user, _ = User.objects.get_or_create(
            username="student_demo",
            defaults={"email": student.email, "first_name": "Алексей", "last_name": "Смирнов"},
        )
        student_user.email = student.email
        student_user.set_password("demo1234")
        student_user.save()
        PortalProfile.objects.update_or_create(user=student_user, defaults={"role": PortalProfile.STUDENT})

        parent_user, _ = User.objects.get_or_create(
            username="parent_demo",
            defaults={"email": "parent_demo@school.local", "first_name": "Марина", "last_name": "Смирнова"},
        )
        parent_user.set_password("demo1234")
        parent_user.save()
        PortalProfile.objects.update_or_create(user=parent_user, defaults={"role": PortalProfile.PARENT})

        # 5. Курсы (строго привязаны к профильным преподавателям)
        courses_data = [
            ("python-pro-start", "Python: от первых скриптов до веб-сервисов", "Программирование", Course.LEVEL_BEGINNER,
             "Практический курс для школьников и новичков: синтаксис, ООП, работа с API и собственный Telegram-бот.",
             "4 месяца • 32 занятия", Decimal("8900.00"), "#2563EB", t_elena),
            ("frontend-react-design", "Frontend & UI-инжиниринг", "Веб-разработка", Course.LEVEL_INTERMEDIATE,
             "Современная вёрстка, анимации, TypeScript и создание интерактивных интерфейсов уровня EdTech SaaS.",
             "5 месяцев • 40 занятий", Decimal("9500.00"), "#059669", t_dmitry),
            ("olympiad-math-logic", "Олимпиадная математика и логика", "Математика", Course.LEVEL_INTERMEDIATE,
             "Комбинаторика, теория чисел, графы и нестандартные задачи для подготовки к олимпиадам и ЕГЭ.",
             "6 месяцев • 48 занятий", Decimal("7800.00"), "#0284C7", t_alexey),
            ("data-science-ai-lab", "Анализ данных и основы ИИ", "Data Science", Course.LEVEL_ADVANCED,
             "Pandas, визуализация данных, машинное обучение и построение собственных моделей прогнозирования.",
             "4 месяца • 32 занятия", Decimal("10900.00"), "#7C3AED", t_elena),
            ("english-for-it", "Разговорный английский для IT", "Языки", Course.LEVEL_BEGINNER,
             "Техническая лексика, презентация проектов, чтение документации и уверенное общение на созвонах.",
             "3 месяца • 24 занятия", Decimal("6900.00"), "#0D9488", t_maria),
            ("gamedev-unity-3d", "Создание 3D-игр на Unity и C#", "Геймдев", Course.LEVEL_BEGINNER,
             "От первого прототипа и физики сцены до готовой 3D-игры с UI, звуком и публикацией.",
             "5 месяцев • 40 занятий", Decimal("9200.00"), "#D97706", t_artem),
        ]
        courses = {}
        for slug, title, cat, lvl, desc, dur, price, color, tch in courses_data:
            c_obj, _ = Course.objects.update_or_create(
                slug=slug,
                defaults={
                    "title": title, "category": cat, "level": lvl, "description": desc,
                    "duration_text": dur, "price_monthly": price, "accent_color": color,
                    "teacher": tch, "is_featured": True, "is_active": True,
                },
            )
            courses[slug] = c_obj

        # 6. Отзывы с фотографиями
        reviews_data = [
            ("Анна Крылова", "Мама ученика 9 класса", "/static/students/images/review_anna.jpg", courses["python-pro-start"], 5,
             "Сын пришёл без опыта в программировании, а через три месяца уже защитил собственного бота и подтянул логику."),
            ("Дмитрий Волков", "Выпускник курса Frontend", "/static/students/images/review_dmitry.jpg", courses["frontend-react-design"], 5,
             "Очень нравятся разборы домашних заданий и живая обратная связь от преподавателя. Атмосфера как в настоящей IT-команде."),
            ("Ольга Нестерова", "Родитель ученицы 8 класса", "/static/students/images/review_olga.jpg", courses["olympiad-math-logic"], 5,
             "Удобный личный кабинет: всегда вижу расписание, посещаемость и остаток занятий по абонементу."),
            ("Игорь Сафронов", "Ученик 11 класса", "/static/students/images/review_igor.jpg", courses["data-science-ai-lab"], 5,
             "Пробный урок сразу зацепил — за 45 минут разобрали реальный датасет и построили первый прогноз."),
        ]
        for author, role, av, crs, rating, text in reviews_data:
            Review.objects.update_or_create(
                author_name=author,
                defaults={"author_role": role, "avatar_url": av, "course": crs, "rating": rating, "text": text, "is_published": True},
            )

        # 7. Расписание — пересобираем строго по 1-в-1 соответствию Группа ↔ Предмет ↔ Тема ↔ Преподаватель
        ScheduleSession.objects.all().delete()
        sessions_spec = [
            ("Python-Start", "Python и алгоритмы", t_elena, 0, time(16, 0), time(17, 30), "Ауд. 204 / Zoom", "Функции, модули и работа с API"),
            ("Frontend-UI", "Frontend и UI-дизайн", t_dmitry, 1, time(17, 0), time(18, 30), "Ауд. 301", "Адаптивные сетки, GSAP и анимации"),
            ("Math-Pro", "Олимпиадная математика", t_alexey, 2, time(16, 30), time(18, 0), "Ауд. 108", "Комбинаторика, инварианты и графы"),
            ("Data-AI", "Data Science и ИИ", t_elena, 3, time(17, 30), time(19, 0), "Лаборатория ИИ", "Очистка данных в Pandas и регрессия"),
            ("IT-English", "Английский для IT", t_maria, 4, time(16, 0), time(17, 15), "Ауд. 112 / Zoom", "Презентация IT-проекта на английском"),
            ("Unity-3D", "Геймдев на Unity и C#", t_artem, 5, time(11, 0), time(12, 30), "Геймдев-студия", "Физика персонажа, коллайдеры и C#-скрипты"),
        ]
        created_sessions = []
        for gname, sname, tch, wd, st_t, et_t, room, topic in sessions_spec:
            created_sessions.append(
                ScheduleSession.objects.create(
                    group=groups[gname], subject=subjects[sname], teacher=tch,
                    weekday=wd, start_time=st_t, end_time=et_t, room=room, topic=topic,
                )
            )

        # Посещаемость для демо-ученика (в группе Python-Start)
        AttendanceRecord.objects.update_or_create(
            session=created_sessions[0],
            student=student,
            lesson_date=today - timedelta(days=2),
            defaults={"status": AttendanceRecord.STATUS_PRESENT, "note": "Отличная работа на уроке", "marked_by": teacher_user},
        )

        # 8. Домашние задания — строго по соответствию Группа ↔ Предмет ↔ Тема ↔ Преподаватель
        Homework.objects.all().delete()
        hw_spec = [
            ("Python-Start", "Python и алгоритмы", t_elena, "Создать консольный трекер задач на Python",
             "Реализуйте добавление, фильтрацию и сохранение задач в JSON-файл.", "https://docs.python.org/3/library/json.html", 3),
            ("Frontend-UI", "Frontend и UI-дизайн", t_dmitry, "Сверстать интерактивную карточку курса",
             "Используйте CSS Grid, плавный hover-эффект и адаптивность под мобильные экраны.", "https://developer.mozilla.org/ru/docs/Web/CSS/CSS_grid_layout", 4),
            ("Math-Pro", "Олимпиадная математика", t_alexey, "Решить 5 олимпиадных задач по комбинаторике",
             "Оформите доказательство для каждой задачи с пояснением принципа Дирихле.", "", 5),
            ("Data-AI", "Data Science и ИИ", t_elena, "Построить графики по датасету успеваемости",
             "Загрузите CSV в Pandas, очистите пропуски и визуализируйте средние баллы.", "", 6),
            ("IT-English", "Английский для IT", t_maria, "Подготовить питч своего проекта (10 предложений)",
             "Используйте лексику из урока: feature, deadline, user feedback, milestone.", "", 4),
            ("Unity-3D", "Геймдев на Unity и C#", t_artem, "Собрать мини-сцену с управлением персонажем",
             "Настройте Rigidbody, прыжок по Space и сбор 5 монет на сцене.", "", 7),
        ]
        created_hws = []
        for gname, sname, tch, title, desc, url, days_ahead in hw_spec:
            created_hws.append(
                Homework.objects.create(
                    group=groups[gname], subject=subjects[sname], teacher=tch,
                    title=title, description=desc, material_url=url, due_date=today + timedelta(days=days_ahead),
                )
            )

        HomeworkSubmission.objects.get_or_create(
            homework=created_hws[0],
            student=student,
            defaults={
                "answer_text": "Реализовал трекер задач с сохранением в tasks.json и поиском по тегам.",
                "status": HomeworkSubmission.STATUS_REVIEWED,
                "score": Decimal("5.0"),
                "teacher_comment": "Отличная структура кода и аккуратная обработка ошибок!",
                "reviewed_at": now,
            },
        )

        # 9. Пробные уроки — синхронизируем со всеми 6 направлениями и реальными преподавателями
        TrialSlot.objects.filter(bookings__isnull=True).delete()
        trial_spec = [
            ("Python и создание первого бота", t_elena.full_name, now + timedelta(days=1, hours=2)),
            ("Frontend и анимации интерфейсов", t_dmitry.full_name, now + timedelta(days=2, hours=3)),
            ("Олимпиадная математика и логика", t_alexey.full_name, now + timedelta(days=3, hours=2)),
            ("Анализ данных и основы ИИ", t_elena.full_name, now + timedelta(days=4, hours=3)),
            ("Разговорный английский для IT", t_maria.full_name, now + timedelta(days=5, hours=2)),
            ("Создание 3D-игр на Unity и C#", t_artem.full_name, now + timedelta(days=6, hours=1)),
        ]
        for subj_title, t_name, start_dt in trial_spec:
            TrialSlot.objects.get_or_create(
                subject=subj_title,
                defaults={
                    "starts_at": start_dt,
                    "ends_at": start_dt + timedelta(minutes=60),
                    "teacher": t_name,
                    "is_open": True,
                    "created_by": teacher_user,
                },
            )

        # 10. Объявления, уведомления, абонемент
        Announcement.objects.get_or_create(
            title="Открыт набор на весенний хакатон NovaSchool",
            defaults={"body": "Приглашаем учеников всех 6 направлений собрать команды и представить свой мини-проект.", "audience": Announcement.AUDIENCE_ALL, "is_pinned": True, "author": teacher_user},
        )
        for rec in [student_user, teacher_user, parent_user]:
            Notification.objects.get_or_create(
                recipient=rec,
                title="Обновлено расписание и группы NovaSchool",
                defaults={"message": "Все группы, предметы, ДЗ и пробные уроки приведены к единой структуре курсов.", "link": "/schedule/", "is_read": False},
            )
        Subscription.objects.update_or_create(
            student=student,
            plan_name="Стандарт • 8 занятий в месяц",
            defaults={
                "course": courses["python-pro-start"], "lessons_total": 8, "lessons_remaining": 5,
                "amount": Decimal("8900.00"), "status": Subscription.STATUS_ACTIVE,
                "paid_at": today - timedelta(days=10), "valid_until": today + timedelta(days=20),
            },
        )

        self.stdout.write(self.style.SUCCESS("Все 6 групп, 6 предметов, 5 преподавателей, расписание, ДЗ и пробные уроки синхронизированы!"))
