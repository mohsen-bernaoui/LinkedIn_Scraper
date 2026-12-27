from django.urls import path, re_path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("searches/<int:pk>/", views.search_detail, name="search"),
    path("searches/<int:pk>/delete/", views.delete_search, name="delete_search"),
    path("postings/<int:pk>/status/", views.set_status, name="set_status"),
    re_path(r"^searches/(?P<pk>\d+)/export\.(?P<kind>csv|xlsx)$", views.export, name="export"),
]
