import { Alert, Box, Button, Checkbox, FormControlLabel, TextField, Typography } from "@mui/material";
import { useState } from "react";
import { useNavigate } from "react-router-dom";

import "../styles/auth.css";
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
      <Box className="auth-page">
        <Box className="auth-card">
          <Typography className="auth-logo" variant="h4">
            УрФУ
          </Typography>
          <Alert severity="success">{message}</Alert>
          <Button onClick={() => navigate("/login")}>К странице входа</Button>
        </Box>
      </Box>
    );
  }

  return (
    <Box className="auth-page">
      <Box className="auth-card" component="form" onSubmit={submit}>
        <Typography className="auth-logo" variant="h4">
          УрФУ
        </Typography>
        <Typography variant="h6" textAlign="center">
          Регистрация студента
        </Typography>
        {error && <Alert severity="error">{error}</Alert>}
        <Box sx={{ display: "flex", gap: 2 }}>
          <TextField
            className="auth-field"
            label="Фамилия"
            required
            fullWidth
            value={form.last_name}
            onChange={(e) => set("last_name", e.target.value)}
          />
          <TextField
            className="auth-field"
            label="Имя"
            required
            fullWidth
            value={form.first_name}
            onChange={(e) => set("first_name", e.target.value)}
          />
          <TextField
            className="auth-field"
            label="Отчество"
            fullWidth
            value={form.middle_name}
            onChange={(e) => set("middle_name", e.target.value)}
          />
        </Box>
        <TextField
          className="auth-field"
          label="Логин"
          required
          fullWidth
          value={form.login}
          onChange={(e) => set("login", e.target.value)}
        />
        <TextField
          className="auth-field"
          label="Пароль"
          type="password"
          required
          fullWidth
          value={form.password}
          onChange={(e) => set("password", e.target.value)}
        />
        <TextField
          className="auth-field"
          label="Учебная группа"
          required
          fullWidth
          value={form.group_name}
          onChange={(e) => set("group_name", e.target.value)}
        />
        <TextField
          className="auth-field"
          label="Преподаватель"
          select
          SelectProps={{ native: true }}
          required
          fullWidth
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
        <Button type="submit" variant="contained" size="large" sx={{ height: 56, borderRadius: 2, fontSize: 17 }}>
          Зарегистрироваться
        </Button>
      </Box>
    </Box>
  );
}
