/**
 * 1:1 renderer of the lab YAML schema shared by student and teacher pages.
 * All calculated fields (averages, RMS deviations, target values, uncertainties)
 * are entered by the student — the form never computes answers for them.
 * Uses KaTeX for `latex` formulas, auto-fill for instrument parameters
 * red/yellow/orange borders from report field errors, teacher comments.
 */
import "katex/dist/katex.min.css";
import katex from "katex";
import { Alert, Box, Chip, Stack, TextField, Typography } from "@mui/material";
import { useMemo } from "react";

import type {
  CommentOut,
  FieldErrorOut,
  InstrumentVariant,
  LabDetail,
} from "../types";
import { MSG } from "../messages";

export type FormValues = Record<string, string | number | null>;

type Schema = LabDetail["schema"];

const SEVERITY_COLOR: Record<string, string> = {
  red: "#d32f2f",
  yellow: "#b58a00",
  orange: "#ef6c00",
};

/** Автозаполнение параметров прибора из выбранного варианта (ТЗ 2.4, «порядок не важен»). */
export function instrumentAutoFill(
  schema: Schema,
  role: string,
  variantName: string,
): Record<string, string | number | null> {
  const updates: Record<string, string | number | null> = {};
  const variant: InstrumentVariant | undefined = (
    schema.instruments?.[role]?.variants ?? []
  ).find((v) => v.name === variantName);
  if (!variant) return updates;
  const prefix = `${role}_`;
  for (const field of schema.fields) {
    if (field.auto_from !== `instrument.${role}` || !field.key.startsWith(prefix)) continue;
    const suffix = field.key.slice(prefix.length);
    const map: Record<string, string> = {
      name: variant.name,
      limit: variant.limit,
      limit_unit: variant.limit_unit,
      division: variant.division,
      division_unit: variant.division_unit,
      theta: variant.theta === "=division" ? variant.division : variant.theta,
      theta_unit: variant.theta === "=division" ? variant.division_unit : variant.theta_unit,
    };
    if (suffix in map) updates[field.key] = map[suffix];
  }
  return updates;
}

export function optionsForField(field: LabDetail["schema"]["fields"][number], schema: Schema): string[] {
  if (field.options?.startsWith("instrument.")) {
    const role = field.options.replace("instrument.", "");
    return (schema.instruments?.[role]?.variants ?? []).map((v) => v.name);
  }
  return field.static_options ?? [];
}

/** Шаг кнопок-стрелок = минимальной цене деления прибора (из YAML `step`). */
function stepForField(field: LabDetail["schema"]["fields"][number], schema: Schema): number | undefined {
  if (field.step !== undefined) return field.step;
  const role = field.auto_from?.replace("instrument.", "");
  if (!role) return undefined;
  const division = (schema.instruments?.[role]?.variants ?? [])[0]?.division;
  const parsed = division !== undefined ? Number(division.replace(",", ".")) : NaN;
  return Number.isFinite(parsed) && parsed > 0 ? parsed : undefined;
}

// -------------------------------------------------------------------- renderer

function renderLatex(latex: string): string {
  try {
    return katex.renderToString(latex, { throwOnError: false, displayMode: false });
  } catch {
    return latex;
  }
}

interface ReportFormProps {
  schema: Schema;
  values: FormValues;
  onValueChange: (key: string, value: string | number | null) => void;
  onSelectChange?: (key: string, role: string, variantName: string) => void;
  errors: FieldErrorOut[];
  resolvedKeys: Set<string>;
  comments: CommentOut[];
  readOnly: boolean;
  onFieldContextMenu?: (fieldKey: string, event: React.MouseEvent) => void;
}

export default function ReportForm({
  schema,
  values,
  onValueChange,
  onSelectChange,
  errors,
  resolvedKeys,
  comments,
  readOnly,
  onFieldContextMenu,
}: ReportFormProps) {
  const errorsByKey = useMemo(() => {
    const map = new Map<string, FieldErrorOut>();
    for (const err of errors) {
      if (err.resolved_by_teacher) continue;
      if (!map.has(err.field_key) || map.get(err.field_key)!.severity !== "orange") {
        map.set(err.field_key, err);
      }
    }
    return map;
  }, [errors]);

  const commentsByKey = useMemo(() => {
    const map = new Map<string, CommentOut[]>();
    for (const comment of comments) {
      const list = map.get(comment.field_key) ?? [];
      list.push(comment);
      map.set(comment.field_key, list);
    }
    return map;
  }, [comments]);

  return (
    <Stack spacing={3}>
      {schema.fields.map((field) => {
        if (field.type === "section") {
          return (
            <Typography key={field.key} variant="h6" sx={{ mt: 2, color: "primary.main" }}>
              {field.label}
            </Typography>
          );
        }
        if (field.type === "notice") {
          return (
            <Alert key={field.key} severity="info">
              {field.label}
            </Alert>
          );
        }

        const error = errorsByKey.get(field.key);
        const borderColor = error ? SEVERITY_COLOR[error.severity] : undefined;
        const fieldComments = commentsByKey.get(field.key) ?? [];
        const label = field.latex ? (
          <Box component="span">
            {field.label}{" "}
            <Box component="span" dangerouslySetInnerHTML={{ __html: renderLatex(field.latex) }} />
          </Box>
        ) : (
          field.label
        );

        const commonProps = {
          fullWidth: true,
          disabled: readOnly,
          "data-field-key": field.key,
          onContextMenu:
            onFieldContextMenu !== undefined
              ? (event: React.MouseEvent) => onFieldContextMenu(field.key, event)
              : undefined,
          sx: borderColor
            ? { "& .MuiOutlinedInput-root": { "& fieldset": { borderColor, borderWidth: 2 } } }
            : undefined,
        };

        let input: React.ReactNode;
        if (field.type === "select") {
          const options = optionsForField(field, schema);
          input = (
            <TextField
              {...commonProps}
              label={label}
              value={values[field.key] ?? ""}
              onChange={(e) => {
                onValueChange(field.key, e.target.value);
                const autoRole = field.auto_from?.replace("instrument.", "");
                if (onSelectChange && autoRole) onSelectChange(field.key, autoRole, e.target.value);
              }}
              select
              SelectProps={{ native: true }}
              helperText={error?.message ?? undefined}
              error={Boolean(error)}
            >
              <option value="" />
              {options.map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
            </TextField>
          );
        } else {
          // number | text | unit | calc | derived_text — все редактируемы студентом
          const numeric = field.type === "number";
          const unitOnly = field.auto_from !== undefined && field.type === "unit";
          const step = numeric ? stepForField(field, schema) : undefined;
          const inputProps: Record<string, unknown> = {};
          if (unitOnly) inputProps.readOnly = true;
          if (step !== undefined) inputProps.step = step;
          input = (
            <TextField
              {...commonProps}
              label={label}
              type={numeric ? "number" : "text"}
              value={values[field.key] ?? ""}
              onChange={(e) => onValueChange(field.key, e.target.value === "" ? null : e.target.value)}
              multiline={field.multiline}
              rows={field.multiline ? 4 : undefined}
              inputProps={inputProps}
              className={numeric && step === undefined ? "no-spinner" : undefined}
              helperText={error?.message ?? undefined}
              error={Boolean(error)}
            />
          );
        }

        return (
          <Box key={field.key} sx={field.multiline ? {} : { maxWidth: 420 }}>
            {input}
            {fieldComments.length > 0 && (
              <Box sx={{ mt: 0.5 }}>
                {fieldComments.map((comment) => (
                  <Chip
                    key={comment.id}
                    sx={{ maxWidth: "100%", height: "auto", my: 0.5, whiteSpace: "normal", alignItems: "flex-start" }}
                    color={comment.teacher_fio ? "warning" : "default"}
                    label={
                      <>
                        {comment.teacher_fio ? `Преподаватель: ${comment.teacher_fio}: ` : ""}
                        {comment.text}
                      </>
                    }
                    variant="outlined"
                  />
                ))}
              </Box>
            )}
          </Box>
        );
      })}
      {errors.some(
        (err) => err.message?.includes(MSG.CONCLUSION_MANUAL) || err.message?.includes(MSG.GRAPHS_MANUAL),
      ) && (
        <Alert severity="info">
          {errors
            .filter((err) => err.message?.includes("вручную"))
            .map((err) => err.message)
            .join(" ")}
        </Alert>
      )}
      {resolvedKeys.size > 0 && (
        <Typography variant="caption" color="text.secondary">
          Помеченные преподавателем как верные поля: {Array.from(resolvedKeys).join(", ")}
        </Typography>
      )}
    </Stack>
  );
}
