from django.urls import path

from . import views

urlpatterns = [
    path("wanted/", views.MyRequestsView.as_view()),
    path("wanted/inbox/", views.InboxView.as_view()),
    path("wanted/<int:pk>/", views.MyRequestDetailView.as_view()),
    path("wanted/<int:pk>/respond/", views.RespondView.as_view()),
    path("wanted/<int:pk>/<str:action>/", views.MyRequestDetailView.as_view()),
]
