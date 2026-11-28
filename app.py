import os
from datetime import date, datetime, timedelta
import streamlit as st
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from src.database import make_session_factory
from src.models import Usuario, Restaurante, Rol, Empleado
from src.services.auth import authenticate, PERMISSIONS, has_permission
from src.services.admin import create_restaurant, create_user, update_user
from src.services.clientes import (
    create_cliente, create_tipo_cliente, delete_cliente, delete_tipo_cliente,
    list_clientes, list_tipo_clientes, update_cliente, update_tipo_cliente,
)

st.set_page_config(page_title="Gestión de Restaurante", page_icon="🍽️")

@st.cache_resource
def database():
    return make_session_factory()

factory = database()
st.title(os.getenv("APP_NAME", "Gestión de Restaurante"))


def logout():
    st.session_state.clear()
    st.rerun()


def parse_dni(value):
    value = value.strip()
    if not value.isdigit():
        raise ValueError("Ingresá un DNI numérico entre 1000000 y 999999999.")
    return int(value)


def render_clientes():
    st.subheader("Gestión de Clientes")
    clientes_tab, tipos_tab = st.tabs(["Clientes", "Tipos de cliente"])

    with factory() as session:
        tipos = list_tipo_clientes(session)
        clientes = list_clientes(session)
    tipos_por_id = {tipo.id_tipo_cliente: tipo.nombre_tipo_cliente for tipo in tipos}

    with tipos_tab:
        st.markdown("#### Tipos de cliente")
        with st.form("create_tipo_cliente"):
            nuevo_nombre = st.text_input("Nombre del tipo", max_chars=100)
            crear_tipo = st.form_submit_button("Crear tipo")
        if crear_tipo:
            with factory.begin() as session:
                create_tipo_cliente(session, nuevo_nombre)
            st.success("Tipo de cliente creado.")
            st.rerun()

        if tipos:
            tipo_seleccionado = st.selectbox(
                "Tipo para modificar o eliminar", tipos,
                format_func=lambda tipo: tipo.nombre_tipo_cliente,
                key="tipo_cliente_seleccionado",
            )
            with st.form("edit_tipo_cliente"):
                nombre_tipo = st.text_input(
                    "Nombre", value=tipo_seleccionado.nombre_tipo_cliente,
                    max_chars=100,
                )
                guardar_tipo = st.form_submit_button("Guardar cambios")
            if guardar_tipo:
                with factory.begin() as session:
                    update_tipo_cliente(session, tipo_seleccionado.id_tipo_cliente, nombre_tipo)
                st.success("Tipo de cliente actualizado.")
                st.rerun()
            confirmar_tipo = st.checkbox(
                "Confirmo que quiero eliminar este tipo de cliente",
                key="confirmar_eliminar_tipo_cliente",
            )
            if st.button("Eliminar tipo", disabled=not confirmar_tipo):
                with factory.begin() as session:
                    delete_tipo_cliente(session, tipo_seleccionado.id_tipo_cliente)
                st.success("Tipo de cliente eliminado.")
                st.rerun()
        else:
            st.info("Todavía no hay tipos de cliente. Creá uno para poder registrar clientes.")

    with clientes_tab:
        st.markdown("#### Buscar clientes")
        filtro_col1, filtro_col2, filtro_col3 = st.columns(3)
        with filtro_col1:
            dni_filtro_texto = st.text_input("DNI exacto", key="filtro_cliente_dni")
        with filtro_col2:
            texto_filtro = st.text_input("Nombre o apellido", key="filtro_cliente_texto")
        with filtro_col3:
            opciones_tipo = [None] + [tipo.id_tipo_cliente for tipo in tipos]
            filtro_tipo = st.selectbox(
                "Tipo de cliente", opciones_tipo,
                format_func=lambda tipo_id: "Todos" if tipo_id is None else tipos_por_id[tipo_id],
                key="filtro_cliente_tipo",
            )
        dni_filtro = parse_dni(dni_filtro_texto) if dni_filtro_texto.strip() else None
        with factory() as session:
            clientes_filtrados = list_clientes(
                session, dni=dni_filtro, search=texto_filtro,
                id_tipo_cliente=filtro_tipo,
            )
        st.dataframe([
            {"DNI": cliente.dni, "Nombre": cliente.nombre_cliente,
             "Apellido": cliente.apellido_cliente,
             "Fecha de nacimiento": cliente.fecha_nacimiento,
             "Tipo": tipos_por_id.get(cliente.id_tipo_cliente, "(tipo no disponible)")}
            for cliente in clientes_filtrados
        ], use_container_width=True, hide_index=True)

        if tipos:
            st.markdown("#### Registrar cliente")
            with st.form("create_cliente"):
                nuevo_dni_texto = st.text_input("DNI", max_chars=9)
                nuevo_nombre = st.text_input("Nombre", max_chars=100)
                nuevo_apellido = st.text_input("Apellido", max_chars=100)
                nuevo_tipo = st.selectbox(
                    "Tipo", [tipo.id_tipo_cliente for tipo in tipos],
                    format_func=tipos_por_id.get,
                )
                nueva_fecha = st.date_input(
                    "Fecha de nacimiento (opcional)", value=None,
                    min_value=date(1900, 1, 1),
                )
                crear = st.form_submit_button("Crear cliente")
            if crear:
                with factory.begin() as session:
                    create_cliente(
                        session, parse_dni(nuevo_dni_texto), nuevo_nombre, nuevo_apellido,
                        nuevo_tipo, nueva_fecha,
                    )
                st.success("Cliente creado.")
                st.rerun()

        if clientes:
            st.markdown("#### Modificar cliente")
            clientes_por_dni = {cliente.dni: cliente for cliente in clientes}
            dni_editar = st.selectbox(
                "Cliente", list(clientes_por_dni),
                format_func=lambda dni: f"{dni} · {clientes_por_dni[dni].apellido_cliente}, {clientes_por_dni[dni].nombre_cliente}",
                key="cliente_editar_dni",
            )
            cliente_editar = clientes_por_dni[dni_editar]
            with st.form("edit_cliente"):
                dni_nuevo_texto = st.text_input("DNI", value=str(cliente_editar.dni), max_chars=9)
                nombre_editar = st.text_input("Nombre", value=cliente_editar.nombre_cliente, max_chars=100)
                apellido_editar = st.text_input("Apellido", value=cliente_editar.apellido_cliente, max_chars=100)
                tipo_ids = [tipo.id_tipo_cliente for tipo in tipos]
                tipo_editar = st.selectbox(
                    "Tipo", tipo_ids,
                    index=tipo_ids.index(cliente_editar.id_tipo_cliente),
                    format_func=tipos_por_id.get,
                )
                fecha_editar = st.date_input(
                    "Fecha de nacimiento (opcional)", value=cliente_editar.fecha_nacimiento,
                    min_value=date(1900, 1, 1),
                )
                guardar_cliente = st.form_submit_button("Guardar cambios")
            if guardar_cliente:
                with factory.begin() as session:
                    update_cliente(
                        session, cliente_editar.dni, parse_dni(dni_nuevo_texto),
                        nombre_editar, apellido_editar, tipo_editar, fecha_editar,
                    )
                st.success("Cliente actualizado.")
                st.rerun()

            st.markdown("#### Eliminar cliente")
            confirmar_cliente = st.checkbox(
                "Confirmo que quiero eliminar el cliente seleccionado",
                key="confirmar_eliminar_cliente",
            )
            if st.button("Eliminar cliente", disabled=not confirmar_cliente):
                with factory.begin() as session:
                    desvinculados = delete_cliente(session, cliente_editar.dni)
                st.success(
                    f"Cliente eliminado. Se desvincularon {desvinculados} pedido(s); "
                    "sus registros permanecen con cliente vacío."
                )
                st.rerun()
        elif tipos:
            st.info("No hay clientes registrados todavía.")


try:
    if "user_id" not in st.session_state:
        st.subheader("Iniciar sesión")
        with st.form("login"):
            email = st.text_input("Email")
            password = st.text_input("Contraseña", type="password")
            submitted = st.form_submit_button("Ingresar")
        if submitted:
            with factory.begin() as session:
                user_id = authenticate(session, email, password)
            if user_id:
                st.session_state.user_id = user_id
                st.session_state.last_activity = datetime.now()
                st.rerun()
            else:
                st.error("Email o contraseña incorrectos, o cuenta inactiva.")
        st.stop()

    now = datetime.now()
    if now - st.session_state.get("last_activity", now) > timedelta(minutes=int(os.getenv("SESSION_TIMEOUT_MINUTES", "120"))):
        logout()
    st.session_state.last_activity = now
    with factory() as session:
        user = session.get(Usuario, st.session_state.user_id)
        if not user or not user.activo:
            logout()
        role = user.rol.nombre_rol
        st.sidebar.write(f"{user.nombre_completo} · {role}")
    if st.sidebar.button("Cerrar sesión"):
        logout()
    with factory() as session:
        can_manage_clients = has_permission(session, st.session_state.user_id, "clientes")
    if role != "ADMIN" and not can_manage_clients:
        st.success("Sesión iniciada.")
        st.write("Permisos del rol: " + ", ".join(sorted(PERMISSIONS.get(role, set()))))
        st.info("Los módulos operativos todavía no están implementados.")
        st.stop()

    if role == "ADMIN":
        sections = ["Restaurantes", "Usuarios"]
        if can_manage_clients:
            sections.append("Clientes")
        section = st.sidebar.radio("Administración", sections)
    else:
        section = "Clientes"
    if section == "Clientes":
        render_clientes()
        st.stop()
    with factory() as session:
        restaurants = {r.cuit: r.nombre_fantasia for r in session.scalars(select(Restaurante))}
        roles = {r.id_rol: r.nombre_rol for r in session.scalars(select(Rol))}
        employees = {e.dni: f"{e.apellido_empleado}, {e.nombre_empleado}" for e in session.scalars(select(Empleado))}
    if section == "Restaurantes":
        st.subheader("Crear restaurante")
        with st.form("restaurant"):
            cuit = st.text_input("CUIT (11 dígitos)")
            razon = st.text_input("Razón social", max_chars=150)
            nombre = st.text_input("Nombre de fantasía", max_chars=150)
            direccion = st.text_input("Dirección", max_chars=180)
            ciudad = st.text_input("Ciudad", max_chars=100)
            save = st.form_submit_button("Crear restaurante")
        if save:
            with factory.begin() as session:
                create_restaurant(session, st.session_state.user_id, int(cuit), razon, nombre, direccion, ciudad)
            st.success("Restaurante creado. Disponible en la sección Usuarios.")
        st.write([{"CUIT": key, "Nombre": value} for key, value in restaurants.items()])
    else:
        st.subheader("Crear usuario")
        if not roles:
            st.warning("Ejecutá primero python -m scripts.bootstrap para cargar los roles y el administrador.")
            st.stop()
        def assignment_fields(prefix, defaults=None):
            defaults = defaults or (next(iter(roles)), None, None)
            role_ids = list(roles)
            restaurant_ids = [None] + list(restaurants)
            employee_ids = [None] + list(employees)
            role_id = st.selectbox("Rol", role_ids, index=role_ids.index(defaults[0]), format_func=roles.get, key=prefix+"role")
            restaurant_id = st.selectbox("Restaurante", restaurant_ids, index=restaurant_ids.index(defaults[1]), format_func=lambda x: restaurants.get(x, "Sin restaurante"), key=prefix+"restaurant")
            employee_id = st.selectbox("Empleado existente", employee_ids, index=employee_ids.index(defaults[2]), format_func=lambda x: employees.get(x, "Sin empleado"), key=prefix+"employee")
            return role_id, restaurant_id, employee_id
        with st.form("create_user"):
            email = st.text_input("Email", max_chars=80)
            name = st.text_input("Nombre completo", max_chars=150)
            password = st.text_input("Contraseña inicial", type="password")
            role_id, restaurant_id, employee_id = assignment_fields("new")
            save = st.form_submit_button("Crear usuario")
        if save:
            with factory.begin() as session:
                create_user(session, st.session_state.user_id, email, name, password, role_id, restaurant_id, employee_id)
            st.success("Usuario creado.")
        with factory() as session:
            users = list(session.scalars(select(Usuario)))
        selected = st.selectbox("Modificar usuario", users, format_func=lambda u: u.nombre_usuario)
        if selected:
            with st.form(f"edit_{selected.id_usuario}"):
                role_id, restaurant_id, employee_id = assignment_fields(f"edit{selected.id_usuario}", (selected.id_rol, selected.cuit_restaurante, selected.dni_empleado))
                active = st.checkbox("Activo", value=selected.activo)
                save = st.form_submit_button("Guardar rol y vínculos")
            if save:
                with factory.begin() as session:
                    update_user(session, st.session_state.user_id, selected.id_usuario, role_id, restaurant_id, employee_id, active)
                st.success("Usuario actualizado.")
                st.rerun()
except (ValueError, PermissionError) as exc:
    st.error(str(exc))
except SQLAlchemyError:
    st.error("No se pudo completar la operación. Revisá la conexión, el esquema y posibles registros duplicados.")
