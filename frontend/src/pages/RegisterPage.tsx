import { Alert, Box, Button, Checkbox, FormControlLabel, TextField, Typography } from "@mui/material";
import { useState } from "react";
import { useNavigate } from "react-router-dom";

import { ApiError } from "../api/client";
import { useRegister, useTeachers } from "../api/hooks";
import { MSG } from "../messages";

export default function RegisterPage() {
  const [form, setForm] = useState({
    last_name: "",
    first_name: "",
    middle_name: "",
    login: "",
    password: "",
    group_name: "",
    teacher_id: "",
    consent_pd: false,
  });
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const register = useRegister();
  const teachers = useTeachers(true);
  const navigate = useNavigate();

  const set = (key: keyof typeof form, value: string | number | boolean) =>
    setForm((prev) => ({ ...prev, [key]: value }));

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError(null);
    try {
      await register.mutateAsync({
        login: form.login,
        password: form.password,
        last_name: form.last_name,
        first_name: form.first_name,
        middle_name: form.middle_name || undefined,
        group_name: form.group_name,
        teacher_id: Number(form.teacher_id),
        consent_pd: form.consent_pd,
      });
      setMessage(MSG.PENDING_MODERATION);
    } catch (exc) {
      setError(exc instanceof ApiError ? exc.detail : "Не удалось зарегистрироваться");
    }
  };

  if (message) {
    return (
      <Box sx={{ maxWidth: 480, mx: "auto", mt: 6 }}>
        <Alert severity="success">{message}</Alert>
        <Button sx={{ mt: 2 }} onClick={() => navigate("/login")}>
          К странице входа
        </Button>
      </Box>
    );
  }

  return (
    <Box sx={{ maxWidth: 520, mx: "auto", mt: 4 }}>
      <Typography variant="h5" gutterBottom>
        Регистрация студента
      </Typography>
      {error && (
        <Alert severity="error" sx={{ mb: 2 }}>
          {error}
        </Alert>
      )}
      <Box component="form" onSubmit={submit}>
        <Box sx={{ display: "flex", gap: 2 }}>
          <TextField
            label="Фамилия"
            required
            fullWidth
            value={form.last_name}
            onChange={(e) => set("last_name", e.target.value)}
          />
          <TextField
            label="Имя"
            required
            fullWidth
            value={form.first_name}
            onChange={(e) => set("first_name", e.target.value)}
          />
          <TextField
            label="Отчество"
            fullWidth
            value={form.middle_name}
            onChange={(e) => set("middle_name", e.target.value)}
          />
        </Box>
        <TextField
          label="Логин"
          required
          fullWidth
          margin="normal"
          value={form.login}
          onChange={(e) => set("login", e.target.value)}
        />
        <TextField
          label="Пароль"
          type="password"
          required
          fullWidth
          margin="normal"
          value={form.password}
          onChange={(e) => set("password", e.target.value)}
        />
        <TextField
          label="Учебная группа"
          required
          fullWidth
          margin="normal"
          value={form.group_name}
          onChange={(e) => set("group_name", e.target.value)}
        />
        <TextField
          label="Преподаватель"
          select
          SelectProps={{ native: true }}
          required
          fullWidth
          margin="normal"
          value={form.teacher_id}
          onChange={(e) => set("teacher_id", e.target.value)}
        >
          <option value="" />
          {(teachers.data ?? []).map((teacher) => (
            <option key={teacher.id} value={teacher.id}>
              {teacher.fio}
            </option>
          ))}
        </TextField>
        <FormControlLabel
          control={<Checkbox checked={form.consent_pd} onChange={(e) => set("consent_pd", e.target.checked)} />}
          label="Согласие на обработку персональных данных"
        />
        <Button type="submit" variant="contained" fullWidth sx={{ mt: 2 }}>
          Зарегистрироваться
        </Button>
      </Box>
    </Box>
  );
}
