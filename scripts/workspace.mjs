import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const isWindows = process.platform === 'win32';
const python = isWindows ? 'python' : 'python3';
const vite = path.join(root, 'apps', 'frontend', 'node_modules', 'vite', 'bin', 'vite.js');
const pip = isWindows
  ? path.join(root, 'apps', 'backend', '.venv', 'Scripts', 'python.exe')
  : path.join(root, 'apps', 'backend', '.venv', 'bin', 'python');
const backendEnv = {
  ...process.env,
  PYTHONPATH: [
    path.join(root, 'apps', 'backend'),
    path.join(root, 'libs', 'python'),
    process.env.PYTHONPATH
  ]
    .filter(Boolean)
    .join(path.delimiter)
};

function run(command, args, options = {}) {
  return new Promise((resolve, reject) => {
    const child = spawn(command, args, {
      cwd: options.cwd ?? root,
      env: options.env ?? process.env,
      stdio: 'inherit'
    });
    child.once('error', reject);
    child.once('exit', (code) => {
      if (code === 0) resolve();
      else reject(new Error(`${command} terminó con código ${code ?? 'desconocido'}`));
    });
  });
}

async function runPython(args) {
  try {
    await run(pip, args, { env: backendEnv });
  } catch (error) {
    if (error.code !== 'ENOENT') throw error;
    await run(python, args, { env: backendEnv });
  }
}

const task = process.argv[2];

try {
  switch (task) {
    case 'frontend':
      await run(process.execPath, [vite, '--host', '0.0.0.0'], {
        cwd: path.join(root, 'apps', 'frontend')
      });
      break;
    case 'backend':
      await runPython(['-m', 'uvicorn', 'app.main:app', '--reload', '--app-dir', 'apps/backend']);
      break;
    case 'dev': {
      const children = [
        spawn(process.execPath, [vite, '--host', '0.0.0.0'], {
          cwd: path.join(root, 'apps', 'frontend'),
          stdio: 'inherit'
        }),
        spawn(pip, ['-m', 'uvicorn', 'app.main:app', '--reload', '--app-dir', 'apps/backend'], {
          cwd: root,
          env: backendEnv,
          stdio: 'inherit'
        })
      ];
      let stopping = false;
      const stop = () => {
        if (stopping) return;
        stopping = true;
        for (const child of children) {
          if (child.exitCode === null) child.kill();
        }
      };
      process.once('SIGINT', stop);
      process.once('SIGTERM', stop);
      await Promise.all(children.map((child) => new Promise((resolve, reject) => {
        child.once('error', (error) => {
          stop();
          reject(error);
        });
        child.once('exit', (code) => {
          if (stopping) {
            resolve();
            return;
          }
          stop();
          if (code !== 0) reject(new Error(`Proceso terminó con código ${code}`));
          else resolve();
        });
      })));
      break;
    }
    case 'backend-install':
      await run(python, ['-m', 'venv', path.join(root, 'apps', 'backend', '.venv')]);
      await run(pip, ['-m', 'pip', 'install', '-r', 'apps/backend/requirements.txt']);
      break;
    case 'backend-test':
      await runPython(['-m', 'pytest', 'apps/backend/tests']);
      break;
    case 'docker-up':
      await run('docker', ['compose', 'up', '--build', '-d']);
      break;
    case 'docker-down':
      await run('docker', ['compose', 'down']);
      break;
    case 'docker-clean':
      await run('docker', ['compose', 'down', '--remove-orphans', '--volumes']);
      break;
    default:
      throw new Error(`Tarea desconocida: ${task}`);
  }
} catch (error) {
  console.error(error.message);
  process.exitCode = 1;
}
