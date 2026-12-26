from django.urls import path

from . import views

urlpatterns = [
    path("invites/", views.invites, name="invites"),
    path("join/<str:token>/", views.signup, name="signup"),
]
