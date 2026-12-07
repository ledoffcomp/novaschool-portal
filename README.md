# 🎓 NovaSchool — Учебный веб-портал

Полнофункциональный образовательный портал на **Django 6** и **PostgreSQL** с ролевой моделью, интерактивным расписанием, проверкой домашних заданий, записью на пробные уроки и аналитикой.

> **Live Demo:** [http://166.1.18.101/](http://166.1.18.101/)

## ✨ Основные возможности
- **Ролевая система:** `Ученик`, `Родитель`, `Преподаватель` с разграничением прав и персональным кабинетом.
- **Учебный процесс:** расписание занятий, учёт посещаемости, выдача и проверка домашних заданий.
- **Запись на пробные уроки:** слоты, бронирование и отмена записи.
- **Аналитика и экспорт:** статистика успеваемости, экспорт ведомостей в CSV/XLSX/PDF (`ReportLab`, `XlsxWriter`).
- **Админ-панель:** кастомизированная панель на базе `Django SmartBase Admin` и `CKEditor`.

## 🛠 Стек технологий
`Python 3.12` · `Django 6` · `PostgreSQL` · `HTMX` · `Django SmartBase Admin` · `CKEditor` · `ReportLab` · `XlsxWriter`

## 🚀 Быстрый старт
```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy config\.env.example config\.env
python config/manage.py migrate
python config/manage.py seed_demo_data
python config/manage.py runserver
```

Тесты:
```bash
python config/manage.py test
```
