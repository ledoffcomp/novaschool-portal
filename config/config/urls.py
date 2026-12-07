from django.urls import include, path
from django_smartbase_admin.admin.site import sb_admin_site

urlpatterns = [
    path("admin/", sb_admin_site.urls),
    path("i18n/", include("django.conf.urls.i18n")),
    path("", include("students.urls")),
]
