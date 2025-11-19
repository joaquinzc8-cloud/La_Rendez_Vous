from decimal import Decimal
from datetime import timedelta
from django.urls import reverse
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.decorators import login_required
from django.contrib.admin.views.decorators import staff_member_required
from django.http import HttpResponseRedirect
from django.utils import timezone
from django.db import transaction

from .forms import RegistroUsuarioForm, ProductoForm, CambiarEstadoPedidoForm
from .models import Producto, Pedido, PedidoItem, SIZE_CHOICES


# =========================
# AUTENTICACIÓN / PÚBLICO
# =========================

# REGISTRO
def registrar_usuario(request):
    if request.method == 'POST':
        form = RegistroUsuarioForm(request.POST)
    else:
        form = RegistroUsuarioForm()

    # 👉 Estilos/placeholder desde la vista
    form.fields['username'].widget.attrs.update({
        'placeholder': 'Ej: juan123',
        'style': 'padding:10px;border:1px solid #ccc;border-radius:6px;'
    })
    form.fields['email'].widget.attrs.update({
        'placeholder': 'correo@ejemplo.com',
        'style': 'padding:10px;border:1px solid #ccc;border-radius:6px;'
    })
    form.fields['password1'].widget.attrs.update({
        'placeholder': 'Debe tener al menos 8 caracteres',
        'style': 'padding:10px;border:1px solid #ccc;border-radius:6px;'
    })
    form.fields['password2'].widget.attrs.update({
        'placeholder': 'Confirma tu contraseña',
        'style': 'padding:10px;border:1px solid #ccc;border-radius:6px;'
    })

    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, '¡Cuenta creada correctamente! Ahora puedes iniciar sesión.')
        return redirect('login')
    elif request.method == 'POST':
        messages.error(request, 'No se pudo crear la cuenta. Revisa los errores e inténtalo de nuevo.')

    return render(request, 'registro.html', {'form': form})


# LOGIN
def iniciar_sesion(request):
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
    else:
        form = AuthenticationForm(request)

    # 👉 Estilos/placeholder desde la vista
    form.fields['username'].widget.attrs.update({
        'placeholder': 'correo@ejemplo.com o usuario',
        'style': 'padding:10px;border-radius:8px;border:1px solid #ccc;'
    })
    form.fields['password'].widget.attrs.update({
        'placeholder': 'Tu contraseña',
        'style': 'padding:10px;border-radius:8px;border:1px solid #ccc;'
    })

    if request.method == 'POST' and form.is_valid():
        usuario = form.get_user()
        login(request, usuario)
        messages.success(request, 'Has iniciado sesión correctamente.')
        return redirect('catalogo')
    elif request.method == 'POST':
        messages.error(request, 'Credenciales inválidas. Verifica usuario y contraseña.')

    return render(request, 'login.html', {'form': form})



def cerrar_sesion(request):
    logout(request)
    messages.info(request, 'Has cerrado sesión correctamente.')
    return redirect('login')


# @login_required
def pagina_principal(request):
    return render(request, 'pagina_principal.html')


def inicio(request):
    return render(request, 'inicio.html')


# =========================
# CATÁLOGO / CARRITO (USUARIO)
# =========================

def catalogo_productos(request):
    productos = Producto.objects.all()
    return render(request, 'catalogo.html', {'productos': productos})


@login_required
def agregar_al_carrito(request, producto_id):
    producto = get_object_or_404(Producto, id=producto_id)

    try:
        tamano = int(request.POST.get("tamano", 6))
    except (TypeError, ValueError):
        tamano = 6

    # Validar tamaño contra SIZE_CHOICES
    allowed_sizes = {s for s, _ in SIZE_CHOICES}
    if tamano not in allowed_sizes:
        messages.error(request, "El tamaño seleccionado no es válido.")
        return redirect('catalogo')

    key = f"{producto_id}_{tamano}"
    carrito = request.session.get('carrito', {})
    carrito[key] = carrito.get(key, 0) + 1
    request.session['carrito'] = carrito

    messages.success(request, f'“{producto.nombre}” (para {tamano} personas) agregado al carrito.')
    return redirect('catalogo')


@login_required
def ver_carrito(request):
    carrito = request.session.get('carrito', {})
    productos = []
    total = Decimal(0)
    allowed_sizes = {s for s, _ in SIZE_CHOICES}

    for key, cantidad in carrito.items():
        try:
            producto_id, tamano = map(int, key.split("_"))
            if tamano not in allowed_sizes:
                continue  # ignorar tamaños no válidos

            producto = Producto.objects.get(id=producto_id)
            precio = getattr(producto, f"precio_{tamano}")
            precio = Decimal(precio)  # asegurar Decimal
            subtotal = precio * Decimal(cantidad)

            productos.append({
                'producto': producto,
                'tamano': tamano,
                'cantidad': cantidad,
                'precio_unitario': precio,
                'subtotal': subtotal
            })
            total += subtotal
        except (Producto.DoesNotExist, AttributeError, ValueError):
            continue  # ignorar errores en claves mal formadas o productos eliminados

    return render(request, 'carrito.html', {'productos': productos, 'total': total})


@login_required
def vaciar_carrito(request):
    if request.user.is_staff:
        messages.error(request, "Los administradores no pueden vaciar el carrito.")
        return redirect('catalogo')

    request.session['carrito'] = {}
    messages.info(request, "Carrito vaciado correctamente.")
    return redirect('ver_carrito')


@login_required
def confirmar_compra(request):
    if request.user.is_staff:
        messages.error(request, "Los administradores no pueden confirmar compras.")
        return redirect('catalogo')

    carrito = request.session.get('carrito', {})
    if not carrito:
        messages.warning(request, "Tu carrito está vacío.")
        return redirect('catalogo')

    allowed_sizes = {s for s, _ in SIZE_CHOICES}

    # 1) Normalizar el carrito y acumular cantidades por (producto_id, tamano)
    normalized = {}
    for key, cantidad in carrito.items():
        try:
            producto_id, tamano = map(int, key.split("_"))
        except (TypeError, ValueError):
            continue
        if tamano not in allowed_sizes:
            continue
        if int(cantidad) <= 0:
            continue
        normalized[(producto_id, tamano)] = normalized.get((producto_id, tamano), 0) + int(cantidad)

    if not normalized:
        messages.error(request, "No hay productos válidos en el carrito.")
        return redirect('ver_carrito')

    # 2) Transacción atómica: chequear stock, descontar y crear pedido/ítems
    try:
        with transaction.atomic():
            pedido = Pedido.objects.create(usuario=request.user)

            total = Decimal(0)
            items_confirmados = []

            # Bloqueo de filas de productos para evitar carreras
            producto_ids = [pid for (pid, _) in normalized.keys()]
            productos_qs = (Producto.objects
                            .select_for_update()
                            .filter(id__in=producto_ids))
            productos_map = {p.id: p for p in productos_qs}

            # Chequeo de stock previo
            for (producto_id, tamano), cantidad in normalized.items():
                producto = productos_map.get(producto_id)
                if not producto:
                    raise ValueError("Un producto del carrito ya no está disponible.")
                if producto.stock < cantidad:
                    raise ValueError(f"No hay stock suficiente para “{producto.nombre}”.")

            # Crear ítems y descontar stock
            for (producto_id, tamano), cantidad in normalized.items():
                producto = productos_map[producto_id]

                PedidoItem.objects.create(
                    pedido=pedido,
                    producto=producto,
                    cantidad=cantidad,
                    tamano=tamano
                )

                producto.stock -= cantidad
                producto.save(update_fields=['stock'])

                precio = Decimal(getattr(producto, f"precio_{tamano}"))
                subtotal = precio * Decimal(cantidad)
                total += subtotal
                items_confirmados.append({
                    'nombre': producto.nombre,
                    'tamano': tamano,
                    'cantidad': cantidad,
                    'subtotal': subtotal
                })

    except ValueError as e:
        messages.error(request, str(e))
        return redirect('ver_carrito')

    # 3) Limpiar carrito y renderizar
    request.session['carrito'] = {}
    messages.success(request, "¡Compra realizada correctamente! Gracias por tu pedido.")
    return render(request, 'confirmacion_compra.html', {
        'pedido': pedido,
        'items': items_confirmados,
        'total': total
    })


@login_required
def historial_pedidos(request):
    pedidos = Pedido.objects.filter(usuario=request.user).order_by('-fecha')
    pedidos_con_total = [(pedido, pedido.total()) for pedido in pedidos]
    return render(request, 'historial.html', {'pedidos_con_total': pedidos_con_total})


@login_required
def cancelar_pedido(request, pedido_id):
    pedido = get_object_or_404(Pedido, id=pedido_id, usuario=request.user)

    if pedido.estado != 'espera':
        messages.error(request, "No puedes cancelar este pedido.")
        return redirect('historial')

    pedido.estado = 'cancelado'
    pedido.fecha_cancelado = timezone.now()
    pedido.motivo_cancelacion = pedido.motivo_cancelacion or "Cancelado por el usuario"
    pedido.save(update_fields=['estado', 'fecha_cancelado', 'motivo_cancelacion'])

    # Restauración de stock
    for item in pedido.items.all():
        item.producto.stock += item.cantidad
        item.producto.save(update_fields=['stock'])

    messages.success(request, "Tu pedido ha sido cancelado correctamente.")
    return redirect('historial')


@login_required
def actualizar_estado_pedidos(request):
    ahora = timezone.now()
    pedidos = Pedido.objects.filter(usuario=request.user, estado='espera')

    actualizados = 0
    for pedido in pedidos:
        if ahora - pedido.fecha_confirmacion > timedelta(minutes=1):
            pedido.estado = 'pendiente'
            pedido.fecha_pendiente = ahora  # fecha del cambio
            pedido.save(update_fields=['estado', 'fecha_pendiente'])
            actualizados += 1

    if actualizados:
        messages.info(request, f"Se actualizaron {actualizados} pedido(s) a ‘pendiente’.")
    else:
        messages.info(request, "No hay pedidos para actualizar en este momento.")
    return redirect('historial')


# =========================
# PANEL DE ADMINISTRACIÓN
# =========================

@staff_member_required
def menu_admin(request):
    # Puedes activar un saludo opcional con ?bienvenida=1
    if request.GET.get('bienvenida') == '1':
        messages.info(request, "Bienvenido al Panel de Administración.")
    return render(request, 'menu_admin.html')


@staff_member_required
def catalogo_admin(request):
    productos = Producto.objects.all()
    # Si quisieras, podrías leer un filtro GET 'q' y mostrar un info
    # q = request.GET.get('q')
    # if q:
    #     productos = productos.filter(nombre__icontains=q)
    #     messages.info(request, f'Filtro aplicado: “{q}”.')
    return render(request, 'catalogo_admin.html', {'productos': productos})


@staff_member_required
def crear_producto(request):
    if request.method == 'POST':
        form = ProductoForm(request.POST, request.FILES)
        if form.is_valid():
            producto = form.save()
            messages.success(request, f'Producto “{producto.nombre}” guardado correctamente.')
            return redirect('catalogo_admin')
        else:
            messages.error(request, 'No se pudo guardar el producto. Revisa los campos e inténtalo nuevamente.')
    else:
        form = ProductoForm()
    return render(request, 'crear_producto.html', {'form': form})


@staff_member_required
def editar_producto(request, producto_id):
    producto = get_object_or_404(Producto, id=producto_id)
    if request.method == 'POST':
        form = ProductoForm(request.POST, request.FILES, instance=producto)
        if form.is_valid():
            form.save()
            messages.success(request, f'Producto “{producto.nombre}” actualizado correctamente.')
            return redirect('catalogo_admin')
        else:
            messages.error(request, 'No se pudo actualizar el producto. Revisa los campos e inténtalo nuevamente.')
    else:
        form = ProductoForm(instance=producto)
    return render(request, 'editar_producto.html', {'form': form})


@staff_member_required
def eliminar_producto(request, producto_id):
    producto = get_object_or_404(Producto, id=producto_id)
    nombre = producto.nombre
    try:
        producto.delete()
        messages.warning(request, f'Producto “{nombre}” eliminado correctamente.')
    except Exception:
        messages.error(request, f'No se pudo eliminar el producto “{nombre}”.')
    return redirect('catalogo_admin')


@staff_member_required
def admin_pedidos(request):
    # --- Lectura de filtros (GET) ---
    estado_sel = request.GET.get('estado', '')           # '', 'espera', 'pendiente', ...
    orden_sel = request.GET.get('orden', 'recientes')    # 'recientes' | 'antiguos'

    # Opciones para el select de estado (con "Todos" al inicio)
    estados_opciones = [('', 'Todos')] + Pedido.ESTADOS

    # --- Query base ---
    pedidos_qs = Pedido.objects.all()

    # Filtro por estado (si corresponde)
    estados_validos = dict(Pedido.ESTADOS)
    if estado_sel and estado_sel in estados_validos:
        pedidos_qs = pedidos_qs.filter(estado=estado_sel)
        messages.info(request, f'Filtro de estado aplicado: {estado_sel}.')

    # Orden
    if orden_sel == 'antiguos':
        pedidos_qs = pedidos_qs.order_by('fecha')
    else:
        orden_sel = 'recientes'
        pedidos_qs = pedidos_qs.order_by('-fecha')

    pedidos_con_formulario = []

    # Si viene un POST, actualiza SOLO el pedido enviado y redirige preservando filtros
    if request.method == 'POST':
        pid = request.POST.get('pedido_id')
        estado_qp = request.POST.get('estado_qp', '')
        orden_qp = request.POST.get('orden_qp', 'recientes')

        if not pid:
            messages.error(request, "No se recibió un ID de pedido.")
            return redirect('admin_pedidos')

        pedido_obj = get_object_or_404(Pedido, id=pid)
        old_estado = pedido_obj.estado

        form = CambiarEstadoPedidoForm(request.POST, instance=pedido_obj, prefix=str(pedido_obj.id))
        if form.is_valid():
            pedido = form.save(commit=False)
            new_estado = form.cleaned_data.get('estado')
            motivo = form.cleaned_data.get('motivo_cancelacion') or pedido_obj.motivo_cancelacion

            if new_estado == old_estado:
                messages.warning(request, f"El pedido #{pedido_obj.id} ya está en estado “{new_estado}”.")
            else:
                ahora = timezone.now()
                if new_estado == 'pendiente':
                    pedido.fecha_pendiente = ahora
                elif new_estado == 'preparacion':
                    pedido.fecha_preparacion = ahora
                elif new_estado == 'camino':
                    pedido.fecha_camino = ahora
                elif new_estado == 'entregado':
                    pedido.fecha_entregado = ahora
                elif new_estado == 'cancelado':
                    pedido.fecha_cancelado = ahora
                    if not motivo:
                        motivo = 'Cancelado por administrador'
                pedido.motivo_cancelacion = motivo
                pedido.save()
                messages.success(request, f"Estado del pedido #{pedido.id} actualizado correctamente a “{new_estado}”.")

            # Redirige preservando filtros actuales
            url = f"{reverse('admin_pedidos')}?estado={estado_qp}&orden={orden_qp}"
            return redirect(url)
        else:
            messages.error(request, "El formulario enviado no es válido. Revisa los campos.")

    # Render de la lista con formularios
    for pedido in pedidos_qs:
        form = CambiarEstadoPedidoForm(prefix=str(pedido.id), instance=pedido)
        total = pedido.total()
        pedidos_con_formulario.append((pedido, total, form))

    contexto = {
        'pedidos_con_formulario': pedidos_con_formulario,
        'estados_opciones': estados_opciones,
        'estado_sel': estado_sel,
        'orden_sel': orden_sel,
    }
    return render(request, 'admin_pedidos.html', contexto)
