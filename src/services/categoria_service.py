from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.models import Categoria, Producto


def _limpiar_nombre(nombre):
    nombre = (nombre or "").strip()
    if not nombre:
        raise ValueError("Debe completar el nombre de la categoría.")
    if len(nombre) > 100:
        raise ValueError("El nombre de la categoría no puede superar 100 caracteres.")
    return nombre


def _limpiar_descripcion(descripcion):
    descripcion = (descripcion or "").strip()
    if len(descripcion) > 255:
        raise ValueError("La descripción no puede superar 255 caracteres.")
    return descripcion or None


def crear_categoria(session: Session, nombre, descripcion=None):
    nombre = _limpiar_nombre(nombre)
    descripcion = _limpiar_descripcion(descripcion)

    if session.scalar(select(Categoria.id_categoria).where(Categoria.nombre_categoria == nombre)) is not None:
        raise ValueError("Ya existe una categoría con ese nombre.")

    categoria = Categoria(nombre_categoria=nombre, descripcion_categoria=descripcion)

    try:
        session.add(categoria)
        session.commit()
        session.refresh(categoria)
        return categoria
    except IntegrityError:
        session.rollback()
        return None


def listar_categorias(session: Session):
    return list(session.scalars(select(Categoria).order_by(Categoria.nombre_categoria)))


def buscar_categoria(session: Session, id_categoria):
    return session.get(Categoria, id_categoria)


def buscar_categoria_por_nombre(session: Session, nombre):
    return session.scalar(select(Categoria).where(Categoria.nombre_categoria == nombre.strip()))


def buscar_categorias_por_texto(session: Session, texto):
    texto = (texto or "").strip()
    if not texto:
        return []
    return list(
        session.scalars(
            select(Categoria)
            .where(Categoria.nombre_categoria.like(f"%{texto}%"))
            .order_by(Categoria.nombre_categoria)
        )
    )


def modificar_categoria(session: Session, id_categoria, nombre, descripcion=None):
    categoria = buscar_categoria(session, id_categoria)
    if categoria is None:
        return None

    nombre = _limpiar_nombre(nombre)
    descripcion = _limpiar_descripcion(descripcion)

    duplicado = session.scalar(
        select(Categoria.id_categoria).where(
            Categoria.nombre_categoria == nombre,
            Categoria.id_categoria != id_categoria,
        )
    )
    if duplicado is not None:
        raise ValueError("Ya existe una categoría con ese nombre.")

    categoria.nombre_categoria = nombre
    categoria.descripcion_categoria = descripcion

    try:
        session.commit()
        session.refresh(categoria)
        return categoria
    except IntegrityError:
        session.rollback()
        return None


def eliminar_categoria(session: Session, id_categoria):
    categoria = buscar_categoria(session, id_categoria)
    if categoria is None:
        return False

    con_productos = session.scalar(
        select(Producto.id_producto)
        .where(Producto.id_categoria_producto == id_categoria)
        .limit(1)
    )
    if con_productos is not None:
        raise ValueError("No se puede eliminar: la categoría tiene productos asociados.")

    try:
        session.delete(categoria)
        session.commit()
        return True
    except IntegrityError:
        session.rollback()
        return False


def listar_categorias_con_cantidad_productos(session: Session):
    filas = session.execute(
        select(Categoria, func.count(Producto.id_producto))
        .outerjoin(Producto, Producto.id_categoria_producto == Categoria.id_categoria)
        .group_by(Categoria.id_categoria)
        .order_by(Categoria.nombre_categoria)
    ).all()
    return [
        {
            "id_categoria": categoria.id_categoria,
            "nombre_categoria": categoria.nombre_categoria,
            "cantidad_productos": cantidad,
        }
        for categoria, cantidad in filas
    ]
