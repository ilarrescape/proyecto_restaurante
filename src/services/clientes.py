from datetime import date

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.exc import IntegrityError

from src.models import Cliente, Pedido, TipoCliente


def _required_text(value, field, limit):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} es obligatorio.")
    value = value.strip()
    if len(value) > limit:
        raise ValueError(f"{field} no puede superar {limit} caracteres.")
    return value


def _validate_dni(dni):
    if isinstance(dni, bool) or not isinstance(dni, int) or not 1000000 <= dni <= 999999999:
        raise ValueError("El DNI debe ser un entero entre 1000000 y 999999999.")


def _validate_birth_date(fecha_nacimiento):
    if fecha_nacimiento is not None and not isinstance(fecha_nacimiento, date):
        raise ValueError("La fecha de nacimiento debe ser una fecha válida o quedar vacía.")


def list_tipo_clientes(session, search=None):
    """Lista tipos de cliente, con búsqueda parcial opcional por nombre."""
    statement = select(TipoCliente).order_by(TipoCliente.nombre_tipo_cliente)
    if search and search.strip():
        statement = statement.where(TipoCliente.nombre_tipo_cliente.ilike(f"%{search.strip()}%"))
    return list(session.scalars(statement))


def get_tipo_cliente(session, tipo_cliente_id):
    """Obtiene un tipo por su clave primaria."""
    return session.get(TipoCliente, tipo_cliente_id)


def create_tipo_cliente(session, nombre_tipo_cliente):
    """Crea un tipo y traduce duplicados de nombre a un error de validación."""
    nombre = _required_text(nombre_tipo_cliente, "El nombre del tipo de cliente", 100)
    if session.scalar(select(TipoCliente.id_tipo_cliente).where(
        func.lower(TipoCliente.nombre_tipo_cliente) == nombre.lower()
    )):
        raise ValueError("Ya existe un tipo de cliente con ese nombre.")
    tipo = TipoCliente(nombre_tipo_cliente=nombre)
    session.add(tipo)
    try:
        session.flush()
    except IntegrityError as exc:
        raise ValueError("Ya existe un tipo de cliente con ese nombre.") from exc
    return tipo


def update_tipo_cliente(session, tipo_cliente_id, nombre_tipo_cliente):
    """Actualiza el nombre, permitiendo conservar el nombre actual."""
    tipo = session.get(TipoCliente, tipo_cliente_id)
    if tipo is None:
        raise ValueError("El tipo de cliente no existe.")
    nombre = _required_text(nombre_tipo_cliente, "El nombre del tipo de cliente", 100)
    duplicate = session.scalar(select(TipoCliente.id_tipo_cliente).where(
        func.lower(TipoCliente.nombre_tipo_cliente) == nombre.lower(),
        TipoCliente.id_tipo_cliente != tipo_cliente_id,
    ))
    if duplicate is not None:
        raise ValueError("Ya existe otro tipo de cliente con ese nombre.")
    tipo.nombre_tipo_cliente = nombre
    try:
        session.flush()
    except IntegrityError as exc:
        raise ValueError("Ya existe otro tipo de cliente con ese nombre.") from exc
    return tipo


def delete_tipo_cliente(session, tipo_cliente_id):
    """Elimina un tipo solo si no está asociado a clientes."""
    tipo = session.get(TipoCliente, tipo_cliente_id)
    if tipo is None:
        raise ValueError("El tipo de cliente no existe.")
    if session.scalar(select(Cliente.dni).where(
        Cliente.id_tipo_cliente == tipo_cliente_id
    ).limit(1)) is not None:
        raise ValueError("No se puede eliminar el tipo de cliente porque tiene clientes asociados.")
    try:
        # El savepoint permite traducir la restricción FK sin dejar inválida la sesión externa.
        with session.begin_nested():
            session.execute(delete(TipoCliente).where(
                TipoCliente.id_tipo_cliente == tipo_cliente_id
            ))
            session.flush()
    except IntegrityError as exc:
        raise ValueError("No se puede eliminar el tipo de cliente porque tiene clientes asociados.") from exc
    return True


def list_clientes(session, dni=None, search=None, id_tipo_cliente=None, incluir_pedidos=False):
    """Lista clientes, filtrando por DNI, texto de nombre/apellido y/o tipo."""
    statement = select(Cliente).order_by(Cliente.apellido_cliente, Cliente.nombre_cliente)
    if dni is not None:
        _validate_dni(dni)
        statement = statement.where(Cliente.dni == dni)
    if search and search.strip():
        term = f"%{search.strip()}%"
        statement = statement.where(or_(
            Cliente.nombre_cliente.ilike(term),
            Cliente.apellido_cliente.ilike(term),
        ))
    if id_tipo_cliente is not None:
        statement = statement.where(Cliente.id_tipo_cliente == id_tipo_cliente)
    clientes = list(session.scalars(statement))
    if incluir_pedidos:
        # Carga explícita evita depender de que la sesión siga abierta fuera del servicio.
        for cliente in clientes:
            cliente.pedidos = list(session.scalars(
                select(Pedido).where(Pedido.dni_cliente == cliente.dni).order_by(Pedido.fecha_hora.desc())
            ))
    return clientes


def get_cliente(session, dni, incluir_pedidos=False):
    """Obtiene un cliente por DNI y, opcionalmente, carga sus pedidos."""
    _validate_dni(dni)
    cliente = session.get(Cliente, dni)
    if cliente is not None and incluir_pedidos:
        cliente.pedidos = list(session.scalars(
            select(Pedido).where(Pedido.dni_cliente == dni).order_by(Pedido.fecha_hora.desc())
        ))
    return cliente


def list_pedidos_cliente(session, dni):
    """Devuelve los pedidos asociados al DNI indicado, del más reciente al más antiguo."""
    _validate_dni(dni)
    if session.get(Cliente, dni) is None:
        raise ValueError("El cliente no existe.")
    return list(session.scalars(
        select(Pedido).where(Pedido.dni_cliente == dni).order_by(Pedido.fecha_hora.desc())
    ))


def create_cliente(session, dni, nombre_cliente, apellido_cliente, id_tipo_cliente,
                   fecha_nacimiento=None):
    """Crea un cliente validando DNI, textos, fecha opcional y tipo existente."""
    _validate_dni(dni)
    nombre = _required_text(nombre_cliente, "El nombre del cliente", 100)
    apellido = _required_text(apellido_cliente, "El apellido del cliente", 100)
    _validate_birth_date(fecha_nacimiento)
    if session.get(TipoCliente, id_tipo_cliente) is None:
        raise ValueError("El tipo de cliente no existe.")
    if session.get(Cliente, dni) is not None:
        raise ValueError("Ya existe un cliente con ese DNI.")
    cliente = Cliente(dni=dni, nombre_cliente=nombre, apellido_cliente=apellido,
                      fecha_nacimiento=fecha_nacimiento, id_tipo_cliente=id_tipo_cliente)
    session.add(cliente)
    try:
        session.flush()
    except IntegrityError as exc:
        raise ValueError("No se pudo crear el cliente: el DNI ya existe o el tipo de cliente dejó de estar disponible.") from exc
    return cliente


def update_cliente(session, dni, nuevo_dni, nombre_cliente, apellido_cliente,
                   id_tipo_cliente, fecha_nacimiento=None):
    """Actualiza datos del cliente y permite cambiar el DNI si sigue siendo único."""
    _validate_dni(dni)
    _validate_dni(nuevo_dni)
    cliente = session.get(Cliente, dni)
    if cliente is None:
        raise ValueError("El cliente no existe.")
    nombre = _required_text(nombre_cliente, "El nombre del cliente", 100)
    apellido = _required_text(apellido_cliente, "El apellido del cliente", 100)
    _validate_birth_date(fecha_nacimiento)
    if session.get(TipoCliente, id_tipo_cliente) is None:
        raise ValueError("El tipo de cliente no existe.")
    if nuevo_dni != dni and session.get(Cliente, nuevo_dni) is not None:
        raise ValueError("Ya existe otro cliente con ese DNI.")
    cliente.dni = nuevo_dni
    cliente.nombre_cliente = nombre
    cliente.apellido_cliente = apellido
    cliente.fecha_nacimiento = fecha_nacimiento
    cliente.id_tipo_cliente = id_tipo_cliente
    try:
        session.flush()
    except IntegrityError as exc:
        raise ValueError("No se pudo actualizar el cliente: el DNI ya existe o el tipo de cliente dejó de estar disponible.") from exc
    return cliente


def delete_cliente(session, dni):
    """Elimina al cliente; los pedidos asociados quedan sin cliente (dni_cliente NULL)."""
    _validate_dni(dni)
    cliente = session.get(Cliente, dni)
    if cliente is None:
        raise ValueError("El cliente no existe.")
    pedidos_count = session.scalar(select(func.count()).select_from(Pedido).where(
        Pedido.dni_cliente == dni
    )) or 0
    try:
        # Se hace explícito para asegurar el comportamiento de ON DELETE SET NULL.
        with session.begin_nested():
            session.execute(update(Pedido).where(Pedido.dni_cliente == dni).values(dni_cliente=None))
            session.execute(delete(Cliente).where(Cliente.dni == dni))
            session.flush()
    except IntegrityError as exc:
        raise ValueError("No se pudo eliminar el cliente por una restricción de integridad.") from exc
    return pedidos_count
