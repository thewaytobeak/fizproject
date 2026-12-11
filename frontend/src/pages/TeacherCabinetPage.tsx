import { Box, Chip, List, ListItemButton, ListSubheader, Typography } from "@mui/material";
import { useMemo } from "react";
import { useNavigate } from "react-router-dom";

import { useTeacherReports } from "../api/hooks";
import type { TeacherGroupedReport } from "../types";
import { getErrorMessage } from "./error";

const STATUS_LABEL: Record<string, { label: string; color: "success" | "warning" | "info" | "default" }> = {
  submitted: { label: "на проверке", color: "info" },
  returned: { label: "возвращено на доработку", color: "warning" },
  graded: { label: "оценка: —", color: "success" },
};

export default function TeacherCabinetPage() {
  const reports = useTeacherReports(true);
  const navigate = useNavigate();

  const groups = useMemo(() => {
    const map = new Map<string, TeacherGroupedReport[]>();
    for (const row of reports.data ?? []) {
      const list = map.get(row.group_name) ?? [];
      list.push(row);
      map.set(row.group_name, list);
    }
    return Array.from(map.entries());
  }, [reports.data]);

  if (reports.isError) return <Typography color="error">{getErrorMessage(reports.error)}</Typography>;

  return (
    <>
      <Typography variant="h5" gutterBottom>
        Кабинет преподавателя — отчеты по группам
      </Typography>
      {groups.length === 0 && <Typography color="text.secondary">Пока нет отправленных отчетов</Typography>}
      {groups.map(([groupName, rows]) => (
        <List key={groupName} subheader={<ListSubheader disableSticky>Группа {groupName}</ListSubheader>}>
          {rows.map((row) => {
            const meta = STATUS_LABEL[row.status];
            return (
              <ListItemButton
                key={row.report_id}
                onClick={() => navigate(`/teacher/reports/${row.report_id}`)}
                sx={{ borderBottom: "1px solid rgba(0,0,0,0.08)" }}
              >
                <Box sx={{ flexGrow: 1 }}>
                  <Typography>
                    Лабораторная работа №{row.lab_number} «{row.lab_title}»
                  </Typography>
                  <Typography variant="body2" color="text.secondary">
                    {row.student_fio} · {row.submitted_at ? row.submitted_at.replace("T", " ").slice(0, 16) : ""}
                  </Typography>
                </Box>
                {meta && (
                  <Chip
                    size="small"
                    color={meta.color}
                    label={row.status === "graded" ? `оценка: ${row.grade ?? "—"}` : meta.label}
                  />
                )}
              </ListItemButton>
            );
          })}
        </List>
      ))}
    </>
  );
}
