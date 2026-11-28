from datetime import date

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from src.models import (
    Base, Ciudad, Cliente, Empleado, EstadoPedido, Pedido, Restaurante,
    TipoCliente, TipoComprobante,
)
from src.services.clientes import (
    create_cliente, create_tipo_cliente, delete_cliente, delete_tipo_cliente,
    get_cliente, get_tipo_cliente, list_clientes, list_pedidos_cliente,
    list_tipo_clientes, update_cliente, update_tipo_cliente,
)


@pytest.fixture
def session():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        yield db


def create_order_fixture(session, cliente):
    city = Ciudad(nombre_ciudad="Rosario")
    session.add(city)
    session.flush()
    restaurant = Restaurante(
        cuit=30123456789, razon_social="Empresa", nombre_fantasia="Local",
        direccion="Calle 1", id_ciudad=city.id_ciudad,
    )
    employee = Empleado(
        dni=20123456, nombre_empleado="Ana", apellido_empleado="Pérez",
        fecha_nacimiento=date(1990, 1, 1),
    )
    comprobante = TipoComprobante(nombre_tipo_comprobante="Ticket")
    estado = EstadoPedido(nombre_estado="Pendiente")
    session.add_all([restaurant, employee, comprobante, estado])
    session.flush()
    order = Pedido(
        id_tipo_comprobante=comprobante.id_tipo_comprobante,
        cuit_restaurante=restaurant.cuit, dni_empleado=employee.dni,
        dni_cliente=cliente.dni, id_estado=estado.id_estado,
    )
    session.add(order)
    session.flush()
    return order


def test_tipo_cliente_crud_and_validation(session):
    frecuente = create_tipo_cliente(session, "Frecuente")
    ocasional = create_tipo_cliente(session, "Ocasional")
    assert [tipo.nombre_tipo_cliente for tipo in list_tipo_clientes(session, "cuen")] == ["Frecuente"]
    assert get_tipo_cliente(session, frecuente.id_tipo_cliente).nombre_tipo_cliente == "Frecuente"

    assert update_tipo_cliente(session, frecuente.id_tipo_cliente, "Frecuente").nombre_tipo_cliente == "Frecuente"
    assert update_tipo_cliente(session, frecuente.id_tipo_cliente, "Habitual").nombre_tipo_cliente == "Habitual"
    with pytest.raises(ValueError, match="Ya existe"):
        create_tipo_cliente(session, "Ocasional")
    with pytest.raises(ValueError, match="Ya existe"):
        update_tipo_cliente(session, frecuente.id_tipo_cliente, "Ocasional")
    with pytest.raises(ValueError, match="obligatorio"):
        create_tipo_cliente(session, "  ")
    with pytest.raises(ValueError, match="100 caracteres"):
        create_tipo_cliente(session, "x" * 101)

    assert delete_tipo_cliente(session, ocasional.id_tipo_cliente)
    assert get_tipo_cliente(session, ocasional.id_tipo_cliente) is None


def test_tipo_cliente_cannot_be_deleted_with_associated_client(session):
    tipo = create_tipo_cliente(session, "Frecuente")
    create_cliente(session, 12345678, "Ana", "Pérez", tipo.id_tipo_cliente)
    with pytest.raises(ValueError, match="clientes asociados"):
        delete_tipo_cliente(session, tipo.id_tipo_cliente)


def test_cliente_crud_search_and_validation(session):
    tipo = create_tipo_cliente(session, "Frecuente")
    otro_tipo = create_tipo_cliente(session, "Ocasional")
    ana = create_cliente(session, 12345678, "Ana", "Pérez", tipo.id_tipo_cliente)
    create_cliente(session, 22345678, "Juan", "Gómez", otro_tipo.id_tipo_cliente, date(1985, 5, 3))

    assert get_cliente(session, ana.dni).fecha_nacimiento is None
    assert len(list_clientes(session, search="ana")) == 1
    assert len(list_clientes(session, search="Gó")) == 1
    assert [c.dni for c in list_clientes(session, dni=ana.dni)] == [ana.dni]
    assert [c.dni for c in list_clientes(session, id_tipo_cliente=otro_tipo.id_tipo_cliente)] == [22345678]

    updated = update_cliente(
        session, ana.dni, 12345679, "Ana María", "Pérez", otro_tipo.id_tipo_cliente,
        date(1992, 4, 2),
    )
    assert updated.dni == 12345679
    assert updated.nombre_cliente == "Ana María"
    assert updated.fecha_nacimiento == date(1992, 4, 2)
    assert updated.id_tipo_cliente == otro_tipo.id_tipo_cliente

    with pytest.raises(ValueError, match="entre 1000000 y 999999999"):
        create_cliente(session, 999999, "Inválido", "DNI", tipo.id_tipo_cliente)
    with pytest.raises(ValueError, match="Ya existe"):
        create_cliente(session, 22345678, "Duplicado", "DNI", tipo.id_tipo_cliente)
    with pytest.raises(ValueError, match="obligatorio"):
        create_cliente(session, 32345678, " ", "Apellido", tipo.id_tipo_cliente)
    with pytest.raises(ValueError, match="no existe"):
        create_cliente(session, 32345678, "Nombre", "Apellido", 999)
    with pytest.raises(ValueError, match="Ya existe"):
        update_cliente(session, 12345679, 22345678, "Ana", "Pérez", tipo.id_tipo_cliente)


def test_cliente_orders_and_delete_unlinks_them(session):
    tipo = create_tipo_cliente(session, "Frecuente")
    cliente = create_cliente(session, 12345678, "Ana", "Pérez", tipo.id_tipo_cliente)
    pedido = create_order_fixture(session, cliente)

    assert [p.id_pedido for p in list_pedidos_cliente(session, cliente.dni)] == [pedido.id_pedido]
    assert [p.id_pedido for p in get_cliente(session, cliente.dni, incluir_pedidos=True).pedidos] == [pedido.id_pedido]
    assert [c.dni for c in list_clientes(session, incluir_pedidos=True) if c.pedidos] == [cliente.dni]

    assert delete_cliente(session, cliente.dni) == 1
    assert session.get(Cliente, cliente.dni) is None
    assert session.scalar(select(Pedido.dni_cliente).where(Pedido.id_pedido == pedido.id_pedido)) is None


def test_delete_cliente_requires_existing_record(session):
    with pytest.raises(ValueError, match="no existe"):
        delete_cliente(session, 12345678)
