const { contextBridge } = require("electron");

contextBridge.exposeInMainWorld("spoorbouwer", { platform: process.platform, desktop: true });
