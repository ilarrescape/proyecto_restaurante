# Gestión de empleados

## Archivos creados

- `src/services/empleado.py`: funciones de acceso a datos y pantalla Streamlit para administrar empleados.
- `docs/empleado.md`: esta descripción de las funciones y su uso.

No se modificaron otros archivos del proyecto.

## Operaciones del servicio

- `list_employees(session, actor_id)`: lista empleados ordenados por apellido y nombre.
- `search_employees(session, actor_id, query)`: filtra por coincidencias parciales de DNI, nombre o apellido.
- `employee_job_titles(session, actor_id, dni)`: devuelve los cargos laborales asociados en `restaurante_cargo_empleado` y el rol de acceso de usuario cuando el empleado tiene una cuenta vinculada.
- `create_employee(...)`: da de alta DNI, nombre, apellido y fecha de nacimiento.
- `update_employee(...)`: modifica nombre, apellido y fecha de nacimiento; conserva el DNI como identificador.
- `delete_employee(session, actor_id, dni)`: elimina el registro solo si existe y no tiene pedidos vinculados.

Las operaciones requieren un usuario ADMIN, validan los campos y usan los modelos existentes. Las sesiones deben confirmarse o revertirse desde el código que las abre.

## Relación con cargos, roles y pedidos

La clase `Empleado` ya contiene la relación `pedidos`; el servicio la respeta y bloquea la baja cuando hay pedidos porque estos requieren conservar al empleado asociado.

Los cargos laborales se consultan a través de `RestauranteCargoEmpleado` → `Cargo`, sin cambiar esas clases ni sus claves. Si existe una cuenta asociada al empleado por `Usuario.dni_empleado`, también se muestra `Rol.nombre_rol`. Estos dos datos son distintos: el cargo describe la función laboral y el rol define permisos de acceso.

## Pantalla Streamlit

`render_employees(session_factory, actor_id)` dibuja una pantalla con formulario de alta, búsqueda, tabla de resultados y formulario para modificar o eliminar. Antes de cada escritura presenta un diálogo flotante de confirmación con botones **Confirmar** y **Cancelar**. Los botones principales usan naranja fundido; el fondo usa negro metalizado y gris niebla.

Para mostrar la pantalla desde una aplicación Streamlit, otro módulo debe importarla e invocarla con la fábrica de sesiones y el identificador del usuario autenticado:

```python
from src.services.empleado import render_employees

render_employees(session_factory, actor_id)
```