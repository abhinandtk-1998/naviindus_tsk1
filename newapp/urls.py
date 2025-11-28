from django.urls import path
from  .import views

urlpatterns = [
    path('', views.home, name='home'),
    path("api/positions/", views.positions_by_airport, name="positions_by_airport"),
    path("api/routes/", views.create_route, name="create_route"),
    path("api/airports/", views.create_airport, name="create_airport"),
    path("api/find_position/", views.find_position, name="find_position"),

]