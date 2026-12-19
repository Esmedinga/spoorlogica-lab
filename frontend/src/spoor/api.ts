import axios from "axios";
import { BoardInfo, BuildResult, Port, Project, Run, SystemCheck, Toolchain } from "./types";

const http = axios.create({ baseURL: `${process.env.REACT_APP_BACKEND_URL}/api` });

export const api = {
  boards: () => http.get<BoardInfo[]>("/boards").then((r) => r.data),
  projects: () => http.get<Project[]>("/projects").then((r) => r.data),
  createProject: (name: string, board: string, template: string) =>
    http.post<Project>("/projects", { name, board, template }).then((r) => r.data),
  getProject: (id: string) => http.get<Project>(`/projects/${id}`).then((r) => r.data),
  saveProject: (p: Project) =>
    http.put<Project>(`/projects/${p.id}`, { name: p.name, board: p.board, port: p.port, blocks: p.blocks }).then((r) => r.data),
  deleteProject: (id: string) => http.delete(`/projects/${id}`).then((r) => r.data),
  build: (p: Project) =>
    http.post<BuildResult>("/build", { name: p.name, board: p.board, port: p.port, blocks: p.blocks }).then((r) => r.data),
  systemCheck: () => http.get<SystemCheck>("/system/check", { timeout: 60000 }).then((r) => r.data),
  toolchain: () => http.get<Toolchain>("/toolchain").then((r) => r.data),
  ports: () => http.get<{ ports: Port[] }>("/ports").then((r) => r.data.ports),
  scenarios: () => http.get<{ id: string; label: string }[]>("/scenarios").then((r) => r.data),
  run: (id: string, kind: "compile" | "upload", body: { port: string | null; simulate: boolean; scenario: string }) =>
    http.post<Run>(`/projects/${id}/${kind}`, body).then((r) => r.data),
  runs: (id: string) => http.get<Run[]>(`/projects/${id}/runs`).then((r) => r.data),
};
