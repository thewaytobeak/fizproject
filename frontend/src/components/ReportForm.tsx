/**
 * 1:1 paper-sheet renderer of the lab YAML schema (ТЗ 4.2) shared by student and teacher pages.
 * All calculated fields (averages, RMS deviations, target values, uncertainties)
 * are entered by the student — the form never computes answers for them.
 * Layout follows the printed report forms: section bands, instrument table,
 * measurement series rows, KaTeX formulas next to input cells.
 */
import "katex/dist/katex.min.css";
import katex from "katex";
import { Alert, Box, Chip, Stack, TextField, Typography } from "@mui/material";
import { useMemo } from "react";

import "../styles/paper.css";
import type {
  CommentOut,
  FieldErrorOut,
  InstrumentVariant,
  LabDetail,
} from "../types";
import { MSG } from "../messages";

export type FormValues = Record<string, string | number | null>;

type Schema = LabDetail["schema"];
type FieldDef = LabDetail["schema"]["fields"][number];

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

export function optionsForField(field: FieldDef, schema: Schema): string[] {
  if (field.options?.startsWith("instrument.")) {
    const role = field.options.replace("instrument.", "");
    return (schema.instruments?.[role]?.variants ?? []).map((v) => v.name);
  }
  return field.static_options ?? [];
}

/** Шаг кнопок-стрелок = минимальной цене деления прибора (из YAML `step`). */
function stepForField(field: FieldDef, schema: Schema): number | undefined {
  if (field.step !== undefined) return field.step;
  const role = field.auto_from?.replace("instrument.", "");
  if (!role) return undefined;
  const division = (schema.instruments?.[role]?.variants ?? [])[0]?.division;
  const parsed = division !== undefined ? Number(division.replace(",", ".")) : NaN;
  return Number.isFinite(parsed) && parsed > 0 ? parsed : undefined;
}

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

type Block =
  | { kind: "section"; field: FieldDef }
  | { kind: "notice"; field: FieldDef }
  | { kind: "instruments"; fields: FieldDef[] }
  | { kind: "series"; fields: FieldDef[] }
  | { kind: "row"; field: FieldDef };

/** Группирует последовательные поля в блоки «бумажного» бланка. */
function buildBlocks(fields: FieldDef[]): Block[] {
  const blocks: Block[] = [];
  let index = 0;
  while (index < fields.length) {
    const field = fields[index];
    if (field.type === "section" || field.type === "notice") {
      blocks.push({ kind: field.type, field });
      index += 1;
      continue;
    }
    if (field.table_group === "instruments") {
      const group: FieldDef[] = [];
      while (index < fields.length && fields[index].table_group === "instruments") {
        group.push(fields[index]);
        index += 1;
      }
      blocks.push({ kind: "instruments", fields: group });
      continue;
    }
    if (field.col === 1) {
      const series: FieldDef[] = [];
      while (index < fields.length && fields[index].col === 1) {
        series.push(fields[index]);
        index += 1;
      }
      blocks.push({ kind: "series", fields: series });
      continue;
    }
    blocks.push({ kind: "row", field });
    index += 1;
  }
  return blocks;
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

  /** Ячейка ввода: доступное имя задаётся через aria-label (для e2e и скринридеров). */
  const renderFieldInput = (field: FieldDef) => {
    const error = errorsByKey.get(field.key);
    const inputProps: Record<string, unknown> = { "aria-label": field.label };
    if (field.type === "unit" && field.auto_from) inputProps.readOnly = true;
    const step = field.type === "number" ? stepForField(field, schema) : undefined;
    if (step !== undefined) inputProps.step = step;

    const common = {
      fullWidth: true,
      disabled: readOnly,
      "data-field-key": field.key,
      onContextMenu:
        onFieldContextMenu !== undefined
          ? (event: React.MouseEvent) => onFieldContextMenu(field.key, event)
          : undefined,
    };

    if (field.type === "select") {
      return (
        <TextField
          {...common}
          value={values[field.key] ?? ""}
          onChange={(e) => {
            onValueChange(field.key, e.target.value);
            const autoRole = field.auto_from?.replace("instrument.", "");
            if (onSelectChange && autoRole) onSelectChange(field.key, autoRole, e.target.value);
          }}
          select
          SelectProps={{ native: true }}
          slotProps={{ htmlInput: inputProps }}
          error={Boolean(error)}
        >
          <option value="" />
          {optionsForField(field, schema).map((option) => (
            <option key={option} value={option}>
              {option}
            </option>
          ))}
        </TextField>
      );
    }

    return (
      <TextField
        {...common}
        type={field.type === "number" ? "number" : "text"}
        value={values[field.key] ?? ""}
        onChange={(e) => onValueChange(field.key, e.target.value === "" ? null : e.target.value)}
        multiline={field.multiline}
        rows={field.multiline ? 4 : undefined}
        slotProps={{ htmlInput: inputProps }}
        className={field.type === "number" && step === undefined ? "no-spinner" : undefined}
        error={Boolean(error)}
      />
    );
  };

  const renderCellComments = (fieldKey: string) =>
    (commentsByKey.get(fieldKey) ?? []).map((comment) => (
      <Box key={comment.id} className="paper-cell-comment">
        <Chip
          sx={{ maxWidth: "100%", height: "auto", whiteSpace: "normal", alignItems: "flex-start" }}
          color={comment.teacher_fio ? "warning" : "default"}
          label={
            <>
              {comment.teacher_fio ? `Преподаватель: ${comment.teacher_fio}: ` : ""}
              {comment.text}
            </>
          }
          variant="outlined"
        />
      </Box>
    ));

  const severityClass = (fieldKey: string): string => {
    const err = errorsByKey.get(fieldKey);
    return err ? ` paper-cell--${err.severity}` : "";
  };

  const renderFieldCell = (field: FieldDef) => (
    <td key={field.key} className={`paper-cell${severityClass(field.key)}`}>
      {renderFieldInput(field)}
      {renderCellComments(field.key)}
    </td>
  );

  const renderBlocks = () =>
    buildBlocks(schema.fields).map((block, blockIndex) => {
      if (block.kind === "section") {
        return (
          <div key={block.field.key} className="paper-section">
            {block.field.label}
          </div>
        );
      }
      if (block.kind === "notice") {
        return (
          <Alert key={block.field.key} severity="info" sx={{ mt: 1 }}>
            {block.field.label}
          </Alert>
        );
      }
      if (block.kind === "instruments") {
        // Группируем поля по прибору (auto_from), заголовки берём из первого прибора
        const byRole = new Map<string, FieldDef[]>();
        for (const field of block.fields) {
          const role = field.auto_from?.replace("instrument.", "") ?? "unknown";
          const list = byRole.get(role) ?? [];
          list.push(field);
          byRole.set(role, list);
        }
        const rows = Array.from(byRole.entries());
        const headers = (rows[0]?.[1] ?? []).map((f) => ({
          key: f.key,
          label: f.label,
          suffix: f.key.slice((f.auto_from?.replace("instrument.", "").length ?? 0) + 1),
        }));
        return (
          <table key={`inst-${blockIndex}`} className="paper-table">
            <thead>
              <tr>
                {headers.map((header, col) => (
                  <th key={header.key} style={{ width: col === 0 ? "32%" : undefined }}>
                    {header.label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map(([role, fields]) => (
                <tr key={role}>
                  {headers.map((header) => {
                    const field = fields.find((f) => f.key.endsWith(`_${header.suffix}`));
                    return field ? renderFieldCell(field) : <td key={header.key} />;
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        );
      }
      if (block.kind === "series") {
        return (
          <table key={`series-${blockIndex}`} className="paper-table">
            <thead>
              <tr>
                {block.fields.map((field) => (
                  <th key={field.key}>{field.label}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              <tr>{block.fields.map(renderFieldCell)}</tr>
            </tbody>
          </table>
        );
      }
      const field = block.field;
      const error = errorsByKey.get(field.key);
      return (
        <table key={field.key} className="paper-table">
          <tbody>
            <tr>
              <td className="paper-label-cell">
                <span>{field.label}</span>
                {field.latex && (
                  <span
                    className="paper-formula"
                    dangerouslySetInnerHTML={{ __html: renderLatex(field.latex) }}
                  />
                )}
                {error?.message && (
                  <Typography component="div" variant="caption" color="error">
                    {error.message}
                  </Typography>
                )}
              </td>
              <td className={`paper-cell${severityClass(field.key)}`}>
                {renderFieldInput(field)}
                {renderCellComments(field.key)}
              </td>
            </tr>
          </tbody>
        </table>
      );
    });

  return (
    <Stack spacing={2}>
      <div className="paper-sheet">
        <div className="paper-sheet-title">Бланк отчета по лабораторной работе</div>
        {renderBlocks()}
      </div>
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
