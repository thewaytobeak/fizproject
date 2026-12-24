/** Shared API types (mirror backend/app/schemas.py). */

export type Role = "student" | "teacher" | "admin" | "moderator";
export type ReportStatus = "draft" | "submitted" | "returned" | "graded";

export interface TokenPair {
  access_token: string;
  refresh_token: string;
  role: Role;
  user_id: number;
}

export interface LabListItem {
  id: number;
  number: number;
  title: string;
  short_title: string;
  is_active: boolean;
  message: string | null;
  my_report_id: number | null;
  report_status: ReportStatus | null;
  grade: string | null;
  returned_at: string | null;
}

export interface LabDetail {
  id: number;
  number: number;
  title: string;
  is_active: boolean;
  autosave_interval_seconds: number;
  my_report_id: number | null;
  report_status: ReportStatus | null;
  grade: string | null;
  schema: {
    lab: { number: number; title: string; conclusion_field_key?: string; [k: string]: unknown };
    fields: LabFieldDef[];
    calc_fields: CalcFieldDef[];
    instruments: Record<string, InstrumentGroup>;
    rounding_fields?: Array<string | { key: string; label?: string; message?: string }>;
    validators?: unknown[];
    graphs?: { key: string; label: string; required: boolean }[];
    derived_vars?: unknown[];
  };
}

export interface LabFieldDef {
  key: string;
  type: "section" | "notice" | "number" | "text" | "select" | "unit" | "calc" | "derived_text";
  label: string;
  measurement?: boolean;
  required?: boolean;
  multiline?: boolean;
  table_group?: string;
  options?: string; // "instrument.<role>" or "static:<comma list>"? backend uses options: "instrument.<role>"
  static_options?: string[];
  auto_from?: string; // "instrument.<role>"
  latex?: string;
  col?: number;
  step?: number;
  sketch_label?: boolean;
  expected?: string;
  readonly_expr?: string;
}

export interface CalcFieldDef {
  key: string;
  expr: string;
  deps: string[];
}

export interface InstrumentGroup {
  label: string;
  variants: InstrumentVariant[];
}

export interface InstrumentVariant {
  name: string;
  limit: string;
  limit_unit: string;
  division: string;
  division_unit: string;
  theta: string;
  theta_unit: string;
}

export interface FieldValueOut {
  field_key: string;
  value: string | number | null;
  field_type: string;
  is_measurement: boolean;
}

export interface FieldErrorOut {
  field_key: string;
  severity: "red" | "yellow" | "orange";
  source: "auto" | "teacher";
  message: string | null;
  resolved_by_teacher: boolean;
}

export interface CommentOut {
  id: number;
  field_key: string;
  text: string;
  teacher_fio?: string | null;
  created_at?: string | null;
}

export interface AttachmentOut {
  id: number;
  field_key: string;
  filename: string;
  mime: string;
  size: number;
}

export interface ReportOut {
  id: number;
  lab_id: number;
  lab_number: string | null;
  lab_title: string | null;
  student_id: number;
  student_fio: string | null;
  status: ReportStatus;
  submitted_at: string | null;
  returned_at: string | null;
  graded_at: string | null;
  grade: string | null;
  fields: FieldValueOut[];
  errors: FieldErrorOut[];
  comments: CommentOut[];
  attachments: AttachmentOut[];
}

export interface TeacherGroupedReport {
  report_id: number;
  group_name: string;
  lab_number: number;
  lab_title: string;
  student_fio: string;
  submitted_at: string | null;
  status: ReportStatus;
  grade: string | null;
}export interface TeacherOut {
  id: number;
  fio: string;
}

export interface PendingUser {
  id: number;
  fio: string;
  login: string;
  group: string | null;
}
