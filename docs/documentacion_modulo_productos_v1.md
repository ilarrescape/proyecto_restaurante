# Módulo de productos y categorías — v1

## Versión

- **Versión:** 1.0
- **Rama de desarrollo:** `modulo-productos`
- **Rama de origen:** `archivos_aitor`
- **Fecha:** 2026-11-30
- Documento nuevo: no reemplaza `docs/autenticacion.md`, que se conserva sin cambios.

## De qué trata este módulo

Este módulo permite administrar la carta del restaurante: las categorías y los productos que pertenecen a cada una. Se apoya en los modelos `Categoria` y `Producto` ya existentes en `src/models.py` y en las tablas `categoria` y `producto` de `sql/schema.sql`.

Tecnologías utilizadas: Python, SQLAlchemy, MySQL, Streamlit, Pandas y Plotly.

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

El módulo no crea modelos nuevos. Depende de `Categoria`, `Producto`, `Restaurante` y `DetallePedido`, todos definidos en `src/models.py`. El archivo `models_aitor.py` (borrador) quedó fuera del alcance de esta implementación.

## Operaciones implementadas

### Servicio de categorías — `src/services/categoria_service.py`

- `crear_categoria(session, nombre, descripcion=None)`
- `listar_categorias(session)`
- `buscar_categoria(session, id_categoria)`
- `buscar_categoria_por_nombre(session, nombre)`
- `modificar_categoria(session, id_categoria, nombre, descripcion=None)`
- `eliminar_categoria(session, id_categoria)`
- `listar_categorias_con_cantidad_productos(session)`

### Servicio de productos — `src/services/producto_service.py`

- `crear_producto(session, nombre, precio_unitario, id_categoria_producto, cuit_restaurante, descripcion=None, activo=True)`
- `listar_productos(session, cuit_restaurante=None, solo_activos=False)`
- `listar_productos_por_restaurante(session, cuit_restaurante)`
- `listar_productos_por_categoria(session, id_categoria)`
- `buscar_producto(session, id_producto)`
- `buscar_producto_por_nombre(session, nombre, cuit_restaurante=None)`
- `modificar_producto(session, id_producto, nombre, precio_unitario, id_categoria_producto, cuit_restaurante, descripcion=None, activo=None)`
- `cambiar_estado_producto(session, id_producto, activo)`
- `activar_producto(session, id_producto)`
- `desactivar_producto(session, id_producto)`
- `eliminar_producto(session, id_producto)`

Los servicios hacen `commit` y `refresh`, y ante un `IntegrityError` hacen `rollback` y devuelven `None` o `False`.

## Validaciones

- El precio se convierte a `Decimal` con dos decimales y se rechaza si es negativo (`chk_producto_precio`).
- No se permite repetir `nombre_categoria` (`uq_categoria_nombre`).
- No se permite repetir `(cuit_restaurante, nombre_producto)` (`uq_producto_restaurante_nombre`).
- Antes de crear o modificar un producto se verifica que existan la categoría y el restaurante.
- No se elimina una categoría que tenga productos: la FK es `ON DELETE RESTRICT`.
- No se elimina un producto que figure en `detalle_pedido`: la FK es `ON DELETE RESTRICT`. Para esos casos se ofrece desactivarlo mediante el campo `activo`.
- Longitudes máximas: 100 caracteres para nombre de categoría, 150 para nombre de producto y 255 para descripciones.

## Permisos

La interfaz usa `has_permission(session, user_id, "carta")`, definido en `src/services/auth.py`.

- `ADMIN`: `restaurantes`, `usuarios`, `personal`, `carta`, `clientes`, `salon`, `pedidos`, `consulta`.
- `GERENTE`: `personal`, `carta`, `clientes`, `salon`, `pedidos`, `consulta`.

Los usuarios no administradores ven únicamente los productos de su `cuit_restaurante`. Los administradores pueden elegir el restaurante en los formularios.

## Interfaz de Streamlit

La aplicación se movió de `app.py` en la raíz a `src/ui/app.py`, **sin dejar una copia en la raíz**. El archivo conserva login, cierre de sesión, control de inactividad y las secciones de restaurantes y usuarios, y agrega la sección **Carta** con:

- Pestañas de alta, modificación y eliminación para categorías y productos.
- Pestaña de activar/desactivar productos.
- Panel de análisis con métricas, tabla de productos y un gráfico de barras por categoría (Pandas + Plotly).

Se agregó `plotly` a `requirements.txt` porque el panel lo necesita y antes no estaba declarado.

También se quitó de `src/services/auth.py` un bloque interactivo suelto (`input(...)`) que impedía importar el módulo al iniciar Streamlit.

## Archivos del módulo

- `src/models.py`: modelos y relaciones (sin cambios).
- `sql/schema.sql` y `sql/seed.sql`: esquema y datos iniciales (sin cambios; el seed ya incluye cuatro categorías).
- `src/services/categoria_service.py`: nuevo.
- `src/services/producto_service.py`: nuevo.
- `src/ui/app.py`: `app.py` movido y ampliado.
- `requirements.txt`: se agregó `plotly`.
- `docs/documentacion_modulo_productos_v1.md`: este documento.

## Conexión con la base de datos

Se reutiliza `src/database.py` (`make_session_factory()`) y `src/config.py`, que leen las variables de entorno de `.env` (`DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`). El archivo `.env` no se versiona; se parte de `.env.example`.

## Puesta en marcha

```powershell
python -m pip install -r requirements.txt
Copy-Item .env.example .env   # completar DB_PASSWORD
# ejecutar sql/create_app_user.sql, sql/schema.sql y sql/seed.sql en MySQL
python -m scripts.bootstrap
streamlit run src/ui/app.py
```

## Pruebas realizadas

- Verificación de sintaxis de los servicios y de la interfaz con `compileall`.
- Comprobación de que los modelos importan correctamente y de que no quedó `app.py` en la raíz.
- Revisión de que los nombres de columnas usados en los servicios coinciden con `src/models.py` y `sql/schema.sql`.

## Integración con el proyecto

Los cambios están en la rama `modulo-productos`, creada desde `archivos_aitor`. Para incorporarlos:

```powershell
git switch archivos_aitor
git merge modulo-productos
git push origin archivos_aitor
```

De esta forma se conserva la documentación previa y se incorpora esta nueva versión.
