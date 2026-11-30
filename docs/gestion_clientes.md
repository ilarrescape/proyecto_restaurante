# Gestión de Tipos de Cliente y Clientes

Esta documentación describe la implementación de los módulos **Tipos de cliente** y **Clientes** en Streamlit, sus servicios de negocio y las pruebas añadidas. Complementa `autenticacion.md`, que conserva la documentación previa de login y administración.

## Acceso desde la aplicación

La interfaz está en `app.py`. La sección **Clientes** se muestra para los usuarios cuyo rol tiene el permiso `clientes`, comprobado con `has_permission(session, user_id, "clientes")`. Según la matriz de `src/services/auth.py`, tienen ese permiso ADMIN, GERENTE y CAJERO. Al entrar, se presentan las pestañas **Clientes** y **Tipos de cliente**.

La pantalla permite:

- Crear, modificar y eliminar tipos de cliente.
- Crear, modificar y eliminar clientes.
- Buscar clientes por DNI exacto, coincidencia parcial en nombre o apellido, y filtrar por tipo.
- Confirmar eliminaciones antes de ejecutarlas.
- Ver cuántos pedidos se desvincularon al eliminar un cliente.

Para crear o modificar un cliente, la interfaz carga los tipos disponibles desde la base de datos. Si no hay tipos, informa que se debe crear uno antes de registrar clientes. La fecha de nacimiento puede quedar vacía.

## Reglas y operaciones

La lógica está en `src/services/clientes.py`. Las funciones reciben una sesión SQLAlchemy proporcionada por quien las llama; las lecturas usan `factory()` y las operaciones de escritura se ejecutan dentro de `factory.begin()` desde la interfaz.

### TipoCliente

| Función | Comportamiento |
| --- | --- |
| `list_tipo_clientes(session, search=None)` | Lista tipos por nombre y admite búsqueda parcial opcional. |
| `get_tipo_cliente(session, tipo_cliente_id)` | Busca un tipo por clave primaria. |
| `create_tipo_cliente(session, nombre_tipo_cliente)` | Exige nombre no vacío de hasta 100 caracteres y rechaza duplicados. |
| `update_tipo_cliente(session, tipo_cliente_id, nombre_tipo_cliente)` | Valida existencia, obligatoriedad, longitud y unicidad; permite conservar el nombre del mismo registro. |
| `delete_tipo_cliente(session, tipo_cliente_id)` | Impide borrar un tipo con clientes asociados y convierte el rechazo de la FK en un error comprensible. |

Los nombres se comparan sin distinguir mayúsculas y minúsculas en la validación del servicio. La unicidad definitiva también está respaldada por la restricción de la base de datos.

### Cliente

| Función | Comportamiento |
| --- | --- |
| `list_clientes(session, dni=None, search=None, id_tipo_cliente=None, incluir_pedidos=False)` | Lista por apellido y nombre; admite filtro por DNI, nombre/apellido, tipo y carga opcional de pedidos. |
| `get_cliente(session, dni, incluir_pedidos=False)` | Busca por DNI y puede cargar los pedidos asociados. |
| `list_pedidos_cliente(session, dni)` | Devuelve los pedidos del cliente, ordenados del más reciente al más antiguo. |
| `create_cliente(session, dni, nombre_cliente, apellido_cliente, id_tipo_cliente, fecha_nacimiento=None)` | Valida DNI, nombres, fecha opcional, tipo existente y unicidad del DNI. |
| `update_cliente(session, dni, nuevo_dni, nombre_cliente, apellido_cliente, id_tipo_cliente, fecha_nacimiento=None)` | Modifica los datos y permite conservar o cambiar el DNI si está dentro del rango y no pertenece a otro cliente. |
| `delete_cliente(session, dni)` | Cuenta los pedidos asociados, los actualiza con `dni_cliente = NULL`, elimina el cliente y devuelve la cantidad desvinculada. |

El DNI debe ser un entero entre `1000000` y `999999999`. Nombre y apellido son obligatorios y admiten hasta 100 caracteres. La fecha de nacimiento es opcional; si se proporciona debe ser una fecha. El tipo indicado debe existir.

La eliminación del cliente mantiene los pedidos y los deja sin cliente, siguiendo `ON DELETE SET NULL` definido en `sql/schema.sql`. La eliminación de un tipo de cliente se rechaza si hay clientes que lo usan, de acuerdo con la restricción referencial.

## Sesiones y transacciones

`src/database.py` crea el `Engine` y devuelve una fábrica de sesiones. `app.py` conserva esa fábrica como recurso cacheado de Streamlit. Los bloques `with factory() as session` cierran la sesión al terminar las consultas; los bloques `with factory.begin() as session` confirman los cambios al completar correctamente el bloque y revierten la transacción si ocurre una excepción. Los servicios hacen `flush()` para enviar los cambios y detectar restricciones sin apropiarse del `commit` de la transacción exterior.

La autorización del permiso `clientes` se comprueba en la interfaz. Los servicios de `src/services/clientes.py` operan sobre la sesión recibida y no reciben el ID del usuario ni realizan por sí mismos una comprobación de permisos; cualquier otro punto de entrada que los invoque debe controlar el acceso antes de llamarlos.

## Pruebas

`tests/test_clientes.py` usa SQLite en memoria y cubre operaciones y validaciones de ambos modelos, búsquedas y filtros, carga de pedidos, protección ante la eliminación de tipos asociados y desvinculación de pedidos al eliminar clientes. Para ejecutarlas desde la raíz del repositorio:

```powershell
python -m pytest -q tests/test_clientes.py
```

Las pruebas con SQLite comprueban la lógica del servicio. La integración con MySQL y la interfaz de Streamlit requieren verificación en un entorno con sus dependencias y base de datos configuradas.

## Archivos de la implementación

- `app.py`: pestañas, formularios, filtros, mensajes y control de acceso.
- `src/services/clientes.py`: operaciones y validaciones de TipoCliente y Cliente.
- `src/services/auth.py`: matriz de permisos y comprobación `has_permission`; se retiró un `input()` de nivel de módulo para que importar autenticación no solicite entrada interactiva.
- `tests/test_clientes.py`: pruebas de los servicios de ambos modelos.
- `sql/schema.sql` y `src/models.py`: esquema y mapeos ORM existentes utilizados por los servicios.
