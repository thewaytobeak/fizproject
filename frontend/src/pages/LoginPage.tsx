import { Alert, Box, Button, TextField, Typography } from "@mui/material";
import { useState } from "react";
import { Link as RouterLink, useNavigate } from "react-router-dom";

import "../styles/auth.css";
import { useLogin } from "../api/hooks";
import { ApiError } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import type { Role } from "../types";

export default function LoginPage() {
  const [login, setLogin] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const loginMutation = useLogin();
  const navigate = useNavigate();
  const { login: saveAuth } = useAuth();

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError(null);
    try {
      const tokens = await loginMutation.mutateAsync({ login, password });
      saveAuth(tokens);
      const home =
        tokens.role === "teacher" ? "/teacher" : tokens.role === "admin" ? "/admin" : tokens.role === "moderator" ? "/moderator" : "/";
      navigate(home);
    } catch (exc) {
      setError(exc instanceof ApiError ? exc.detail : "Не удалось войти");
    }
  };

  return (
    <Box className="auth-page">
      <Box className="auth-card" component="form" onSubmit={submit}>
        <Typography className="auth-logo" variant="h4">
          УрФУ
        </Typography>
        <Typography variant="h6" textAlign="center">
          Вход в личный кабинет
        </Typography>
        {error && <Alert severity="error">{error}</Alert>}
        <TextField
          className="auth-field"
          label="Логин"
          fullWidth
          value={login}
          onChange={(e) => setLogin(e.target.value)}
          required
        />
        <TextField
          className="auth-field"
          label="Пароль"
          type="password"
          fullWidth
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          required
        />
        <Button type="submit" variant="contained" size="large" sx={{ height: 56, borderRadius: 2, fontSize: 17 }}>
          Войти
        </Button>
        <Typography textAlign="center">
          Нет аккаунта? <RouterLink to="/register">Регистрация студента</RouterLink>
        </Typography>
      </Box>
    </Box>
  );
}

export type { Role };
