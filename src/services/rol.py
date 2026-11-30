from sqlalchemy import select

from src.models import Rol, Usuario
from src.services.auth import require_admin


ROLES_VALIDOS = ("ADMIN", "GERENTE", "CAJERO", "MOZO", "CONSULTA")


def _normalizar_nombre(nombre):
    if not isinstance(nombre, str):
        raise ValueError("Ingresá un nombre de rol válido.")
    nombre = nombre.strip().upper()
    if nombre not in ROLES_VALIDOS:
        opciones = ", ".join(ROLES_VALIDOS)
        raise ValueError(f"El rol debe ser uno de estos valores: {opciones}.")
    return nombre


def _normalizar_descripcion(descripcion):
    if descripcion is None:
        return None
    if not isinstance(descripcion, str):
        raise ValueError("La descripción del rol debe ser texto.")
    descripcion = descripcion.strip()
    if len(descripcion) > 255:
        raise ValueError("La descripción del rol admite hasta 255 caracteres.")
    return descripcion or None


def list_roles(session, actor_id):
    """Devuelve los roles ordenados por nombre. Solo ADMIN puede consultarlos."""
    require_admin(session, actor_id)
    return list(session.scalars(select(Rol).order_by(Rol.nombre_rol)))


def create_role(session, actor_id, nombre_rol, descripcion=None):
    """Crea uno de los cinco roles definidos por el proyecto."""
    require_admin(session, actor_id)
    nombre_rol = _normalizar_nombre(nombre_rol)
    descripcion = _normalizar_descripcion(descripcion)

    existing = session.scalar(
        select(Rol.id_rol).where(Rol.nombre_rol == nombre_rol)
    )
    if existing is not None:
        raise ValueError("Ya existe un rol con ese nombre.")

    rol = Rol(nombre_rol=nombre_rol, descripcion=descripcion)
    session.add(rol)
    session.flush()
    return rol


def update_role(session, actor_id, role_id, nombre_rol, descripcion=None):
    """Actualiza el nombre y la descripción de un rol existente."""
    require_admin(session, actor_id)
    rol = session.get(Rol, role_id)
    if rol is None:
        raise ValueError("El rol no existe.")

    nombre_rol = _normalizar_nombre(nombre_rol)
    descripcion = _normalizar_descripcion(descripcion)
    duplicate = session.scalar(
        select(Rol.id_rol).where(
            Rol.nombre_rol == nombre_rol,
            Rol.id_rol != role_id,
        )
    )
    if duplicate is not None:
        raise ValueError("Ya existe otro rol con ese nombre.")

    rol.nombre_rol = nombre_rol
    rol.descripcion = descripcion
    session.flush()
    return rol


def delete_role(session, actor_id, role_id):
    """Elimina el rol si existe y ningún usuario lo tiene asignado."""
    require_admin(session, actor_id)
    rol = session.get(Rol, role_id)
    if rol is None:
        raise ValueError("El rol no existe.")

    assigned_user = session.scalar(
        select(Usuario.id_usuario)
        .where(Usuario.id_rol == role_id)
        .limit(1)
    )
    if assigned_user is not None:
        raise ValueError(
            "No se puede eliminar el rol porque está asignado a uno o más usuarios."
        )

    session.delete(rol)
    session.flush()
