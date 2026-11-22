const { app, BrowserWindow, dialog } = require("electron");
const { spawn } = require("child_process");
const path = require("path");
const http = require("http");

const PORT = 8001;
const isDev = !app.isPackaged;
const res = (p) => (isDev ? path.join(__dirname, "..", p) : path.join(process.resourcesPath, p));
let backend;

function startBackend() {
  const python = process.env.SPOORBOUWER_PYTHON || "python";
  backend = spawn(python, ["-m", "uvicorn", "server:app", "--host", "127.0.0.1", "--port", String(PORT)], {
    cwd: res("backend"),
    env: { ...process.env, CORS_ORIGINS: "*" },
    windowsHide: true,
  });
  backend.stderr.on("data", (d) => console.log("[backend]", d.toString()));
  backend.on("exit", (code) => code && dialog.showErrorBox("Spoorbouwer", `Lokale service gestopt (code ${code}). Draait MongoDB en is Python met de requirements geïnstalleerd?`));
}

function waitForBackend(retries = 60) {
  return new Promise((resolve, reject) => {
    const tryOnce = (n) =>
      http
        .get(`http://127.0.0.1:${PORT}/api/`, (r) => (r.statusCode === 200 ? resolve() : retry(n)))
        .on("error", () => retry(n));
    const retry = (n) => (n <= 0 ? reject(new Error("Service start niet")) : setTimeout(() => tryOnce(n - 1), 500));
    tryOnce(retries);
  });
}

async function createWindow() {
  const win = new BrowserWindow({
    width: 1600,
    height: 980,
    backgroundColor: "#0c0f11",
    title: "Spoorbouwer",
    webPreferences: { preload: path.join(__dirname, "preload.js"), contextIsolation: true },
  });
  startBackend();
  try {
    await waitForBackend();
  } catch (e) {
    dialog.showErrorBox("Spoorbouwer", "De lokale FastAPI-service kon niet starten. Controleer MongoDB (mongodb://localhost:27017) en Python.");
  }
  win.loadFile(path.join(res(isDev ? "frontend/build" : "frontend"), "index.html"));
}

app.whenReady().then(createWindow);
app.on("window-all-closed", () => {
  if (backend) backend.kill();
  app.quit();
});
