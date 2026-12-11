/** TanStack Query hooks over the REST API. */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "./client";
import type {
  LabDetail,
  LabListItem,
  PendingUser,
  ReportOut,
  TeacherGroupedReport,
  TeacherOut,
  TokenPair,
} from "../types";

export function useLabs(enabled: boolean) {
  return useQuery<LabListItem[]>({
    queryKey: ["labs"],
    queryFn: () => api("/labs"),
    enabled,
  });
}

export function useLabDetail(labId: number | undefined, enabled: boolean) {
  return useQuery<LabDetail>({
    queryKey: ["lab", labId],
    queryFn: () => api(`/labs/${labId}`),
    enabled: enabled && labId !== undefined,
  });
}

export function useReport(reportId: number | undefined, enabled: boolean) {
  return useQuery<ReportOut>({
    queryKey: ["report", reportId],
    queryFn: () => api(`/reports/${reportId}`),
    enabled: enabled && reportId !== undefined,
  });
}

export function useOpenReport(labId: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => api<ReportOut>(`/reports/${labId}/open`, { method: "POST" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["labs"] }),
  });
}

export function useAutosave(reportId: number | undefined) {
  return useMutation({
    mutationFn: (fields: { field_key: string; value: string | number | null }[]) =>
      api<unknown>(`/reports/${reportId}/autosave`, { method: "PUT", json: { fields } }),
  });
}

export function useCheckMeasurements(reportId: number | undefined) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => api(`/reports/${reportId}/check-measurements`, { method: "POST" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["report", reportId] }),
  });
}

export function useSubmitReport(reportId: number | undefined) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => api(`/reports/${reportId}/submit`, { method: "POST" }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["report", reportId] });
      qc.invalidateQueries({ queryKey: ["labs"] });
    },
  });
}

export function useTeacherReports(enabled: boolean) {
  return useQuery<TeacherGroupedReport[]>({
    queryKey: ["teacher-reports"],
    queryFn: () => api("/teacher/reports"),
    enabled,
  });
}

export function useSetGrade(reportId: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (grade: string) => api(`/reports/${reportId}/grade`, { method: "POST", json: { grade } }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["report", reportId] });
      qc.invalidateQueries({ queryKey: ["teacher-reports"] });
    },
  });
}

export function useReturnReport(reportId: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => api(`/reports/${reportId}/return`, { method: "POST" }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["report", reportId] });
      qc.invalidateQueries({ queryKey: ["teacher-reports"] });
    },
  });
}

export function useOverride(reportId: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (input: { field_key: string; override_type: "mark_correct" | "mark_incorrect" }) =>
      api(`/reports/${reportId}/overrides`, { method: "POST", json: input }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["report", reportId] }),
  });
}

export function useAddComment(reportId: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (input: { field_key: string; text: string }) =>
      api(`/reports/${reportId}/comments`, { method: "POST", json: input }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["report", reportId] }),
  });
}

export function useTeachers(enabled: boolean) {
  return useQuery<TeacherOut[]>({
    queryKey: ["teachers"],
    queryFn: () => api("/users/teachers"),
    enabled,
  });
}

export function useLogin() {
  return useMutation({
    mutationFn: (input: { login: string; password: string }) =>
      api<TokenPair>("/auth/login", { method: "POST", json: input }),
  });
}

export function useRegister() {
  return useMutation({
    mutationFn: (input: {
      login: string;
      password: string;
      last_name: string;
      first_name: string;
      middle_name?: string;
      group_name: string;
      teacher_id: number;
      consent_pd: boolean;
    }) => api<Record<string, unknown>>("/auth/register", { method: "POST", json: input }),
  });
}

export function usePending(enabled: boolean) {
  return useQuery<PendingUser[]>({
    queryKey: ["pending-users"],
    queryFn: () => api("/users/pending"),
    enabled,
  });
}

export function useConfirmUser() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (userId: number) => api(`/users/${userId}/confirm`, { method: "POST" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["pending-users"] }),
  });
}
