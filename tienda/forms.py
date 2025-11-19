from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from .models import Producto, Pedido

# --- Formulario de registro de usuario ---
class RegistroUsuarioForm(UserCreationForm):
    email = forms.EmailField(
        label='Correo electrónico',
        required=True,
        widget=forms.EmailInput(attrs={
            'placeholder': 'correo@ejemplo.com',
            'class': 'form-control'
        })
    )
    
    username = forms.CharField(
        label='Nombre de usuario',
        min_length=4,
        max_length=150,
        help_text='Requerido. Solo letras, números y los símbolos @/./+/-/_',
        widget=forms.TextInput(attrs={
            'placeholder': 'ej: juan123',
            'class': 'form-control'
        })
    )

    password1 = forms.CharField(
        label='Contraseña',
        widget=forms.PasswordInput(attrs={
            'placeholder': 'Debe tener al menos 8 caracteres',
            'class': 'form-control'
        }),
        help_text='La contraseña debe tener al menos 8 caracteres, no ser común ni solo numérica.'
    )

    password2 = forms.CharField(
        label='Confirmar contraseña',
        widget=forms.PasswordInput(attrs={
            'placeholder': 'Confirma la contraseña',
            'class': 'form-control'
        }),
        help_text='Ingresa la misma contraseña para verificar.'
    )

    class Meta:
        model = User
        fields = ['username', 'email', 'password1', 'password2']


# --- Formulario para CRUD de productos ---
class ProductoForm(forms.ModelForm):
    class Meta:
        model = Producto
        fields = [
            'nombre',
            'descripcion',   # Descripción general
            'ingredientes',  # NUEVO
            'preparacion',   # NUEVO
            'imagen',
            'stock',
            'precio_6',
            'precio_12',
            'precio_18',
            'precio_24',
            'precio_30',
        ]
        widgets = {
            'nombre': forms.TextInput(attrs={'class': 'form-control'}),
            'descripcion': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Descripción general de la torta'}),
            'ingredientes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Lista de ingredientes principales'}),
            'preparacion': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'Resumen del proceso de preparación'}),
            'stock': forms.NumberInput(attrs={'class': 'form-control', 'min': 0}),
            'precio_6': forms.NumberInput(attrs={'class': 'form-control', 'min': 0}),
            'precio_12': forms.NumberInput(attrs={'class': 'form-control', 'min': 0}),
            'precio_18': forms.NumberInput(attrs={'class': 'form-control', 'min': 0}),
            'precio_24': forms.NumberInput(attrs={'class': 'form-control', 'min': 0}),
            'precio_30': forms.NumberInput(attrs={'class': 'form-control', 'min': 0}),
        }


# --- Formulario para cambiar estado de pedido (admin) ---
class CambiarEstadoPedidoForm(forms.ModelForm):
    motivo_cancelacion= forms.CharField(
        required=False, label='Motivo (Si se cancela)',
        widget=forms.Textarea(attrs={'rows':2,'class':'form-control','placeholder':'Ej.: Cliente no contesto,direccion incorrecta,etc'})
    )
    class Meta:
        model = Pedido
        fields = ['estado', 'motivo_cancelacion']
        labels = {'estado': 'Cambiar estado'}
        widgets = {
            'estado': forms.Select(attrs={'class': 'form-select'})
        }
