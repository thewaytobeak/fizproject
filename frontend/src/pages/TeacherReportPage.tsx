import {
  Alert,
  Box,
  Button,
  Chip,
  Menu,
  MenuItem,
  Snackbar,
  TextField,
  Typography,
} from "@mui/material";
import { useState } from "react";
import { useNavigate, useParams } from "react-router-dom";

import { useAddComment, useLabDetail, useOverride, useReport, useReturnReport, useSetGrade } from "../api/hooks";
import ReportForm from "../components/ReportForm";
import { MSG } from "../messages";
import { getErrorMessage } from "./error";

export default function TeacherReportPage() {
  const { reportId } = useParams();
  const navigate = useNavigate();
  const id = Number(reportId ?? 0);
  const report = useReport(id, Boolean(id));
  // Форма рендерится по 1:1 YAML-схеме лабораторной (ТЗ 4.2)
  const lab = useLabDetail(report.data?.lab_id, Boolean(report.data));

  const [menu, setMenu] = useState<{ x: number; y: number; fieldKey: string } | null>(null);
  const [commentFor, setCommentFor] = useState<string | null>(null);
  const [commentText, setCommentText] = useState("");
  const [gradeInput, setGradeInput] = useState("");
  const [snackbar, setSnackbar] = useState<string | null>(null);
  const [pageError, setPageError] = useState<string | null>(null);

  const override = useOverride(id);
  const addComment = useAddComment(id);
  const setGrade = useSetGrade(id);
  const returnReport = useReturnReport(id);

  if (report.isError) return <Typography color="error">{getErrorMessage(report.error)}</Typography>;
  if (report.isLoading || lab.isLoading || !report.data || !lab.data?.schema) return <Typography>Загрузка…</Typography>;

  const data = report.data;
  const canGrade = data.status === "submitted";

  const handleMenuAction = (action: "mark_correct" | "mark_incorrect" | "comment") => {
    if (!menu) return;
    setMenu(null);
    if (action === "comment") {
      setCommentFor(menu.fieldKey);
      return;
    }
    override.mutate({ field_key: menu.fieldKey, override_type: action });
  };

  const submitGrade = () => {
    if (!gradeInput.trim()) {
      setPageError("Укажите оценку");
      return;
    }
    setGrade.mutate(gradeInput.trim(), {
      onSuccess: () => setSnackbar("Оценка зафиксирована"),
      onError: (error) => setPageError(getErrorMessage(error)),
    });
  };

  const submitReturn = () => {
    returnReport.mutate(undefined, {
      onSuccess: () => setSnackbar("Отчет отправлен на доработку"),
      onError: (error) => setPageError(getErrorMessage(error)),
    });
  };

  const submitComment = () => {
    if (!commentFor || !commentText.trim()) return;
    addComment.mutate(
      { field_key: commentFor, text: commentText.trim() },
      {
        onSuccess: () => {
          setCommentFor(null);
          setCommentText("");
        },
        onError: (error) => setPageError(getErrorMessage(error)),
      },
    );
  };

  return (
    <Box>
      <Box sx={{ display: "flex", alignItems: "center", gap: 2, mb: 2 }}>
        <Typography variant="h5">
          Отчет — {data.lab_number} «{data.lab_title}»
        </Typography>
        {data.status === "graded" && (
          <Chip color="success" size="small" label={`оценка: ${data.grade ?? "—"}`} />
        )}
        {data.status === "submitted" && <Chip color="info" size="small" label="на проверке" />}
        {data.status === "returned" && (
          <Chip color="warning" size="small" label="возвращено на доработку" />
        )}
        <Box sx={{ flexGrow: 1 }} />
        <Button onClick={() => navigate("/teacher")}>К списку отчетов</Button>
      </Box>

      <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
        {data.student_fio} · {data.submitted_at ? data.submitted_at.replace("T", " ").slice(0, 16) : ""}
      </Typography>

      {pageError && (
        <Alert severity="error" sx={{ mb: 2 }} onClose={() => setPageError(null)}>
          {pageError}
        </Alert>
      )}

      <ReportForm
        schema={lab.data!.schema}
        values={Object.fromEntries(data.fields.map((field) => [field.field_key, field.value]))}
        onValueChange={() => undefined}
        onSelectChange={undefined}
        errors={data.errors}
        resolvedKeys={new Set(data.errors.filter((error) => error.resolved_by_teacher).map((error) => error.field_key))}
        comments={data.comments}
        readOnly
        onFieldContextMenu={(fieldKey, event) => {
          event.preventDefault();
          setMenu({ x: event.clientX, y: event.clientY, fieldKey });
        }}
      />

      <Box sx={{ mt: 4, display: "flex", alignItems: "center", gap: 2 }}>
        <Typography>{MSG.GRADE_SET_LABEL}</Typography>
        <TextField
          size="small"
          sx={{ width: 90 }}
          type="number"
          slotProps={{ htmlInput: { min: 1, max: 5, "data-testid": "grade-input" } }}
          value={gradeInput}
          onChange={(event) => setGradeInput(event.target.value)}
        />
        <Button variant="contained" onClick={submitGrade} disabled={!canGrade} data-testid="set-grade">
          Выставить оценку
        </Button>
        <Button color="warning" onClick={submitReturn} disabled={!canGrade} data-testid="return-report">
          {MSG.SEND_TO_REVISION}
        </Button>
      </Box>

      <Menu
        open={menu !== null}
        onClose={() => setMenu(null)}
        anchorReference="anchorPosition"
        anchorPosition={menu ? { top: menu.y, left: menu.x } : undefined}
      >
        <MenuItem onClick={() => handleMenuAction("mark_correct")}>{MSG.MARK_CORRECT}</MenuItem>
        <MenuItem onClick={() => handleMenuAction("mark_incorrect")}>{MSG.MARK_INCORRECT}</MenuItem>
        <MenuItem onClick={() => handleMenuAction("comment")}>{MSG.LEAVE_COMMENT}</MenuItem>
      </Menu>

      <Menu open={commentFor !== null} onClose={() => setCommentFor(null)} anchorReference="none">
        <Box sx={{ p: 2 }}>
          <TextField
            size="small"
            label="Комментарий к полю"
            value={commentText}
            onChange={(event) => setCommentText(event.target.value)}
            slotProps={{ htmlInput: { "data-testid": "comment-input" } }}
          />
          <Button sx={{ ml: 1 }} onClick={submitComment} data-testid="comment-save">
            {MSG.SAVE}
          </Button>
        </Box>
      </Menu>

      <Snackbar open={snackbar !== null} autoHideDuration={4000} onClose={() => setSnackbar(null)} message={snackbar ?? ""} />
    </Box>
  );
}
