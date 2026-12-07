import { User, UserRole } from "../types";
import { apiFetch } from "./apiClient";

interface ApiUser {
  id: number;
  name: string;
  email: string;
  role: string;
  is_active: boolean;
  created_at: string;
}

interface TokenResponse {
  access_token: string;
  user: ApiUser;
}

export function toUser(user: ApiUser): User {
  return {
    id: String(user.id),
    name: user.name,
    email: user.email,
    role: user.role === "ADMIN" ? "ADMIN" : "USER",
    isActive: user.is_active,
    createdAt: user.created_at,
  };
}

export async function loginUser(email: string, password: string): Promise<{ user: User; token: string }> {
  const data = await apiFetch<TokenResponse>("/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
  return { user: toUser(data.user), token: data.access_token };
}

/** Sign up as an attendee. The API always gives new accounts the USER role. */
export async function registerUser(name: string, email: string, password: string): Promise<{ user: User; token: string }> {
  const data = await apiFetch<TokenResponse>("/auth/register", {
    method: "POST",
    body: JSON.stringify({ name, email, password }),
  });
  return { user: toUser(data.user), token: data.access_token };
}

// ---- Accounts, for hosts ----

export async function getAllUsers(): Promise<User[]> {
  const users = await apiFetch<ApiUser[]>("/users");
  return users.map(toUser);
}

export async function createUser(name: string, email: string, password: string, role: UserRole): Promise<User> {
  return toUser(await apiFetch<ApiUser>("/users", { method: "POST", body: JSON.stringify({ name, email, password, role }) }));
}

export async function updateUser(id: string, changes: { role?: UserRole; isActive?: boolean }): Promise<User> {
  const body = {
    ...(changes.role ? { role: changes.role } : {}),
    ...(changes.isActive === undefined ? {} : { is_active: changes.isActive }),
  };
  return toUser(await apiFetch<ApiUser>(`/users/${id}`, { method: "PATCH", body: JSON.stringify(body) }));
}
