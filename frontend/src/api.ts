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

type Method = "GET" | "POST" | "PUT";

let saves = 0;
export const isSaving = () => saves > 0;

export async function api<T>(method: Method, path: string, body?: unknown): Promise<T> {
  return method === "GET" ? send<T>(method, path, body) : whileSaving(() => send<T>(method, path, body));
}

export function upload<T>(path: string, file: File): Promise<T> {
  const form = new FormData();
  form.append("file", file);
  return whileSaving(() => send<T>("POST", path, form));
}

async function whileSaving<T>(action: () => Promise<T>): Promise<T> {
  saves++;
  try {
    return await action();
  } finally {
    saves--;
  }
}

async function send<T>(method: Method, path: string, body?: unknown): Promise<T> {
  const response = await request(method, path, body);
  return (await response.json().catch(() => null)) as T;
}

/** Saves a file from the server. A plain link cannot, because it does not send the login. */
export async function download(path: string, fileName: string): Promise<void> {
  const file = await (await request("GET", path)).blob();
  const link = document.createElement("a");
  link.href = URL.createObjectURL(file);
  link.download = fileName;
  document.body.append(link);
  link.click();
  link.remove();
  // Some phones read the file a moment after the tap
  setTimeout(() => URL.revokeObjectURL(link.href), 60_000);
}

/** Any answer that is not a success becomes an error in the person's language. */
async function request(method: Method, path: string, body?: unknown): Promise<Response> {
  const json = body !== undefined && !(body instanceof FormData);
  const token = localStorage.getItem(TOKEN_KEY);
  let response: Response;
  try {
    response = await fetch(`/api/v1${path}`, {
      method,
      headers: {
        ...(json ? { "Content-Type": "application/json" } : {}),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: json ? JSON.stringify(body) : (body as FormData | undefined),
    });
  } catch {
    throw new Error(text().noConnection);
  }
  if (response.status === 401 && token) {
    clearToken();
    onSignedOut();
  }
  if (!response.ok) {
    const data = await response.json().catch(() => null);
    throw new Error(translateServerError(errorText(data, response.status), getLanguage()));
  }
  return response;
}
