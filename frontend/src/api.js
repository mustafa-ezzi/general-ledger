const TOKEN_KEY = "gl_token";
const API_ROOT = String(import.meta.env.VITE_API_URL || "").replace(/\/$/, "");

function apiUrl(path) {
  return API_ROOT ? `${API_ROOT}/api${path}` : `/api${path}`;
}

export class ApiError extends Error {
  constructor(message, payload, status) {
    super(message);
    this.payload = payload || null;
    this.status = status || 0;
  }
}

function flatten(value) {
  if (!value) return "";
  if (typeof value === "string") return value;
  if (Array.isArray(value)) return value.map(flatten).filter(Boolean).join(" ");
  if (typeof value === "object") {
    return Object.entries(value)
      .filter(([key]) => key !== "shortages")
      .map(([, item]) => flatten(item))
      .filter(Boolean)
      .join(" ");
  }
  return "";
}

function humanizeDetail(detail) {
  if (typeof detail !== "string") return "";
  const trimmed = detail.trim();
  if (!trimmed) return "";
  if (/<!doctype html>|<html[\s>]|Server Error \(500\)/i.test(trimmed)) {
    return "Server error (500). Try again; if it persists, the API database may need a migrate.";
  }
  return trimmed;
}

export function errorText(error) {
  const payload = error?.payload;
  if (payload && typeof payload.detail === "string" && payload.detail) {
    return humanizeDetail(payload.detail);
  }
  return humanizeDetail(flatten(payload)) || error?.message || "Something went wrong.";
}

export async function api(path, { method = "GET", body, params } = {}) {
  const token = localStorage.getItem(TOKEN_KEY);
  const headers = {};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (token && !path.startsWith("/auth/login")) headers.Authorization = `Token ${token}`;
  const query = params
    ? `?${new URLSearchParams(
        Object.entries(params).filter(([, value]) => value !== "" && value !== undefined && value !== null)
      )}`
    : "";
  let response;
  try {
    response = await fetch(`${apiUrl(path)}${query}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError("Cannot reach the server. Check that the API is running and try again.");
  }
  const text = await response.text();
  let data = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = { detail: text };
    }
  }
  if (response.status === 401 && !path.startsWith("/auth/login")) {
    localStorage.removeItem(TOKEN_KEY);
    if (!window.location.pathname.startsWith("/login")) window.location.assign("/login");
  }
  if (!response.ok) {
    const message =
      (data && typeof data.detail === "string" && data.detail) || flatten(data) || "Request failed.";
    throw new ApiError(message, data, response.status);
  }
  return data;
}

export async function uploadFile(path, file) {
  const token = localStorage.getItem(TOKEN_KEY);
  const body = new FormData();
  body.append("file", file);
  const headers = {};
  if (token) headers.Authorization = `Token ${token}`;
  let response;
  try {
    response = await fetch(apiUrl(path), { method: "POST", headers, body });
  } catch {
    throw new ApiError("Cannot reach the server. Check that the API is running and try again.");
  }
  const text = await response.text();
  let data = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = { detail: text };
    }
  }
  if (response.status === 401) {
    localStorage.removeItem(TOKEN_KEY);
    if (!window.location.pathname.startsWith("/login")) window.location.assign("/login");
  }
  if (!response.ok) {
    const message =
      (data && typeof data.detail === "string" && data.detail) || flatten(data) || "Request failed.";
    throw new ApiError(message, data, response.status);
  }
  return data;
}

export function saveToken(token) {
  localStorage.setItem(TOKEN_KEY, token);
}

export function clearToken() {
  localStorage.removeItem(TOKEN_KEY);
}

export function hasToken() {
  return Boolean(localStorage.getItem(TOKEN_KEY));
}
