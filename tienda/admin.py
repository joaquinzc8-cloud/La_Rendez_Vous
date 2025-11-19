from django.contrib import admin
from .models import Producto, Pedido, MensajeContacto
admin.site.register(Producto)
admin.site.register(Pedido)
admin.site.register(MensajeContacto)
# Register your models here.
