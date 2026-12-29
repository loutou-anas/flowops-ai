import { request } from "./api";
export type Role = "admin" | "operator" | "reviewer";
export type User = { id: string; username: string; role: Role; active: boolean };
export type LoginResult = { access_token: string; token_type: "bearer"; expires_in: number; user: User };
export const login = (username: string, password: string) =>
  request<LoginResult>("/api/v1/auth/login", {method:"POST",body:JSON.stringify({username,password})});
export const me = () => request<User>("/api/v1/auth/me");
