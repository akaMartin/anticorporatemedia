from django.urls import path

from . import views

urlpatterns = [
    path("friends/", views.friends, name="friends"),
    path("people/<str:username>/", views.profile, name="profile"),
    path("people/<str:username>/add/", views.send_request, name="send_request"),
    path("people/<str:username>/cancel/", views.cancel_request, name="cancel_request"),
    path("people/<str:username>/accept/", views.accept_request, name="accept_request"),
    path("people/<str:username>/decline/", views.decline_request, name="decline_request"),
    path("people/<str:username>/unfriend/", views.unfriend, name="unfriend"),
    path("people/<str:username>/block/", views.block, name="block"),
    path("people/<str:username>/unblock/", views.unblock, name="unblock"),
]
