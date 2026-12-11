import {
  Alert,
  Box,
  Button,
  Chip,
  Dialog,
  DialogActions,
  DialogContent,
  DialogContentText,
  DialogTitle,
  Snackbar,
  Typography,
} from "@mui/material";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";

import { ApiError } from "../api/client";
import {
  useAutosave,
  useCheckMeasurements,
  useLabDetail,
  useOpenReport,
  useReport,
  useSubmitReport,
} from "../api/hooks";
import ReportForm, { computeCalcFields, instrumentAutoFill, type FormValues } from "../components/ReportForm";
import { MSG } from "../messages";
import { getErrorMessage } from "./error";
import type { FieldErrorOut, ReportStatus } from "../types";

interface CheckResult {
  ok: boolean;
  message: string;
  errors: FieldErrorOut[];
}

function statusChip(status: ReportStatus | null, grade: string | null): React.ReactNode | null {
  switch (status) {
    case "submitted":
      return <Chip color="info" size="small" label={MSG.ON_CHECK_LABEL} />;
    case "returned":
      return <Chip color="warning" size="small" label={MSG.RETURNED_LABEL} />;
    case "graded":
      return <Chip color="success" size="small" label={`${MSG.GRADE_LABEL}: ${grade ?? "—"}`} />;
    default:
      return null;
  }
}

export default function StudentReportPage() {
  const { labId } = useParams();
  const navigate = useNavigate();
  const lab = useLabDetail(labId ? Number(labId) : undefined, true);
  const openReport = useOpenReport(Number(labId ?? 0));

  const myReportId = lab.data?.my_report_id ?? null;
  const [openedReportId, setOpenedReportId] = useState<number | null>(null);
  const openTried = useRef(false);
  useEffect(() => {
    if (!lab.data || myReportId !== null || openTried.current) return;
    openTried.current = true;
    openReport.mutate(undefined, {
      onSuccess: (report) => setOpenedReportId(report.id),
      onError: () => undefined, // 409 busy → чтобы показать read-only состояние
    });
  }, [lab.data, myReportId, openReport]);

  const reportId = myReportId ?? openedReportId;
  const report = useReport(reportId ?? undefined, reportId !== null);

  const [values, setValues] = useState<FormValues>({});
  const [saveState, setSaveState] = useState<"idle" | "saving" | "saved">("idle");
  const [checkResult, setCheckResult] = useState<CheckResult | null>(null);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [snackbar, setSnackbar] = useState<string | null>(null);
  const autosave = useAutosave(reportId ?? undefined);
  const checkMeasurements = useCheckMeasurements(reportId ?? undefined);
  const submitReport = useSubmitReport(reportId ?? undefined);

  // Загрузка сохраненных значений из черновика один раз
  const loadedRef = useRef<number | null>(null);
  useEffect(() => {
    if (!report.data || loadedRef.current === report.data.id) return;
    loadedRef.current = report.data.id;
    const initial: FormValues = {};
    for (const field of report.data.fields) {
      initial[field.field_key] = field.value;
    }
    setValues(initial);
  }, [report.data]);

  // Скелет значений (пустые поля для schema fields), чтобы select/calc рендерились согласованно
  useEffect(() => {
    if (!lab.data) return;
    setValues((prev) => {
      const next = { ...prev };
      for (const field of lab.data!.schema.fields) {
        if (!(field.key in next)) next[field.key] = null;
      }
      return next;
    });
  }, [lab.data]);

  const schema = lab.data?.schema;
  const computed = useMemo(
    () => (schema ? computeCalcFields(schema, values) : {}),
    [schema, values],
  );
  const effective: FormValues = useMemo(() => ({ ...values, ...computed }), [values, computed]);

  // Автосохранение: после паузы 1.2с при изменении + каждые autosave_interval секунд
  const autosaveTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const doAutosave = useCallback(() => {
    if (!schema || reportId === null) return;
    setSaveState("saving");
    const payload = schema.fields
      .filter((field) => !["section", "notice"].includes(field.type))
      .map((field) => ({
        field_key: field.key,
        value: (effective[field.key] ?? null) as string | number | null,
      }));
    autosave.mutate(payload, { onSuccess: () => setSaveState("saved") });
  }, [autosave, effective, reportId, schema]);

  useEffect(() => {
    if (reportId === null || !schema) return;
    if (loadedRef.current === null) return; // еще не загружены сохраненные значения
    autosaveTimer.current = setTimeout(doAutosave, 1200);
    return () => {
      if (autosaveTimer.current) clearTimeout(autosaveTimer.current);
    };
  }, [doAutosave, reportId, schema]);

  useEffect(() => {
    if (!lab.data?.autosave_interval_seconds) return;
    const interval = setInterval(doAutosave, lab.data.autosave_interval_seconds * 1000);
    return () => clearInterval(interval);
  }, [doAutosave, lab.data?.autosave_interval_seconds]);

  const handleChange = useCallback((key: string, value: string | number | null) => {
    setValues((prev) => ({ ...prev, [key]: value }));
  }, []);

  const handleSelectChange = useCallback(
    (key: string, role: string, variantName: string) => {
      if (!schema) return;
      setValues((prev) => ({ ...prev, ...instrumentAutoFill(schema, role, variantName) }));
      void key;
    },
    [schema],
  );

  const doCheckMeasurements = () => {
    checkMeasurements.mutate(undefined, {
      onSuccess: (data) => {
        const out = data as { ok: boolean; message: string; errors: FieldErrorOut[] };
        setCheckResult(out);
      },
      onError: (error) => setSnackbar(getErrorMessage(error)),
    });
  };

  const doSubmit = () => {
    setConfirmOpen(false);
    submitReport.mutate(undefined, {
      onSuccess: () => {
        setSnackbar(MSG.SUBMIT_SUCCESS);
        void report.refetch();
      },
      onError: (error) => {
        if (error instanceof ApiError && error.status === 409) {
          setSnackbar(MSG.REPORT_BUSY);
        } else {
          setSnackbar(getErrorMessage(error));
        }
      },
    });
  };

  if (lab.isError) return <Typography color="error">{getErrorMessage(lab.error)}</Typography>;
  // Ждем и схему л/р, и данные черновика — иначе начальные значения затрут ввод
  if (lab.isLoading || !lab.data || !schema || reportId === null || !report.data) {
    return <Typography>Загрузка…</Typography>;
  }

  const currentStatus = report.data?.status ?? null;
  const editable = currentStatus === null || currentStatus === "draft" || currentStatus === "returned";
  const reportErrors = report.data?.errors ?? [];
  const resolvedKeys = new Set(
    (report.data?.errors ?? []).filter((error) => error.resolved_by_teacher).map((error) => error.field_key),
  );

  return (
    <Box>
      <Box sx={{ display: "flex", alignItems: "center", gap: 2, mb: 2 }}>
        <Typography variant="h5">{lab.data.title}</Typography>
        {statusChip(currentStatus, report.data?.grade ?? null)}
        {saveState === "saving" && <Typography variant="caption">{MSG.AUTO_SAVING}</Typography>}
        {saveState === "saved" && <Typography variant="caption">{MSG.AUTO_SAVED}</Typography>}
        <Box sx={{ flexGrow: 1 }} />
        <Button onClick={() => navigate("/")}>К списку работ</Button>
      </Box>

      {currentStatus === "submitted" && (
        <Alert severity="info" sx={{ mb: 2 }}>
          {MSG.REPORT_BUSY}
        </Alert>
      )}
      {checkResult && (
        <Alert
          severity={checkResult.ok ? "success" : "warning"}
          sx={{ mb: 2 }}
          onClose={() => setCheckResult(null)}
        >
          {checkResult.message}
          {checkResult.errors.length > 0 && (
            <Box component="ul" sx={{ m: 0.5, pl: 3 }}>
              {checkResult.errors.slice(0, 8).map((error) => (
                <li key={`${error.field_key}-${error.message}`}>
                  <b>{error.field_key}</b>: {error.message}
                </li>
              ))}
            </Box>
          )}
        </Alert>
      )}

      <ReportForm
        schema={schema}
        values={effective}
        onValueChange={handleChange}
        onSelectChange={handleSelectChange}
        errors={[...reportErrors, ...(checkResult?.errors ?? [])]}
        resolvedKeys={resolvedKeys}
        comments={report.data?.comments ?? []}
        readOnly={!editable}
      />

      {editable && (
        <Box sx={{ mt: 4, display: "flex", gap: 2 }}>
          <Button variant="outlined" onClick={doCheckMeasurements} disabled={reportId === null}>
            проверить измерения
          </Button>
          <Button variant="contained" onClick={() => setConfirmOpen(true)} disabled={reportId === null}>
            отправить отчет преподавателю
          </Button>
        </Box>
      )}

      <Dialog open={confirmOpen} onClose={() => setConfirmOpen(false)}>
        <DialogTitle>Отправка отчета</DialogTitle>
        <DialogContent>
          <DialogContentText>{MSG.SUBMIT_CONFIRM}</DialogContentText>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setConfirmOpen(false)}>No</Button>
          <Button
            variant="contained"
            onClick={doSubmit}
            autoFocus
            data-testid="submit-yes"
          >
            Yes
          </Button>
        </DialogActions>
      </Dialog>

      <Snackbar
        open={snackbar !== null}
        autoHideDuration={5000}
        onClose={() => setSnackbar(null)}
        message={snackbar ?? ""}
      />
    </Box>
  );
}
