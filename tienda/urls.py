from django.urls import path
from . import views

urlpatterns = [
    # --- Páginas públicas y autenticación ---
    path('', views.pagina_principal, name='pagina_principal'),
    path('inicio/', views.pagina_principal, name='inicio'),  # opcional, sin duplicar name
    path('registro/', views.registrar_usuario, name='registro'),
    path('login/', views.iniciar_sesion, name='login'),
    path('logout/', views.cerrar_sesion, name='logout'),

    # --- Catálogo y carrito ---
    path('catalogo/', views.catalogo_productos, name='catalogo'),
    path('agregar/<int:producto_id>/', views.agregar_al_carrito, name='agregar_al_carrito'),
    path('carrito/', views.ver_carrito, name='ver_carrito'),
    path('carrito/vaciar/', views.vaciar_carrito, name='vaciar_carrito'),
    path('carrito/confirmar/', views.confirmar_compra, name='confirmar_compra'),

    # --- Pedidos del usuario ---
    path('historial/', views.historial_pedidos, name='historial'),
    path('pedido/cancelar/<int:pedido_id>/', views.cancelar_pedido, name='cancelar_pedido'),
    path('pedido/actualizar_estado/', views.actualizar_estado_pedidos, name='actualizar_estado_pedidos'),

    # --- Panel de administración ---
    path('panel/menu/', views.menu_admin, name='menu_admin'),
    path('panel/pedidos/', views.admin_pedidos, name='admin_pedidos'),
    path('panel/productos/', views.catalogo_admin, name='catalogo_admin'),
    path('panel/productos/crear/', views.crear_producto, name='crear_producto'),
    path('panel/productos/editar/<int:producto_id>/', views.editar_producto, name='editar_producto'),
    path('panel/productos/eliminar/<int:producto_id>/', views.eliminar_producto, name='eliminar_producto'),
]
