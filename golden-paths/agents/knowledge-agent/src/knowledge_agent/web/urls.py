from django.urls import path

from knowledge_agent.web import views

urlpatterns = [
    path("", views.home),
    path("history", views.history),
    path("auth/sign-in", views.sign_in),
    path("auth/source-access", views.source_access),
    path("auth/callback", views.callback),
    path("auth/sign-out", views.sign_out),
    path("healthz", views.health),
    path("diagnostics/agent-read", views.native_read_probe),
    path("assets/<str:name>", views.asset),
]
