/** Small shared helper for TanStack Query / fetch error messages. */
import type { NavigateFunction } from "react-router-dom";

export function getErrorMessage(error: unknown): string {
  if (error instanceof Error && error.message) return error.message;
  if (typeof error === "string") return error;
  return "Произошла ошибка";
}

export function navigateByRole(role: string | null, navigate: NavigateFunction): void {
  navigate(role === "teacher" ? "/teacher" : role === "admin" ? "/admin" : role === "moderator" ? "/moderator" : "/");
}
