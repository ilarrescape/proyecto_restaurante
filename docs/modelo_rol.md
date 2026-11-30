# Servicio de roles

## Qué se agregó

Se creó `src/services/rol.py` para administrar los registros de la tabla `rol` sin cambiar el mapeo de `Rol` ni la relación que ya existe con `Usuario`.

El servicio reconoce los nombres que ya usa el proyecto: `ADMIN`, `GERENTE`, `CAJERO`, `MOZO` y `CONSULTA`. Normaliza el nombre quitando espacios y convirtiéndolo a mayúsculas. La descripción es opcional y admite hasta 255 caracteres.

## Funciones

- `list_roles(session, actor_id)`: devuelve los roles ordenados por nombre.
- `create_role(session, actor_id, nombre_rol, descripcion=None)`: crea un rol válido y evita duplicados.
- `update_role(session, actor_id, role_id, nombre_rol, descripcion=None)`: modifica el nombre o descripción y comprueba que el nombre no esté repetido.
- `delete_role(session, actor_id, role_id)`: elimina un rol solo si existe y ningún usuario lo tiene asignado.

Todas las funciones requieren una sesión de SQLAlchemy y un usuario ADMIN como `actor_id`, siguiendo el control de acceso usado por los servicios de administración. Las escrituras usan `session.flush()`; la confirmación o reversión de la transacción queda a cargo del código que abre la sesión, igual que en los otros servicios.

## Compatibilidad con los modelos existentes

El servicio usa los nombres actuales de las clases y columnas:

- `Rol.id_rol`, `Rol.nombre_rol`, `Rol.descripcion` y `Rol.usuarios`.
- `Usuario.id_rol` y `Usuario.rol`.

La relación sigue configurada con `back_populates`: `Rol.usuarios` ↔ `Usuario.rol`. No se cambiaron los modelos ni las claves foráneas. La semilla existente en `sql/seed.sql` ya inserta los cinco roles, y `src/services/auth.py` define los permisos asociados a esos mismos nombres.

## Importación

```python
from src.services.rol import (
    list_roles,
    create_role,
    update_role,
    delete_role,
)
```

Como `sql/seed.sql` ya carga los cinco roles, `create_role` se usa cuando falte uno de esos registros; si ya existe, informa un duplicado. El proyecto aún no conecta estas funciones a una pantalla de administración de roles; se pueden invocar desde otros módulos o desde una futura interfaz.
