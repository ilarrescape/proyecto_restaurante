import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

# Permite importar `src` aunque Streamlit ejecute el script desde src/ui.
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.database import make_session_factory
from src.models import Empleado, Restaurante, Rol, Usuario
from src.services.admin import create_restaurant, create_user, update_user
from src.services.auth import PERMISSIONS, authenticate, has_permission
from src.services.categoria_service import (
    buscar_categorias_por_texto,
    crear_categoria,
    eliminar_categoria,
    listar_categorias,
    listar_categorias_con_cantidad_productos,
    modificar_categoria,
)
from src.services.producto_service import (
    buscar_productos_por_texto,
    cambiar_estado_producto,
    crear_producto,
    eliminar_producto,
    listar_productos,
    modificar_producto,
)

st.set_page_config(page_title="Gestión de Restaurante", page_icon="🍽️", layout="wide")


@st.cache_resource
def database():
    return make_session_factory()


factory = database()
st.title(os.getenv("APP_NAME", "Gestión de Restaurante"))


def logout():
    st.session_state.clear()
    st.rerun()


def render_carta(factory, cuit_usuario, admin):
    """Interfaz del módulo de categorías y productos."""
    st.header("Carta del restaurante")
    st.write("Administración de categorías y productos.")

    with factory() as session:
        categorias = listar_categorias(session)
        categorias_obj = {c.id_categoria: c for c in categorias}
        categorias_map = {c.id_categoria: c.nombre_categoria for c in categorias}
        conteo = listar_categorias_con_cantidad_productos(session)
        restaurantes = {r.cuit: r.nombre_fantasia for r in session.scalars(select(Restaurante))}
        productos = listar_productos(session, cuit_restaurante=None if admin else cuit_usuario)
        productos_obj = {p.id_producto: p for p in productos}

        # ---------- Panel de análisis ----------
        st.subheader("Panel de análisis")
        if productos:
            datos = [
                {
                    "Producto": p.nombre_producto,
                    "Categoría": categorias_map.get(p.id_categoria_producto, "Sin categoría"),
                    "Restaurante": restaurantes.get(p.cuit_restaurante, p.cuit_restaurante),
                    "Precio": float(p.precio_unitario),
                    "Activo": bool(p.activo),
                }
                for p in productos
            ]
            df = pd.DataFrame(datos)
            col1, col2, col3 = st.columns(3)
            col1.metric("Productos", len(df))
            col2.metric("Activos", int(df["Activo"].sum()))
            col3.metric("Categorías", int(df["Categoría"].nunique()))

            por_categoria = df.groupby("Categoría", as_index=False).size()
            st.plotly_chart(
                px.bar(
                    por_categoria,
                    x="Categoría",
                    y="size",
                    title="Cantidad de productos por categoría",
                ),
                use_container_width=True,
            )

            estados = (
                df["Activo"]
                .map({True: "Activo", False: "Inactivo"})
                .value_counts()
                .rename_axis("Estado")
                .reset_index(name="Cantidad")
            )
            st.plotly_chart(
                px.pie(
                    estados,
                    names="Estado",
                    values="Cantidad",
                    title="Productos activos e inactivos",
                ),
                use_container_width=True,
            )
            st.dataframe(df, use_container_width=True)
        else:
            st.info("Todavía no hay productos para mostrar.")

        # ---------- Categorías ----------
        st.subheader("Categorías")
        if conteo:
            st.dataframe(pd.DataFrame(conteo), use_container_width=True)
        else:
            st.info("No hay categorías cargadas. Ejecutá sql/seed.sql o creá una.")

        cat_alta, cat_buscar, cat_modificar, cat_eliminar = st.tabs(
            [
                "Crear categoría",
                "Buscar categoría",
                "Modificar categoría",
                "Eliminar categoría",
            ]
        )

        with cat_alta:
            with st.form("form_alta_categoria"):
                nombre = st.text_input("Nombre de la categoría", max_chars=100)
                descripcion = st.text_area("Descripción", max_chars=255)
                guardar = st.form_submit_button("Crear categoría")
            if guardar:
                with factory() as s:
                    crear_categoria(s, nombre, descripcion)
                st.success("Categoría creada.")
                st.rerun()

        with cat_buscar:
            with st.form("form_buscar_categoria"):
                texto = st.text_input("Nombre de la categoría", key="cat_buscar_text")
                buscar = st.form_submit_button("Buscar categoría")
            if buscar:
                with factory() as s:
                    resultados = buscar_categorias_por_texto(s, texto)
                if resultados:
                    st.dataframe(
                        pd.DataFrame(
                            [
                                {
                                    "ID": c.id_categoria,
                                    "Nombre": c.nombre_categoria,
                                    "Descripción": c.descripcion_categoria or "",
                                }
                                for c in resultados
                            ]
                        ),
                        use_container_width=True,
                    )
                else:
                    st.info("No se encontraron categorías para ese texto.")

        with cat_modificar:
            if not categorias_obj:
                st.info("No hay categorías para modificar.")
            else:
                seleccionada = st.selectbox(
                    "Categoría a modificar",
                    list(categorias_obj),
                    format_func=categorias_map.get,
                    key="cat_mod_select",
                )
                actual = categorias_obj[seleccionada]
                with st.form("form_mod_categoria"):
                    nombre = st.text_input(
                        "Nombre", value=actual.nombre_categoria, max_chars=100
                    )
                    descripcion = st.text_area(
                        "Descripción", value=actual.descripcion_categoria or "", max_chars=255
                    )
                    guardar = st.form_submit_button("Guardar cambios")
                if guardar:
                    with factory() as s:
                        modificar_categoria(s, seleccionada, nombre, descripcion)
                    st.success("Categoría actualizada.")
                    st.rerun()

        with cat_eliminar:
            if not categorias_obj:
                st.info("No hay categorías para eliminar.")
            else:
                seleccionada = st.selectbox(
                    "Categoría a eliminar",
                    list(categorias_obj),
                    format_func=categorias_map.get,
                    key="cat_del_select",
                )
                confirmar = st.checkbox("Confirmo que quiero eliminar esta categoría", key="cat_del_check")
                if st.button("Eliminar categoría", disabled=not confirmar):
                    with factory() as s:
                        eliminar_categoria(s, seleccionada)
                    st.success("Categoría eliminada.")
                    st.rerun()

        # ---------- Productos ----------
        st.subheader("Productos")
        prod_alta, prod_buscar, prod_modificar, prod_estado, prod_eliminar = st.tabs(
            [
                "Crear producto",
                "Buscar producto",
                "Modificar producto",
                "Activar / Desactivar",
                "Eliminar producto",
            ]
        )

        with prod_alta:
            if not categorias_obj:
                st.warning("Creá una categoría antes de cargar productos.")
            if admin:
                if restaurantes:
                    cuit = st.selectbox(
                        "Restaurante",
                        list(restaurantes),
                        format_func=restaurantes.get,
                        key="prod_alta_rest",
                    )
                else:
                    cuit = None
                    st.warning("No hay restaurantes registrados.")
            else:
                cuit = cuit_usuario
                if cuit is None:
                    st.warning("Tu usuario no tiene un restaurante asignado.")
                else:
                    st.write(f"Restaurante: {restaurantes.get(cuit, cuit)}")

            with st.form("form_alta_producto"):
                nombre = st.text_input("Nombre del producto", max_chars=150)
                descripcion = st.text_area("Descripción", max_chars=255)
                precio = st.number_input("Precio unitario", min_value=0.0, format="%.2f")
                categoria = st.selectbox(
                    "Categoría",
                    list(categorias_obj) or [None],
                    format_func=lambda x: categorias_map.get(x, "Sin categoría"),
                    key="prod_alta_cat",
                )
                guardar = st.form_submit_button("Crear producto")
            if guardar:
                if cuit is None or categoria is None:
                    st.error("Falta el restaurante o la categoría.")
                else:
                    with factory() as s:
                        crear_producto(
                            s, nombre, precio, categoria, cuit, descripcion, activo=True
                        )
                    st.success("Producto creado.")
                    st.rerun()

        with prod_buscar:
            with st.form("form_buscar_producto"):
                texto = st.text_input("Nombre del producto", key="prod_buscar_text")
                buscar = st.form_submit_button("Buscar producto")
            if buscar:
                with factory() as s:
                    resultados = buscar_productos_por_texto(
                        s, texto, cuit_restaurante=None if admin else cuit_usuario
                    )
                    cats = {c.id_categoria: c.nombre_categoria for c in listar_categorias(s)}
                    rests = {r.cuit: r.nombre_fantasia for r in s.scalars(select(Restaurante))}
                if resultados:
                    st.dataframe(
                        pd.DataFrame(
                            [
                                {
                                    "ID": p.id_producto,
                                    "Producto": p.nombre_producto,
                                    "Categoría": cats.get(p.id_categoria_producto, "Sin categoría"),
                                    "Restaurante": rests.get(
                                        p.cuit_restaurante, p.cuit_restaurante
                                    ),
                                    "Precio": float(p.precio_unitario),
                                    "Activo": bool(p.activo),
                                }
                                for p in resultados
                            ]
                        ),
                        use_container_width=True,
                    )
                else:
                    st.info("No se encontraron productos para ese texto.")

        with prod_modificar:
            if not productos_obj:
                st.info("No hay productos para modificar.")
            else:
                seleccionado = st.selectbox(
                    "Producto a modificar",
                    list(productos_obj),
                    format_func=lambda i: productos_obj[i].nombre_producto,
                    key="prod_mod_select",
                )
                producto = productos_obj[seleccionado]
                with st.form("form_mod_producto"):
                    nombre = st.text_input(
                        "Nombre", value=producto.nombre_producto, max_chars=150
                    )
                    descripcion = st.text_area(
                        "Descripción", value=producto.descripcion or "", max_chars=255
                    )
                    precio = st.number_input(
                        "Precio unitario",
                        min_value=0.0,
                        value=float(producto.precio_unitario),
                        format="%.2f",
                    )
                    categoria = st.selectbox(
                        "Categoría",
                        list(categorias_obj) or [producto.id_categoria_producto],
                        index=(
                            list(categorias_obj).index(producto.id_categoria_producto)
                            if producto.id_categoria_producto in categorias_obj
                            else 0
                        ),
                        format_func=lambda x: categorias_map.get(x, "Sin categoría"),
                        key="prod_mod_cat",
                    )
                    if admin:
                        cuit = st.selectbox(
                            "Restaurante",
                            list(restaurantes),
                            index=(
                                list(restaurantes).index(producto.cuit_restaurante)
                                if producto.cuit_restaurante in restaurantes
                                else 0
                            ),
                            format_func=restaurantes.get,
                            key="prod_mod_rest",
                        )
                    else:
                        cuit = cuit_usuario or producto.cuit_restaurante
                    activo = st.checkbox("Activo", value=bool(producto.activo))
                    guardar = st.form_submit_button("Guardar cambios")
                if guardar:
                    with factory() as s:
                        modificar_producto(
                            s,
                            seleccionado,
                            nombre,
                            precio,
                            categoria,
                            cuit,
                            descripcion,
                            activo,
                        )
                    st.success("Producto actualizado.")
                    st.rerun()

        with prod_estado:
            if not productos_obj:
                st.info("No hay productos para cambiar de estado.")
            else:
                seleccionado = st.selectbox(
                    "Producto",
                    list(productos_obj),
                    format_func=lambda i: productos_obj[i].nombre_producto,
                    key="prod_estado_select",
                )
                producto = productos_obj[seleccionado]
                col1, col2 = st.columns(2)
                with col1:
                    if st.button("Activar", disabled=bool(producto.activo)):
                        with factory() as s:
                            cambiar_estado_producto(s, seleccionado, True)
                        st.success("Producto activado.")
                        st.rerun()
                with col2:
                    if st.button("Desactivar", disabled=not producto.activo):
                        with factory() as s:
                            cambiar_estado_producto(s, seleccionado, False)
                        st.success("Producto desactivado.")
                        st.rerun()

        with prod_eliminar:
            if not productos_obj:
                st.info("No hay productos para eliminar.")
            else:
                seleccionado = st.selectbox(
                    "Producto a eliminar",
                    list(productos_obj),
                    format_func=lambda i: productos_obj[i].nombre_producto,
                    key="prod_del_select",
                )
                confirmar = st.checkbox(
                    "Confirmo que quiero eliminar este producto", key="prod_del_check"
                )
                if st.button("Eliminar producto", disabled=not confirmar):
                    with factory() as s:
                        eliminar_producto(s, seleccionado)
                    st.success("Producto eliminado.")
                    st.rerun()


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

    ahora = datetime.now()
    if ahora - st.session_state.get("last_activity", ahora) > timedelta(
        minutes=int(os.getenv("SESSION_TIMEOUT_MINUTES", "120"))
    ):
        logout()
    st.session_state.last_activity = ahora

    with factory() as session:
        user = session.get(Usuario, st.session_state.user_id)
        if not user or not user.activo:
            logout()
        role = user.rol.nombre_rol
        nombre_completo = user.nombre_completo
        cuit_usuario = user.cuit_restaurante
        permite_restaurantes = has_permission(session, user.id_usuario, "restaurantes")
        permite_usuarios = has_permission(session, user.id_usuario, "usuarios")
        permite_carta = has_permission(session, user.id_usuario, "carta")

    st.sidebar.write(f"{nombre_completo} · {role}")
    st.sidebar.write("Permisos: " + ", ".join(sorted(PERMISSIONS.get(role, set()))))
    if st.sidebar.button("Cerrar sesión"):
        logout()

    secciones = []
    if permite_restaurantes:
        secciones.append("Restaurantes")
    if permite_usuarios:
        secciones.append("Usuarios")
    if permite_carta:
        secciones.append("Carta")
    if not secciones:
        st.info("Tu rol no tiene módulos operativos habilitados.")
        st.stop()

    section = st.sidebar.radio("Módulos", secciones)

    if section == "Carta":
        render_carta(factory, cuit_usuario, permite_restaurantes)
        st.stop()

    with factory() as session:
        restaurants = {r.cuit: r.nombre_fantasia for r in session.scalars(select(Restaurante))}
        roles = {r.id_rol: r.nombre_rol for r in session.scalars(select(Rol))}
        employees = {
            e.dni: f"{e.apellido_empleado}, {e.nombre_empleado}"
            for e in session.scalars(select(Empleado))
        }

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
                create_restaurant(
                    session,
                    st.session_state.user_id,
                    int(cuit),
                    razon,
                    nombre,
                    direccion,
                    ciudad,
                )
            st.success("Restaurante creado. Disponible en la sección Usuarios.")
        st.write([{"CUIT": key, "Nombre": value} for key, value in restaurants.items()])

    else:
        st.subheader("Crear usuario")
        if not roles:
            st.warning(
                "Ejecutá primero python -m scripts.bootstrap para cargar los roles y el administrador."
            )
            st.stop()

        def assignment_fields(prefix, defaults=None):
            defaults = defaults or (next(iter(roles)), None, None)
            role_ids = list(roles)
            restaurant_ids = [None] + list(restaurants)
            employee_ids = [None] + list(employees)
            role_id = st.selectbox(
                "Rol",
                role_ids,
                index=role_ids.index(defaults[0]),
                format_func=roles.get,
                key=prefix + "role",
            )
            restaurant_id = st.selectbox(
                "Restaurante",
                restaurant_ids,
                index=restaurant_ids.index(defaults[1]),
                format_func=lambda x: restaurants.get(x, "Sin restaurante"),
                key=prefix + "restaurant",
            )
            employee_id = st.selectbox(
                "Empleado existente",
                employee_ids,
                index=employee_ids.index(defaults[2]),
                format_func=lambda x: employees.get(x, "Sin empleado"),
                key=prefix + "employee",
            )
            return role_id, restaurant_id, employee_id

        with st.form("create_user"):
            email = st.text_input("Email", max_chars=80)
            name = st.text_input("Nombre completo", max_chars=150)
            password = st.text_input("Contraseña inicial", type="password")
            role_id, restaurant_id, employee_id = assignment_fields("new")
            save = st.form_submit_button("Crear usuario")
        if save:
            with factory.begin() as session:
                create_user(
                    session,
                    st.session_state.user_id,
                    email,
                    name,
                    password,
                    role_id,
                    restaurant_id,
                    employee_id,
                )
            st.success("Usuario creado.")

        with factory() as session:
            users = list(session.scalars(select(Usuario)))
        selected = st.selectbox("Modificar usuario", users, format_func=lambda u: u.nombre_usuario)
        if selected:
            with st.form(f"edit_{selected.id_usuario}"):
                role_id, restaurant_id, employee_id = assignment_fields(
                    f"edit{selected.id_usuario}",
                    (selected.id_rol, selected.cuit_restaurante, selected.dni_empleado),
                )
                active = st.checkbox("Activo", value=selected.activo)
                save = st.form_submit_button("Guardar rol y vínculos")
            if save:
                with factory.begin() as session:
                    update_user(
                        session,
                        st.session_state.user_id,
                        selected.id_usuario,
                        role_id,
                        restaurant_id,
                        employee_id,
                        active,
                    )
                st.success("Usuario actualizado.")
                st.rerun()

except (ValueError, PermissionError) as exc:
    st.error(str(exc))
except SQLAlchemyError:
    st.error(
        "No se pudo completar la operación. Revisá la conexión, el esquema y posibles registros duplicados."
    )
