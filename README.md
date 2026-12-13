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

La aplicación queda en `http://localhost:5173` y la API en `http://localhost:8000`. Copia `.env.example` a `.env` si quieres personalizar las variables locales. Para usar PostgreSQL en desarrollo, levanta los servicios con `pnpm docker:up`; el endpoint `GET /api/ready` comprueba la conexión a la base de datos.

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

- **Vercel:** importa el repositorio como un único proyecto desde la raíz. `vercel.json` instala el workspace, construye React y publica `apps/frontend/dist`. Configura `VITE_API_URL` con la URL pública de la API. Vercel sirve el frontend; PostgreSQL y FastAPI deben desplegarse en un servicio de contenedores.
- **Jenkins:** configura un agente Linux con Docker Compose, Node/corepack, Python y el plugin SSH Agent. Agrega la credencial SSH `monorepo-deploy-key` y define `DEPLOY_USER`, `DEPLOY_HOST` y `DEPLOY_PATH` en Jenkins. El directorio remoto debe contener el clon del repositorio y Docker Compose disponible. El despliegue se ejecuta en la rama `main`.

Las imágenes y dependencias se construyen en CI; no guardes credenciales ni archivos `.env` en el repositorio.

## Protección de `master`

El workflow `.github/workflows/protect-master.yml` valida pruebas y build al abrir o actualizar un pull request hacia `master`, y también al hacer push directo a esa rama. Para impedir merges sin validación, configura en GitHub una regla de protección para `master`: exige pull requests y el check requerido `CI / test-and-build`; opcionalmente desactiva el bypass de administradores. El workflow por sí solo no activa las reglas de protección de GitHub.
