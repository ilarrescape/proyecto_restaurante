from datetime import date

import streamlit as st
from sqlalchemy import cast, or_, select, String

from src.models import (
    Cargo,
    Empleado,
    Pedido,
    RestauranteCargoEmpleado,
    Rol,
    Usuario,
)
from src.services.auth import require_admin


def _validar_datos(dni, nombre, apellido, fecha_nacimiento):
    try:
        dni = int(str(dni).strip())
    except (TypeError, ValueError):
        raise ValueError("El DNI debe contener solo números.") from None
    if not 1_000_000 <= dni <= 999_999_999:
        raise ValueError("El DNI debe tener entre 7 y 9 dígitos.")

    nombre = nombre.strip() if isinstance(nombre, str) else ""
    apellido = apellido.strip() if isinstance(apellido, str) else ""
    if not nombre or len(nombre) > 100:
        raise ValueError("Ingresá un nombre de hasta 100 caracteres.")
    if not apellido or len(apellido) > 100:
        raise ValueError("Ingresá un apellido de hasta 100 caracteres.")
    if not isinstance(fecha_nacimiento, date):
        raise ValueError("Ingresá una fecha de nacimiento válida.")
    if fecha_nacimiento > date.today():
        raise ValueError("La fecha de nacimiento no puede ser futura.")
    return dni, nombre, apellido, fecha_nacimiento


def list_employees(session, actor_id):
    """Lista empleados ordenados por apellido y nombre. Solo ADMIN puede acceder."""
    require_admin(session, actor_id)
    return list(session.scalars(
        select(Empleado).order_by(Empleado.apellido_empleado, Empleado.nombre_empleado)
    ))


def search_employees(session, actor_id, query):
    """Busca por DNI (parcial) o por nombre/apellido."""
    require_admin(session, actor_id)
    query = (query or "").strip()
    statement = select(Empleado)
    if query:
        pattern = f"%{query}%"
        statement = statement.where(or_(
            cast(Empleado.dni, String).like(pattern),
            Empleado.nombre_empleado.ilike(pattern),
            Empleado.apellido_empleado.ilike(pattern),
        ))
    statement = statement.order_by(Empleado.apellido_empleado, Empleado.nombre_empleado)
    return list(session.scalars(statement))


def employee_job_titles(session, actor_id, dni):
    """Devuelve los cargos laborales y el rol de acceso asociado, si existe."""
    require_admin(session, actor_id)
    titles = list(session.scalars(
        select(Cargo.nombre_cargo)
        .join(RestauranteCargoEmpleado, RestauranteCargoEmpleado.id_cargo == Cargo.id_cargo)
        .where(RestauranteCargoEmpleado.dni_empleado == dni)
        .distinct()
        .order_by(Cargo.nombre_cargo)
    ))
    access_role = session.scalar(
        select(Rol.nombre_rol)
        .join(Usuario, Usuario.id_rol == Rol.id_rol)
        .where(Usuario.dni_empleado == dni)
    )
    return {"cargos": titles, "rol_usuario": access_role}


def create_employee(session, actor_id, dni, nombre_empleado, apellido_empleado, fecha_nacimiento):
    require_admin(session, actor_id)
    dni, nombre_empleado, apellido_empleado, fecha_nacimiento = _validar_datos(
        dni, nombre_empleado, apellido_empleado, fecha_nacimiento
    )
    if session.get(Empleado, dni) is not None:
        raise ValueError("Ya existe un empleado con ese DNI.")
    empleado = Empleado(
        dni=dni,
        nombre_empleado=nombre_empleado,
        apellido_empleado=apellido_empleado,
        fecha_nacimiento=fecha_nacimiento,
    )
    session.add(empleado)
    session.flush()
    return empleado


def update_employee(session, actor_id, dni, nombre_empleado, apellido_empleado, fecha_nacimiento):
    require_admin(session, actor_id)
    dni, nombre_empleado, apellido_empleado, fecha_nacimiento = _validar_datos(
        dni, nombre_empleado, apellido_empleado, fecha_nacimiento
    )
    empleado = session.get(Empleado, dni)
    if empleado is None:
        raise ValueError("No se encontró un empleado con ese DNI.")
    empleado.nombre_empleado = nombre_empleado
    empleado.apellido_empleado = apellido_empleado
    empleado.fecha_nacimiento = fecha_nacimiento
    session.flush()
    return empleado


def delete_employee(session, actor_id, dni):
    require_admin(session, actor_id)
    empleado = session.get(Empleado, int(dni))
    if empleado is None:
        raise ValueError("No se encontró un empleado con ese DNI.")
    related_order = session.scalar(
        select(Pedido.id_pedido).where(Pedido.dni_empleado == empleado.dni).limit(1)
    )
    if related_order is not None:
        raise ValueError("No se puede eliminar: el empleado tiene pedidos asociados.")
    session.delete(empleado)
    session.flush()


@st.dialog("Confirmar operación")
def _confirm_dialog(session_factory, actor_id):
    pending = st.session_state.get("empleado_pending_action")
    if not pending:
        st.info("No hay ninguna operación pendiente.")
        return
    st.write(pending["prompt"])
    col_confirm, col_cancel = st.columns(2)
    if col_confirm.button("Confirmar", type="primary", use_container_width=True):
        try:
            with session_factory.begin() as session:
                if pending["action"] == "create":
                    create_employee(session, actor_id, **pending["data"])
                elif pending["action"] == "update":
                    update_employee(session, actor_id, **pending["data"])
                else:
                    delete_employee(session, actor_id, pending["dni"])
            st.session_state.pop("empleado_pending_action", None)
            st.session_state["empleado_notice"] = "Operación realizada correctamente."
            st.rerun()
        except (ValueError, PermissionError) as exc:
            st.error(str(exc))
    if col_cancel.button("Cancelar", use_container_width=True):
        st.session_state.pop("empleado_pending_action", None)
        st.rerun()


def render_employees(session_factory, actor_id):
    """Renderiza una pantalla Streamlit de empleados con confirmación modal."""
    st.markdown(
        """
        <style>
        .stApp { background: #202326; color: #dce1e5; }
        [data-testid="stSidebar"] { background: #2b2f33; }
        div.stButton > button[kind="primary"],
        div.stFormSubmitButton > button[kind="primary"] {
            background: #d96b27; border-color: #d96b27; color: #17191b;
        }
        div.stButton > button, div.stFormSubmitButton > button {
            border-color: #737b82; color: #e2e6e9;
        }
        div[data-testid="stDialog"] { background: #2b2f33; }
        </style>
        """,
        unsafe_allow_html=True,
    )
    st.title("Gestión de empleados")
    st.caption("Alta, modificación, búsqueda y baja de empleados.")

    notice = st.session_state.pop("empleado_notice", None)
    if notice:
        st.success(notice)

    with st.expander("Dar de alta un empleado", expanded=False):
        with st.form("empleado_create_form"):
            dni = st.text_input("DNI", key="empleado_new_dni")
            nombre = st.text_input("Nombre", max_chars=100, key="empleado_new_nombre")
            apellido = st.text_input("Apellido", max_chars=100, key="empleado_new_apellido")
            nacimiento = st.date_input("Fecha de nacimiento", max_value=date.today(), key="empleado_new_nacimiento")
            submitted = st.form_submit_button("Continuar", type="primary")
        if submitted:
            try:
                data = dict(dni=dni, nombre_empleado=nombre, apellido_empleado=apellido,
                            fecha_nacimiento=nacimiento)
                _validar_datos(dni, nombre, apellido, nacimiento)
                st.session_state["empleado_pending_action"] = {
                    "action": "create", "data": data,
                    "prompt": f"¿Confirmás el alta de {nombre.strip()} {apellido.strip()} (DNI {dni})?",
                }
                _confirm_dialog(session_factory, actor_id)
            except (ValueError, PermissionError) as exc:
                st.error(str(exc))

    search = st.text_input("Buscar por DNI o nombre", key="empleado_search")
    try:
        with session_factory() as session:
            employees = search_employees(session, actor_id, search)
            rows = []
            for employee in employees:
                info = employee_job_titles(session, actor_id, employee.dni)
                rows.append({
                    "DNI": employee.dni,
                    "Nombre": employee.nombre_empleado,
                    "Apellido": employee.apellido_empleado,
                    "Nacimiento": employee.fecha_nacimiento,
                    "Cargo(s)": ", ".join(info["cargos"]) or "Sin cargo asignado",
                    "Rol de usuario": info["rol_usuario"] or "Sin usuario vinculado",
                })
        st.dataframe(rows, hide_index=True, use_container_width=True)
        if employees:
            selected_dni = st.selectbox(
                "Empleado para modificar o eliminar",
                [employee.dni for employee in employees],
                format_func=lambda dni_value: next(
                    f"{e.apellido_empleado}, {e.nombre_empleado} · {e.dni}"
                    for e in employees if e.dni == dni_value
                ),
            )
            selected = next(e for e in employees if e.dni == selected_dni)
            col_edit, col_delete = st.columns(2)
            with col_edit:
                with st.form("empleado_update_form"):
                    st.text_input("DNI", value=str(selected.dni), disabled=True)
                    nombre_edit = st.text_input("Nombre", value=selected.nombre_empleado, max_chars=100)
                    apellido_edit = st.text_input("Apellido", value=selected.apellido_empleado, max_chars=100)
                    nacimiento_edit = st.date_input("Fecha de nacimiento", value=selected.fecha_nacimiento,
                                                    max_value=date.today(), key="empleado_edit_nacimiento")
                    save = st.form_submit_button("Continuar edición", type="primary")
                if save:
                    try:
                        data = dict(dni=selected.dni, nombre_empleado=nombre_edit,
                                    apellido_empleado=apellido_edit, fecha_nacimiento=nacimiento_edit)
                        _validar_datos(
                            data["dni"], data["nombre_empleado"],
                            data["apellido_empleado"], data["fecha_nacimiento"],
                        )
                        st.session_state["empleado_pending_action"] = {
                            "action": "update", "data": data,
                            "prompt": f"¿Confirmás la modificación de {nombre_edit.strip()} {apellido_edit.strip()} (DNI {selected.dni})?",
                        }
                        _confirm_dialog(session_factory, actor_id)
                    except (ValueError, PermissionError) as exc:
                        st.error(str(exc))
            with col_delete:
                st.write("Eliminar empleado")
                if st.button("Continuar eliminación", key="empleado_delete_continue"):
                    st.session_state["empleado_pending_action"] = {
                        "action": "delete", "dni": selected.dni,
                        "prompt": f"¿Confirmás eliminar a {selected.nombre_empleado} {selected.apellido_empleado} (DNI {selected.dni})?",
                    }
                    _confirm_dialog(session_factory, actor_id)
    except (ValueError, PermissionError) as exc:
        st.error(str(exc))

