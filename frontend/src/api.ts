import { errorText } from "./helpers";
import { getLanguage, text } from "./language";
import { translateServerError } from "./serverErrors";

const TOKEN_KEY = "factory-register-token";

let onSignedOut = () => {};
export const setSignedOutHandler = (handler: () => void) => {
  onSignedOut = handler;
};

export const hasToken = () => localStorage.getItem(TOKEN_KEY) !== null;
export const saveToken = (token: string) => localStorage.setItem(TOKEN_KEY, token);
export const clearToken = () => localStorage.removeItem(TOKEN_KEY);

export async function api<T>(method: "GET" | "POST" | "PUT", path: string, body?: unknown): Promise<T> {
  const token = localStorage.getItem(TOKEN_KEY);
  let response: Response;
  try {
    response = await fetch(`/api/v1${path}`, {
      method,
      headers: {
        ...(body === undefined ? {} : { "Content-Type": "application/json" }),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new Error(text().noConnection);
  }
  const data = await response.json().catch(() => null);
  if (response.status === 401 && token) {
    clearToken();
    onSignedOut();
  }
  if (!response.ok) throw new Error(translateServerError(errorText(data, response.status), getLanguage()));
  return data as T;
}
