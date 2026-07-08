from django.urls import path

from . import views

app_name = "game"

urlpatterns = [
    path("", views.home, name="home"),
    path("komanse/", views.start_game, name="start_game"),
    path("level/<int:level_id>/", views.level_view, name="level"),
    path("level/<int:level_id>/chat/", views.send_message_api, name="send_message"),
    path("level/<int:level_id>/guess/", views.submit_guess_api, name="submit_guess"),
    path("fen/", views.end_game, name="end_game"),
]
