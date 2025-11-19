from decimal import Decimal
from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator
from django.utils import timezone

# Tamaños centralizados para reuso en Producto/PedidoItem
SIZE_CHOICES = [
    (6, '6 personas'),
    (12, '12 personas'),
    (18, '18 personas'),
    (24, '24 personas'),
    (30, '30 personas'),
]

class Producto(models.Model):
    nombre = models.CharField(max_length=100)
    descripcion = models.TextField()
    ingredientes = models.TextField(blank=True)  # NUEVO
    preparacion = models.TextField(blank=True)   # NUEVO
    imagen = models.ImageField(upload_to='productos/', blank=True)
    stock = models.PositiveIntegerField(default=0)

    # Usas CLP sin decimales (decimal_places=0) → consistente con tu UI actual
    precio_6 = models.DecimalField(max_digits=10, decimal_places=0, validators=[MinValueValidator(0)])
    precio_12 = models.DecimalField(max_digits=10, decimal_places=0, validators=[MinValueValidator(0)])
    precio_18 = models.DecimalField(max_digits=10, decimal_places=0, validators=[MinValueValidator(0)])
    precio_24 = models.DecimalField(max_digits=10, decimal_places=0, validators=[MinValueValidator(0)])
    precio_30 = models.DecimalField(max_digits=10, decimal_places=0, validators=[MinValueValidator(0)])

    class Meta:
        ordering = ['nombre']

    def __str__(self):
        return self.nombre

    def price_for(self, size: int) -> Decimal:
        """
        Retorna el precio del producto para el tamaño solicitado.
        Lanza AttributeError si el tamaño no está soportado.
        """
        field = f'precio_{size}'
        if not hasattr(self, field):
            raise AttributeError(f'Tamaño {size} no soportado para este producto.')
        return getattr(self, field)

class MensajeContacto(models.Model):
    nombre = models.CharField(max_length=100)
    correo = models.EmailField()
    mensaje = models.TextField()
    fecha = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-fecha']

    def __str__(self):
        return f"Mensaje de {self.nombre}"

class Pedido(models.Model):
    ESTADOS = [
        ('espera', 'Esperando confirmación'),
        ('pendiente', 'Pendiente'),
        ('preparacion', 'En preparación'),
        ('camino', 'En camino'),
        ('entregado', 'Entregado'),
        ('cancelado', 'Cancelado'),
    ]

    usuario = models.ForeignKey(User, on_delete=models.CASCADE)
    fecha = models.DateTimeField(auto_now_add=True)
    estado = models.CharField(max_length=15, choices=ESTADOS, default='espera')
    fecha_confirmacion = models.DateTimeField(default=timezone.now)

    #Fechas para los cambios de estado
    fecha_pendiente = models.DateTimeField(null=True, blank=True)
    fecha_preparacion = models.DateTimeField(null=True, blank=True)
    fecha_camino = models.DateTimeField(null=True, blank=True)
    fecha_entregado = models.DateTimeField(null=True, blank=True)
    fecha_cancelado = models.DateTimeField(null=True, blank=True)
    motivo_cancelacion = models.TextField(null=True, blank=True)

    class Meta:
        ordering = ['-fecha']
        indexes = [
            models.Index(fields=['estado']),
            models.Index(fields=['-fecha']),
        ]

    def __str__(self):
        return f'Pedido #{self.id} - {self.usuario.username}'

    def total(self) -> Decimal:
        """
        Suma de todos los items del pedido.
        """
        return sum((item.line_total() for item in self.items.all()), Decimal(0))

class PedidoItem(models.Model):
    pedido = models.ForeignKey(Pedido, on_delete=models.CASCADE, related_name='items')
    producto = models.ForeignKey(Producto, on_delete=models.CASCADE)
    cantidad = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    tamano = models.PositiveIntegerField(choices=SIZE_CHOICES)

    class Meta:
        verbose_name = 'Item de Pedido'
        verbose_name_plural = 'Ítems de Pedido'

    def __str__(self):
        return f'{self.cantidad} x {self.producto.nombre} ({self.tamano} personas)'

    def unit_price(self) -> Decimal:
        """
        Precio unitario según el tamaño elegido.
        """
        return self.producto.price_for(self.tamano)

    def line_total(self) -> Decimal:
        """
        Total de la línea = unit_price * cantidad.
        """
        return self.unit_price() * self.cantidad
