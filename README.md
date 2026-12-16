# Monorepo Peyhackathon

Monorepo inicial con React + Vite, FastAPI, PostgreSQL y librerías compartidas de JavaScript y Python. pnpm es la interfaz común para las tareas del repositorio; Python sigue usando pip para instalar sus dependencias.

## Requisitos

- Node.js 24 y pnpm 12
- Python 3.12 o posterior
- Docker con Docker Compose

## Inicio rápido

```sh
pnpm install
pnpm backend:install
pnpm dev
```

La aplicación queda en `http://localhost:5173` y la API en `http://localhost:8000`. Copia `.env.example` a `.env` si quieres personalizar las variables locales. Para usar PostgreSQL en desarrollo, levanta los servicios con `pnpm docker:up`; el endpoint `GET /api/v1/health` comprueba la conexión real a la base de datos (ver «Backend» más abajo).

## Backend: PostgreSQL, SQLAlchemy y Alembic

La infraestructura de persistencia vive en `apps/backend/app/core/`:

- `config.py` — `Settings` (Pydantic Settings) con `APP_NAME`, `APP_ENV`, `DEBUG`, `DATABASE_URL`, `DB_POOL_SIZE` y `DB_MAX_OVERFLOW`. Lee las variables del entorno o un `.env` (raíz del repo o `apps/backend/.env`); ningún `.env` real se versiona, solo `.env.example`.
- `database.py` — `Engine` y `SessionLocal` de SQLAlchemy 2.0 (driver `psycopg`), la dependencia `get_db()` y `check_database_connection()`. La `Base` declarativa canónica vive en `app/models/base.py` (ver abajo) y se re-exporta desde aquí por compatibilidad.
- `app/models/` — `base.py` (`Base` + convenciones de nombres), `mixins.py` (`UUIDMixin`, `TimestampMixin`, `SoftDeleteMixin`), `types.py` (`UUIDType`, `UTCDateTime`, `utc_now`) y `__init__.py` como registro centralizado de modelos.

Los endpoints reutilizan la sesión inyectada con `Depends(get_db)` —nunca crean conexiones propias— y la sesión se cierra (con rollback si hubo error) al terminar cada solicitud:

```python
from fastapi import Depends
from sqlalchemy.orm import Session

from app.core.database import get_db


def mi_endpoint(db: Session = Depends(get_db)):
    ...
```

### Configurar y ejecutar

```sh
cp .env.example .env          # variables locales (ajusta credenciales; nunca subas .env)
pnpm backend:install          # crea apps/backend/.venv e instala dependencias
pnpm docker:up                # PostgreSQL (bd arranca_db) + API + frontend
pnpm dev:backend              # o solo el backend, contra el PostgreSQL de docker:up
curl http://localhost:8000/api/v1/health
```

Sin Docker también funciona: crea una base `arranca_db` en tu PostgreSQL local con el usuario/clave de `DATABASE_URL` en `.env`, y levanta la API con `pnpm dev:backend`. Para testing/producción se inyecta otro `DATABASE_URL` por variable de entorno (y `APP_ENV=testing`/`production`).

> **Volúmenes creados antes de este cambio:** la base por defecto pasó de `app` a `arranca_db`. Si tu volumen de Docker ya existía con `app`, ejecuta `pnpm docker:clean` (borra los datos) o define en `.env` `POSTGRES_DB=app`, `POSTGRES_USER=app` y `POSTGRES_PASSWORD=app`.

### Health checks

| Endpoint | Qué verifica | Respuesta sin base de datos |
| --- | --- | --- |
| `GET /api/v1/health` | Aplicación + conexión real a PostgreSQL (`SELECT 1`) | `503 {"status":"error","database":{"status":"disconnected"}}` |
| `GET /api/ready` | Alias heredado del anterior, mismo formato | `503` (mismo criterio) |
| `GET /api/health` | Solo la aplicación (liveness que consume el frontend) | `200` |

Con la base disponible, `GET /api/v1/health` responde `200 {"status":"ok","database":{"status":"connected"}}`. Los errores nunca exponen credenciales ni la cadena de conexión.

### Modelos ORM: convenciones y mixins

Toda entidad hereda de `Base` y compone solo los mixins que necesita (nunca se crean tablas de negocio en la base):

```python
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.mixins import SoftDeleteMixin, TimestampMixin, UUIDMixin


class Example(UUIDMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "examples"

    name: Mapped[str] = mapped_column(nullable=False, length=150)
    # Con FK a otra entidad: mapped_column(UUIDType, ForeignKey("other_table.id"))
```

- `UUIDMixin` — `id` UUID (`Mapped[uuid.UUID]`) con generación automática (`uuid4`). En PostgreSQL es `UUID` nativo; en SQLite (tests) `CHAR(32)`, siempre como `uuid.UUID` en Python. Sirve igual para PK y para FKs.
- `TimestampMixin` — `created_at` y `updated_at` (`UTCDateTime` → `TIMESTAMP WITH TIME ZONE` en PostgreSQL), no nulos, en UTC. Se completan solos al insertar y `updated_at` se refresca en cada UPDATE del ORM.
- `SoftDeleteMixin` (opt-in, no va en todas las entidades) — `deleted_at` nullable + `soft_delete()`/`is_deleted`. Filtrar `deleted_at IS NULL` queda a cargo de cada consulta/repositorio.
- **Convenciones de nombres** (`Base.metadata.naming_convention`, centralizadas en `app/models/base.py`):

| Restricción | Patrón |
| --- | --- |
| PK | `pk_<table>` |
| FK | `fk_<table>_<column>_<referred_table>` |
| Índice | `ix_<table>_<column>` |
| Único | `uq_<table>_<column>` |
| CHECK | `ck_<table>_<name>` |

Pasos para crear un modelo nuevo: 1) archivo en `app/models/` heredando de los mixins + `Base`; 2) importarlo en `app/models/__init__.py` (registro centralizado — sin esto Alembic no lo ve); 3) autogenerar la migración (abajo).

### Usuarios, organizaciones y membresías

Modelos (`app/models/user.py`, `organization.py`, `membership.py`), schemas (`app/schemas/`), repositories y servicios (`app/services/`) con roles `owner` / `admin` / `member` / `viewer`. El creador de una organización recibe el rol `owner` automáticamente; el email se guarda normalizado (único, `lower(email)` por CHECK) y el slug de la organización es único (se genera desde el nombre si no se indica).

El frontend comparte el origen de la API mediante el proxy de Vite durante el desarrollo y Nginx en Docker. Tras iniciar sesión, guarda el token de acceso y lo envía como `Authorization: Bearer <token>` a los endpoints protegidos; la sesión se valida de nuevo al recargar la página. El encabezado `X-User-ID` ya no autentica solicitudes.

Configura `JWT_SECRET` con una clave aleatoria de al menos 32 caracteres y `ACCESS_TOKEN_EXPIRE_MINUTES` con la duración deseada. El valor de ejemplo funciona solo en desarrollo; el backend rechaza el secreto de ejemplo cuando `APP_ENV=production`.

| Endpoint | Acceso |
| --- | --- |
| `POST /api/v1/users` | Público (registro; la contraseña se guarda hasheada con PBKDF2, nunca en claro ni en respuestas) |
| `POST /api/v1/auth/login` | Público (login; devuelve JWT Bearer con vencimiento) |
| `GET / PATCH /api/v1/users/me` | Usuario autenticado (su propio perfil) |
| `GET /api/v1/users/{id}` | Uno mismo o quien comparte alguna organización |
| `POST /api/v1/organizations` | Autenticado; queda como `owner`. `GET /api/v1/organizations` lista solo las propias |
| `GET /api/v1/organizations/{id}` | Miembros (cualquier rol) |
| `PATCH /api/v1/organizations/{id}` | `owner` / `admin` |
| `GET …/{id}/members` | Miembros (cualquier rol) |
| `POST …/{id}/members` | `owner` / `admin` (body: `user_id` o `email` + rol; solo un `owner` asigna el rol `owner`) |
| `PATCH …/{id}/members/{user_id}` | `owner` / `admin` con las mismas reglas; prohibido degradar al último `owner` |
| `DELETE …/{id}/members/{user_id}` | `owner` / `admin`, o uno mismo al salir; prohibido eliminar al último `owner` |

Errores estándar: `401` sin identidad válida, `403` sin membresía o rol insuficiente, `404` recurso inexistente, `409` conflicto (email/slug duplicados, membresía duplicada, último propietario), `422` validación. La documentación interactiva está en `/docs` (OpenAPI).

### Migraciones (Alembic)

Configuración en `apps/backend/alembic.ini` + `apps/backend/migrations/`; `env.py` toma la conexión de `DATABASE_URL` (vía `Settings`), importa el registro `app.models` y usa `Base.metadata` (de `app.models.base`). La primera revisión (`a002634ef591`) crea `users`, `organizations` y `organization_memberships`. `env.py` además registra un renderer para `UTCDateTime`, sin el cual autogenerate emitía las migraciones sin importar el tipo (fallaban con `NameError` al ejecutarlas).

```sh
# Desde la raíz del repo, con PostgreSQL levantado:
apps/backend/.venv/bin/alembic -c apps/backend/alembic.ini current
apps/backend/.venv/bin/alembic -c apps/backend/alembic.ini history
apps/backend/.venv/bin/alembic -c apps/backend/alembic.ini upgrade head
apps/backend/.venv/bin/alembic -c apps/backend/alembic.ini revision --autogenerate -m "descripcion"
```

Al crear modelos ORM, impórtalos en el registro `app/models/__init__.py` (no en `env.py`) para que `--autogenerate` los detecte, y genera la revisión. El ciclo completo (autogenerate → `upgrade head` → `downgrade base` → `upgrade head`, sin drift entre modelos y migraciones) se validó contra PostgreSQL.

### Tests del backend

```sh
pnpm test:backend
```

Las pruebas no requieren un PostgreSQL real: usan sesiones SQLite en memoria y monkeypatch para simular la base caída.

## Comandos pnpm

| Comando | Acción |
| --- | --- |
| `pnpm dev` | Frontend y backend en paralelo |
| `pnpm dev:frontend` / `pnpm dev:backend` | Ejecuta solo una aplicación |
| `pnpm backend:install` | Crea `apps/backend/.venv` e instala dependencias Python |
| `pnpm build` | Compila el frontend |
| `pnpm test` | Ejecuta pruebas frontend y backend |
| `pnpm test:frontend` / `pnpm test:backend` | Ejecuta pruebas por aplicación |
| `pnpm docker:up` | Construye e inicia PostgreSQL, API y frontend |
| `pnpm docker:down` | Detiene y elimina los contenedores, conserva los datos |
| `pnpm docker:clean` | Detiene servicios y elimina contenedores huérfanos y el volumen de PostgreSQL |
| `pnpm docker:logs` / `pnpm docker:ps` | Consulta logs o estado de Compose |

`pnpm docker:clean` borra permanentemente el volumen de datos de PostgreSQL.

## Estructura

```text
apps/
  frontend/       React, Vite, Vitest y Nginx
  backend/        FastAPI, SQLAlchemy y pytest
libs/
  js/shared-js/   Librería compartida TypeScript
  python/shared_py/ Librería compartida Python
scripts/          Orquestación de comandos del workspace
docker-compose.yml
Jenkinsfile
vercel.json
```

## Despliegue

- **Vercel:** el frontend es el proyecto `peyhackathon-2026`, desplegado desde la raíz; `vercel.json` construye React y publica `apps/frontend/dist`. La API es el proyecto `peyhackathon-2026-api`, con `apps/backend` como directorio raíz. En la API, configura `FRONTEND_URL` con el dominio de producción del frontend; ese origen se permite automáticamente en CORS aunque `CORS_ORIGINS` se haya definido con otros orígenes. La raíz (`/`) redirige al frontend y CORS también añade sus encabezados a errores internos. El frontend consume `https://peyhackathon-2026-api.vercel.app` por defecto en producción; puedes reemplazarlo definiendo `VITE_API_URL` en el proyecto frontend. Configura también en producción `DATABASE_URL` (PostgreSQL), `JWT_SECRET`, `APP_ENV=production`, `DEBUG=false`, `DB_POOL_SIZE=1`, `DB_MAX_OVERFLOW=0`, `PEY_API_KEY` y `PEY_WEBHOOK_SECRET`. Aplica las migraciones con `alembic -c apps/backend/alembic.ini upgrade head` antes de enviar tráfico. El webhook de Pey usa `/api/v1/webhooks/pey` en el dominio de la API.
- **Jenkins:** configura un agente Linux con Docker Compose, Node/corepack, Python y el plugin SSH Agent. Agrega la credencial SSH `monorepo-deploy-key` y define `DEPLOY_USER`, `DEPLOY_HOST` y `DEPLOY_PATH` en Jenkins. El directorio remoto debe contener el clon del repositorio y Docker Compose disponible. El despliegue se ejecuta en la rama `main`.

Las imágenes y dependencias se construyen en CI; no guardes credenciales ni archivos `.env` en el repositorio.

## Protección de `master`

El workflow `.github/workflows/protect-master.yml` valida pruebas y build al abrir o actualizar un pull request hacia `master`, y también al hacer push directo a esa rama. Para impedir merges sin validación, configura en GitHub una regla de protección para `master`: exige pull requests y el check requerido `CI / test-and-build`; opcionalmente desactiva el bypass de administradores. El workflow por sí solo no activa las reglas de protección de GitHub.
