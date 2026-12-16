from django.urls import path

from knowledge_agent.web import views

urlpatterns = [
    path("", views.home),
    path("auth/sign-in", views.sign_in),
    path("auth/callback", views.callback),
    path("auth/sign-out", views.sign_out),
    path("healthz", views.health),
    path("assets/<str:name>", views.asset),
]
