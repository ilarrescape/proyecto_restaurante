# Módulo de productos y categorías — v2

## Versión

- **Versión:** 2.0
- **Rama de desarrollo:** `modulo-productos`
- **Rama de origen:** `archivos_aitor`
- **Fecha:** 2026-11-30
- **Estado:** esta versión **reemplaza y corrige** a `documentacion_modulo_productos_v1.md`.
- No se eliminó la documentación anterior: se conservan `docs/autenticacion.md`, la v1 y este documento.

## Cambios respecto de la v1

1. Se completa la lista de archivos modificados: se incorpora `src/services/auth.py`, que en la v1 solo se mencionaba dentro del texto.
2. Se corrige la sección de pruebas: la v1 afirmaba que los modelos importaban correctamente, pero en el entorno inicial no estaba instalado `sqlalchemy`; realmente se verificó sintaxis con `compileall`. La ejecución de Streamlit sí se verificó después en el entorno virtual.
3. Se aclara el estado de `models_aitor.py`: no se usó como base y sigue presente en la rama; su eliminación queda como decisión pendiente.
4. Se corrige el nombre de la rama en los comandos de integración: `modulo-productos` (con guion).

## De qué trata este módulo

Permite administrar la carta: categorías y productos, apoyándose en los modelos `Categoria` y `Producto` ya existentes en `src/models.py` y en las tablas `categoria` y `producto` de `sql/schema.sql`.

Tecnologías: Python, SQLAlchemy, MySQL, Streamlit, Pandas y Plotly.

## Modelos utilizados

### `Categoria` (tabla `categoria`)

| Atributo | Definición |
|---|---|
| `id_categoria` | PK, `INT UNSIGNED`, autoincremental |
| `nombre_categoria` | `VARCHAR(100)`, único, obligatorio |
| `descripcion_categoria` | `VARCHAR(255)`, opcional |
| `productos` | Relación con `Producto` (`back_populates="categoria"`) |

### `Producto` (tabla `producto`)

| Atributo | Definición |
|---|---|
| `id_producto` | PK, `INT UNSIGNED`, autoincremental |
| `nombre_producto` | `VARCHAR(150)`, obligatorio |
| `descripcion` | `VARCHAR(255)`, opcional |
| `precio_unitario` | `DECIMAL(12, 2)`, obligatorio, `>= 0` |
| `id_categoria_producto` | FK a `categoria.id_categoria`, obligatorio |
| `cuit_restaurante` | FK a `restaurante.cuit`, obligatorio |
| `activo` | `BOOLEAN`, obligatorio, por defecto `True` |
| `categoria`, `restaurante`, `detalles` | Relaciones ORM |

### Dependencias

No se crearon modelos nuevos. El módulo depende de `Categoria`, `Producto`, `Restaurante` y `DetallePedido`, definidos en `src/models.py`. El archivo `models_aitor.py` es un borrador con nombres de columna distintos (`fk_categoria`, `fk_cuit_restaurante`): **no se usó** y no coincide con `sql/schema.sql`.

## Operaciones implementadas

### `src/services/categoria_service.py`

- `crear_categoria`, `listar_categorias`, `buscar_categoria`, `buscar_categoria_por_nombre`, `modificar_categoria`, `eliminar_categoria`, `listar_categorias_con_cantidad_productos`.

### `src/services/producto_service.py`

- `crear_producto`, `listar_productos`, `listar_productos_por_restaurante`, `listar_productos_por_categoria`, `buscar_producto`, `buscar_producto_por_nombre`, `modificar_producto`, `cambiar_estado_producto`, `activar_producto`, `desactivar_producto`, `eliminar_producto`.

Los servicios hacen `commit` y `refresh`; ante `IntegrityError` hacen `rollback` y devuelven `None` o `False`.

## Validaciones

- Precio convertido a `Decimal` con dos decimales; se rechaza negativo (`chk_producto_precio`).
- No se repite `nombre_categoria` (`uq_categoria_nombre`).
- No se repite `(cuit_restaurante, nombre_producto)` (`uq_producto_restaurante_nombre`).
- Antes de crear o modificar un producto se verifica que existan la categoría y el restaurante.
- No se elimina una categoría con productos (`ON DELETE RESTRICT`).
- No se elimina un producto presente en `detalle_pedido` (`ON DELETE RESTRICT`); se ofrece desactivarlo con `activo`.
- Longitudes: 100 caracteres para nombre de categoría, 150 para nombre de producto, 255 para descripciones.

## Permisos

`src/ui/app.py` usa `has_permission(session, user_id, "carta")` de `src/services/auth.py`:

- `ADMIN`: `restaurantes`, `usuarios`, `personal`, `carta`, `clientes`, `salon`, `pedidos`, `consulta`.
- `GERENTE`: `personal`, `carta`, `clientes`, `salon`, `pedidos`, `consulta`.

Los roles no administradores ven solo productos de su `cuit_restaurante`.

## Interfaz de Streamlit

`app.py` se movió de la raíz a `src/ui/app.py` **sin dejar copia**. Se conservaron login, logout, control de inactividad y las secciones de Restaurantes y Usuarios; se agregó **Carta** con:

- Pestañas de alta, modificación y eliminación para categorías y productos.
- Pestaña de activar/desactivar productos.
- Panel con métricas, tabla y gráfico de barras por categoría (Pandas + Plotly).

## Lista completa de archivos modificados

| Archivo | Modificación |
|---|---|
| `src/services/producto_service.py` | Nuevo. Servicios de Producto. |
| `src/services/categoria_service.py` | Nuevo. Servicios de Categoría. |
| `src/ui/app.py` | `app.py` movido desde la raíz y ampliado con el módulo Carta. No queda copia en la raíz. |
| `src/services/auth.py` | Se quitó un bloque interactivo suelto (`input(...)`) que impedía importar el módulo al iniciar Streamlit. |
| `requirements.txt` | Se agregó `plotly`, necesario para el panel y ausente antes. |
| `docs/documentacion_modulo_productos_v1.md` | Documento anterior, conservado. |
| `docs/documentacion_modulo_productos_v2.md` | Este documento, con la lista completa y las correcciones. |

Sin cambios: `src/models.py`, `sql/schema.sql`, `sql/seed.sql`, `src/database.py`, `src/config.py`, `src/services/admin.py`.

## Conexión con la base de datos

Se reutiliza `src/database.py` (`make_session_factory()`) y `src/config.py`, que leen `.env` (`DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`). `.env` no se versiona; se parte de `.env.example`.

## Puesta en marcha

```powershell
python -m pip install -r requirements.txt
Copy-Item .env.example .env   # completar DB_PASSWORD
# ejecutar sql/create_app_user.sql, sql/schema.sql y sql/seed.sql en MySQL
python -m scripts.bootstrap
streamlit run src/ui/app.py
```

## Pruebas realizadas

- `python -m compileall -q src` → correcto (verificación de sintaxis).
- Comprobación de que no quedó `app.py` en la raíz y de que `src/ui/app.py` existe.
- Revisión de que los nombres de columna usados en los servicios coinciden con `src/models.py` y `sql/schema.sql`.
- Ejecución de Streamlit en el entorno virtual: la página abrió correctamente y se pudo iniciar sesión con el usuario `ADMIN` creado por `bootstrap`.
- **No se verificó** el import de los modelos con el Python del sistema porque allí no estaba instalado `sqlalchemy`; esa comprobación depende de instalar antes `requirements.txt`.

## Integración con el proyecto

Los cambios están en la rama `modulo-productos`, creada desde `archivos_aitor`. Para incorporarlos:

```powershell
git switch archivos_aitor
git merge modulo-productos
git push origin archivos_aitor
```

Se conserva la documentación previa y se incorpora esta nueva versión.
