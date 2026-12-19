const { app, BrowserWindow, dialog, shell } = require("electron");
const { spawn } = require("child_process");
const path = require("path");
const http = require("http");
const fs = require("fs");

const PORT = 8001;
const isDev = !app.isPackaged;
const res = (p) => (isDev ? path.join(__dirname, "..", p) : path.join(process.resourcesPath, p));
let backend;
let quitting = false;

if (!app.requestSingleInstanceLock()) app.quit();

function arduinoEnv() {
  const dir = isDev ? path.join(__dirname, "build", "arduino") : res("arduino");
  const exe = path.join(dir, "arduino-cli.exe");
  if (!fs.existsSync(exe)) return {};
  const downloads = path.join(app.getPath("userData"), "arduino-downloads");
  fs.mkdirSync(downloads, { recursive: true });
  return {
    ARDUINO_CLI_PATH: exe,
    SPOORBOUWER_BUNDLED_CLI: "1",
    ARDUINO_DIRECTORIES_DATA: path.join(dir, "data"),
    ARDUINO_DIRECTORIES_USER: path.join(dir, "user"),
    ARDUINO_DIRECTORIES_DOWNLOADS: downloads,
    ARDUINO_UPDATER_ENABLE_NOTIFICATION: "false",
  };
}

function serviceEnv() {
  return {
    ...process.env,
    ...arduinoEnv(),
    MONGO_URL: process.env.SPOORBOUWER_MONGO_URL || "mongodb://localhost:27017",
    DB_NAME: process.env.SPOORBOUWER_DB_NAME || "spoorbouwer",
    CORS_ORIGINS: "*",
    SPOORBOUWER_PORT: String(PORT),
    PYTHONUNBUFFERED: "1",
  };
}

function startBackend() {
  const logFile = path.join(app.getPath("userData"), "service.log");
  const log = fs.createWriteStream(logFile, { flags: "w" });
  if (isDev) {
    const python = process.env.SPOORBOUWER_PYTHON || "python";
    backend = spawn(python, ["service_main.py"], { cwd: res("backend"), env: serviceEnv(), windowsHide: true });
  } else {
    const exe = path.join(res("service"), "spoorbouwer-service.exe");
    backend = spawn(exe, [], { cwd: res("service"), env: serviceEnv(), windowsHide: true });
  }
  backend.stdout.pipe(log);
  backend.stderr.pipe(log);
  backend.on("error", (e) => dialog.showErrorBox("Spoorbouwer", `Lokale service kon niet starten: ${e.message}`));
  backend.on("exit", (code) => {
    if (!quitting && code) {
      dialog.showErrorBox("Spoorbouwer", `Lokale service gestopt (code ${code}). Zie log:\n${logFile}`);
    }
  });
}

function getJson(url) {
  return new Promise((resolve, reject) => {
    http
      .get(url, (r) => {
        let body = "";
        r.on("data", (c) => (body += c));
        r.on("end", () => {
          try {
            resolve(JSON.parse(body));
          } catch (e) {
            reject(e);
          }
        });
      })
      .on("error", reject);
  });
}

async function waitForService(retries = 80) {
  for (let i = 0; i < retries; i++) {
    try {
      return await getJson(`http://127.0.0.1:${PORT}/api/health`);
    } catch (e) {
      await new Promise((r) => setTimeout(r, 500));
    }
  }
  return null;
}

async function createWindow() {
  const win = new BrowserWindow({
    width: 1600,
    height: 980,
    backgroundColor: "#0c0f11",
    title: "Spoorbouwer",
    autoHideMenuBar: true,
    icon: path.join(__dirname, "assets", "icon.ico"),
    webPreferences: { preload: path.join(__dirname, "preload.js"), contextIsolation: true },
  });
  startBackend();
  const health = await waitForService();
  if (!health) {
    dialog.showErrorBox("Spoorbouwer", "De lokale service reageert niet. Is poort 8001 vrij? Zie service.log in %APPDATA%\\Spoorbouwer.");
  } else if (!health.mongo) {
    const r = await dialog.showMessageBox(win, {
      type: "warning",
      title: "MongoDB niet bereikbaar",
      message: "MongoDB draait niet op mongodb://localhost:27017.",
      detail: "Installeer MongoDB Community Server als Windows-service, of start de service 'MongoDB Server' via Services. Zonder MongoDB kunnen projecten niet worden opgeslagen.",
      buttons: ["Doorgaan", "MongoDB downloaden"],
    });
    if (r.response === 1) shell.openExternal("https://www.mongodb.com/try/download/community");
  }
  win.loadFile(path.join(res(isDev ? "frontend/build" : "frontend"), "index.html"));
}

app.whenReady().then(createWindow);
app.on("before-quit", () => {
  quitting = true;
  if (backend && !backend.killed) backend.kill();
});
app.on("window-all-closed", () => app.quit());
