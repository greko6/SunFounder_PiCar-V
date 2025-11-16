"""remote_control URL Configuration

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/4.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.urls import re_path
from django.contrib import admin
from . import views, settings

urlpatterns = [
    re_path(r'^admin/', admin.site.urls),
    re_path(r'^$', views.home),
    re_path(r'^run/$', views.run),
    re_path(r'^cali/$', views.cali),
    re_path(r'^connection_test/$', views.connection_test),
    re_path(r'^webrtc/offer/$', views.webrtc_offer),
    re_path(r'^webrtc/start/$', views.webrtc_start),
    re_path(r'^webrtc/stop/$', views.webrtc_stop),
    re_path(r'^mjpeg/start/$', views.mjpeg_start),
]
