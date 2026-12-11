import { Alert, Box, Button, List, ListItem, ListItemText, TextField, Typography } from "@mui/material";
import { useState } from "react";

import { ApiError } from "../api/client";
import { api } from "../api/client";
import { useQueryClient } from "@tanstack/react-query";
import { getErrorMessage } from "./error";

export default function AdminPage() {
  const qc = useQueryClient();
  const [teacherForm, setTeacherForm] = useState({ login: "", password: "", last_name: "", first_name: "" });
  const [groupName, setGroupName] = useState("");
  const [feedback, setFeedback] = useState<{ ok: boolean; text: string } | null>(null);
  const [teachers, setTeachers] = useState<Array<{ id: number; login: string; fio: string; status: string }>>([]);
  const [loaded, setLoaded] = useState(false);

  const refreshTeachers = async () => {
    try {
      setTeachers(await api("/admin/teachers"));
      setLoaded(true);
    } catch (error) {
      setFeedback({ ok: false, text: getErrorMessage(error) });
    }
  };

  const createTeacher = async (event: React.FormEvent) => {
    event.preventDefault();
    try {
      await api("/admin/teachers", { method: "POST", json: teacherForm });
      setFeedback({ ok: true, text: "Преподаватель создан" });
      setTeacherForm({ login: "", password: "", last_name: "", first_name: "" });
      await refreshTeachers();
    } catch (error) {
      setFeedback({ ok: false, text: error instanceof ApiError ? error.detail : getErrorMessage(error) });
    }
  };

  const createGroup = async (event: React.FormEvent) => {
    event.preventDefault();
    try {
      await api("/admin/groups", { method: "POST", json: { name: groupName } });
      setFeedback({ ok: true, text: "Группа создана" });
      setGroupName("");
      await qc.invalidateQueries({ queryKey: ["groups"] });
    } catch (error) {
      setFeedback({ ok: false, text: error instanceof ApiError ? error.detail : getErrorMessage(error) });
    }
  };

  if (!loaded) void refreshTeachers();

  return (
    <Box sx={{ maxWidth: 720 }}>
      <Typography variant="h5" gutterBottom>
        Кабинет администратора
      </Typography>
      {feedback && (
        <Alert severity={feedback.ok ? "success" : "error"} sx={{ mb: 2 }} onClose={() => setFeedback(null)}>
          {feedback.text}
        </Alert>
      )}

      <Typography variant="h6" gutterBottom>
        Создать преподавателя
      </Typography>
      <Box component="form" onSubmit={createTeacher} sx={{ display: "flex", gap: 1, flexWrap: "wrap" }}>
        <TextField size="small" label="Фамилия" required value={teacherForm.last_name} onChange={(e) => setTeacherForm((prev) => ({ ...prev, last_name: e.target.value }))} />
        <TextField size="small" label="Имя" required value={teacherForm.first_name} onChange={(e) => setTeacherForm((prev) => ({ ...prev, first_name: e.target.value }))} />
        <TextField size="small" label="Логин" required value={teacherForm.login} onChange={(e) => setTeacherForm((prev) => ({ ...prev, login: e.target.value }))} />
        <TextField size="small" label="Пароль" type="password" required value={teacherForm.password} onChange={(e) => setTeacherForm((prev) => ({ ...prev, password: e.target.value }))} />
        <Button type="submit" variant="contained">
          Создать
        </Button>
      </Box>

      <Typography variant="h6" gutterBottom sx={{ mt: 4 }}>
        Создать учебную группу
      </Typography>
      <Box component="form" onSubmit={createGroup} sx={{ display: "flex", gap: 1 }}>
        <TextField size="small" label="Название группы" required value={groupName} onChange={(e) => setGroupName(e.target.value)} />
        <Button type="submit" variant="contained">
          Создать
        </Button>
      </Box>

      {loaded && (
        <>
          <Typography variant="h6" sx={{ mt: 4 }}>
            Список преподавателей
          </Typography>
          <List>
            {teachers.map((teacher) => (
              <ListItem key={teacher.id} sx={{ borderBottom: "1px solid rgba(0,0,0,0.08)" }}>
                <ListItemText primary={teacher.fio} secondary={`${teacher.login} · ${teacher.status}`} />
              </ListItem>
            ))}
          </List>
        </>
      )}
    </Box>
  );
}
