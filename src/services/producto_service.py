from decimal import Decimal, InvalidOperation

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.models import Categoria, DetallePedido, Producto, Restaurante


def _limpiar_texto(valor, campo, longitud):
    valor = (valor or "").strip()
    if not valor:
        raise ValueError(f"Debe completar {campo}.")
    if len(valor) > longitud:
        raise ValueError(f"{campo} no puede superar {longitud} caracteres.")
    return valor


def _normalizar_precio(precio):
    try:
        valor = Decimal(str(precio)).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError("El precio debe ser un número válido.")
    if valor < 0:
        raise ValueError("El precio unitario no puede ser negativo.")
    return valor


def _validar_referencias(session, id_categoria, cuit_restaurante):
    if session.get(Categoria, id_categoria) is None:
        raise ValueError("La categoría seleccionada no existe.")
    if session.get(Restaurante, cuit_restaurante) is None:
        raise ValueError("El restaurante seleccionado no existe.")


def _validar_descripcion(descripcion):
    descripcion = (descripcion or "").strip()
    if len(descripcion) > 255:
        raise ValueError("La descripción no puede superar 255 caracteres.")
    return descripcion or None


def crear_producto(
    session: Session,
    nombre,
    precio_unitario,
    id_categoria_producto,
    cuit_restaurante,
    descripcion=None,
    activo=True,
):
    nombre = _limpiar_texto(nombre, "el nombre del producto", 150)
    descripcion = _validar_descripcion(descripcion)
    precio = _normalizar_precio(precio_unitario)
    _validar_referencias(session, id_categoria_producto, cuit_restaurante)

    duplicado = session.scalar(
        select(Producto.id_producto).where(
            Producto.cuit_restaurante == cuit_restaurante,
            Producto.nombre_producto == nombre,
        )
    )
    if duplicado is not None:
        raise ValueError("Ya existe un producto con ese nombre en el restaurante.")

    producto = Producto(
        nombre_producto=nombre,
        descripcion=descripcion,
        precio_unitario=precio,
        id_categoria_producto=id_categoria_producto,
        cuit_restaurante=cuit_restaurante,
        activo=bool(activo),
    )

    try:
        session.add(producto)
        session.commit()
        session.refresh(producto)
        return producto
    except IntegrityError:
        session.rollback()
        return None


def listar_productos(session: Session, cuit_restaurante=None, solo_activos=False):
    sentencia = select(Producto)
    if cuit_restaurante is not None:
        sentencia = sentencia.where(Producto.cuit_restaurante == cuit_restaurante)
    if solo_activos:
        sentencia = sentencia.where(Producto.activo.is_(True))
    return list(session.scalars(sentencia.order_by(Producto.nombre_producto)))


def listar_productos_por_restaurante(session: Session, cuit_restaurante):
    return listar_productos(session, cuit_restaurante=cuit_restaurante)


def listar_productos_por_categoria(session: Session, id_categoria):
    return list(
        session.scalars(
            select(Producto)
            .where(Producto.id_categoria_producto == id_categoria)
            .order_by(Producto.nombre_producto)
        )
    )


def buscar_producto(session: Session, id_producto):
    return session.get(Producto, id_producto)


def buscar_producto_por_nombre(session: Session, nombre, cuit_restaurante=None):
    sentencia = select(Producto).where(Producto.nombre_producto == nombre.strip())
    if cuit_restaurante is not None:
        sentencia = sentencia.where(Producto.cuit_restaurante == cuit_restaurante)
    return session.scalar(sentencia)


def buscar_productos_por_texto(session: Session, texto, cuit_restaurante=None):
    texto = (texto or "").strip()
    if not texto:
        return []
    sentencia = select(Producto).where(Producto.nombre_producto.like(f"%{texto}%"))
    if cuit_restaurante is not None:
        sentencia = sentencia.where(Producto.cuit_restaurante == cuit_restaurante)
    return list(session.scalars(sentencia.order_by(Producto.nombre_producto)))


def modificar_producto(
    session: Session,
    id_producto,
    nombre,
    precio_unitario,
    id_categoria_producto,
    cuit_restaurante,
    descripcion=None,
    activo=None,
):
    producto = buscar_producto(session, id_producto)
    if producto is None:
        return None

    nombre = _limpiar_texto(nombre, "el nombre del producto", 150)
    descripcion = _validar_descripcion(descripcion)
    precio = _normalizar_precio(precio_unitario)
    _validar_referencias(session, id_categoria_producto, cuit_restaurante)

    duplicado = session.scalar(
        select(Producto.id_producto).where(
            Producto.cuit_restaurante == cuit_restaurante,
            Producto.nombre_producto == nombre,
            Producto.id_producto != id_producto,
        )
    )
    if duplicado is not None:
        raise ValueError("Ya existe un producto con ese nombre en el restaurante.")

    producto.nombre_producto = nombre
    producto.descripcion = descripcion
    producto.precio_unitario = precio
    producto.id_categoria_producto = id_categoria_producto
    producto.cuit_restaurante = cuit_restaurante
    if activo is not None:
        producto.activo = bool(activo)

    try:
        session.commit()
        session.refresh(producto)
        return producto
    except IntegrityError:
        session.rollback()
        return None


def cambiar_estado_producto(session: Session, id_producto, activo):
    producto = buscar_producto(session, id_producto)
    if producto is None:
        return None
    producto.activo = bool(activo)
    try:
        session.commit()
        session.refresh(producto)
        return producto
    except IntegrityError:
        session.rollback()
        return None


def activar_producto(session: Session, id_producto):
    return cambiar_estado_producto(session, id_producto, True)


def desactivar_producto(session: Session, id_producto):
    return cambiar_estado_producto(session, id_producto, False)


def eliminar_producto(session: Session, id_producto):
    producto = buscar_producto(session, id_producto)
    if producto is None:
        return False

    en_ventas = session.scalar(
        select(DetallePedido.id_producto)
        .where(DetallePedido.id_producto == id_producto)
        .limit(1)
    )
    if en_ventas is not None:
        raise ValueError("No se puede eliminar: el producto ya figura en pedidos. Desactivelo.")

    try:
        session.delete(producto)
        session.commit()
        return True
    except IntegrityError:
        session.rollback()
        return False
