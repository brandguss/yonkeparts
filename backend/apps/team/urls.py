from django.urls import path

from . import views

urlpatterns = [
    path("team/stores/<slug:slug>/members/", views.StoreTeamView.as_view(), name="team-members"),
    path("team/stores/<slug:slug>/dashboard/", views.TeamDashboardView.as_view(), name="team-dashboard"),
    path("team/members/<int:pk>/", views.MemberDetailView.as_view(), name="team-member"),
    path("team/my-work/", views.MyWorkView.as_view(), name="team-my-work"),
    path("team/invitations/<int:pk>/respond/", views.RespondInvitationView.as_view(), name="team-respond"),
    path("team/memberships/<int:pk>/leave/", views.LeaveStoreView.as_view(), name="team-leave"),
]
