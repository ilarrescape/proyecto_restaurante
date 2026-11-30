# Módulo de productos y categorías — v3

## Versión

- **Versión:** 3.0
- **Rama de desarrollo:** `modulo-productos`
- **Rama de origen:** `archivos_aitor`
- **Fecha:** 2026-11-30
- **Estado:** esta versión **reemplaza y corrige** a `documentacion_modulo_productos_v2.md`.
- Se conservan `docs/autenticacion.md`, la v1, la v2 y este documento.

## Cambios respecto de la v2

1. Se agregó un **formulario de búsqueda** para ambas clases en `src/ui/app.py`, para cumplir la rúbrica de alta, baja, modificación y búsqueda.
2. Se agregó un **segundo gráfico** (activos vs. inactivos), además del de productos por categoría.
3. Se incorporaron los servicios de búsqueda por texto parcial: `buscar_categorias_por_texto` y `buscar_productos_por_texto`.
4. Se registra la eliminación de `models_aitor.py`, el borrador que no coincidía con `sql/schema.sql`.

## Cumplimiento de la rúbrica

| Requisito | Implementación |
|---|---|
| Dos clases relacionadas | `Categoria` y `Producto`, con FK `id_categoria_producto` y relaciones `productos` / `categoria`. |
| Relación con otra entidad | `Producto` además se relaciona con `Restaurante` y `DetallePedido`. |
| Alta, baja, modificación y búsqueda | Pestañas para crear, buscar, modificar y eliminar en ambas clases; además activar/desactivar productos. |
| Conexión directa con la BD | SQLAlchemy + `mysql-connector-python` mediante `make_session_factory()` de `src/database.py`. |
| KPIs y 2 gráficos | Métricas de productos, activos y categorías; gráfico de barras por categoría y gráfico de torta de activos/inactivos. |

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

## Operaciones implementadas

### `src/services/categoria_service.py`

- `crear_categoria`, `listar_categorias`, `buscar_categoria`, `buscar_categoria_por_nombre`, `buscar_categorias_por_texto`, `modificar_categoria`, `eliminar_categoria`, `listar_categorias_con_cantidad_productos`.

### `src/services/producto_service.py`

- `crear_producto`, `listar_productos`, `listar_productos_por_restaurante`, `listar_productos_por_categoria`, `buscar_producto`, `buscar_producto_por_nombre`, `buscar_productos_por_texto`, `modificar_producto`, `cambiar_estado_producto`, `activar_producto`, `desactivar_producto`, `eliminar_producto`.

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

Los roles no administradores ven solo productos de su `cuit_restaurante`, incluso en la búsqueda.

## Interfaz de Streamlit

`app.py` se movió de la raíz a `src/ui/app.py`, sin copia. Conserva login, logout, control de inactividad y las secciones de Restaurantes y Usuarios, y agrega **Carta** con:

- Categorías: pestañas de **crear, buscar, modificar y eliminar**.
- Productos: pestañas de **crear, buscar, modificar, activar/desactivar y eliminar**.
- Panel: métricas de productos, activos y categorías; tabla de productos; gráfico de barras por categoría y gráfico de torta de activos/inactivos.

Las búsquedas usan `LIKE %texto%` y muestran los resultados en una tabla.

## Lista completa de archivos modificados

| Archivo | Modificación |
|---|---|
| `src/services/producto_service.py` | Nuevo. Servicios de Producto, incluida búsqueda por texto. |
| `src/services/categoria_service.py` | Nuevo. Servicios de Categoría, incluida búsqueda por texto. |
| `src/ui/app.py` | `app.py` movido desde la raíz y ampliado con el módulo Carta (ABM + búsquedas + KPIs + 2 gráficos). No queda copia en la raíz. |
| `src/services/auth.py` | Se quitó un bloque interactivo suelto (`input(...)`) que impedía importar el módulo al iniciar Streamlit. |
| `requirements.txt` | Se agregó `plotly`, necesario para los gráficos. |
| `models_aitor.py` | Eliminado: era un borrador con nombres de columna que no coincidían con `sql/schema.sql`. |
| `docs/documentacion_modulo_productos_v1.md` | Documento original, conservado. |
| `docs/documentacion_modulo_productos_v2.md` | Documento intermedio, conservado. |
| `docs/documentacion_modulo_productos_v3.md` | Este documento, con el estado final. |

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
- Revisión de que existen formularios de búsqueda para ambas clases y dos gráficos en el panel.

## Integración con el proyecto

Los cambios están en la rama `modulo-productos`, creada desde `archivos_aitor`. Para incorporarlos:

```powershell
git switch archivos_aitor
git merge modulo-productos
git push origin archivos_aitor
```

Se conserva toda la documentación previa y se incorpora esta nueva versión.
