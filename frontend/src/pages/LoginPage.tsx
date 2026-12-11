import { Alert, Box, Button, TextField, Typography } from "@mui/material";
import { useState } from "react";
import { Link as RouterLink, useNavigate } from "react-router-dom";

import { useLogin } from "../api/hooks";
import { ApiError, saveTokens } from "../api/client";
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
      saveTokens(tokens);
      // AuthContext reads localStorage once at mount — простая перезагрузка роутов
      saveAuth(tokens);
      const home =
        tokens.role === "teacher" ? "/teacher" : tokens.role === "admin" ? "/admin" : tokens.role === "moderator" ? "/moderator" : "/";
      navigate(home);
    } catch (exc) {
      setError(exc instanceof ApiError ? exc.detail : "Не удалось войти");
    }
  };

  return (
    <Box sx={{ maxWidth: 420, mx: "auto", mt: 6 }}>
      <Typography variant="h5" gutterBottom>
        Вход в личный кабинет
      </Typography>
      {error && (
        <Alert severity="error" sx={{ mb: 2 }}>
          {error}
        </Alert>
      )}
      <Box component="form" onSubmit={submit}>
        <TextField
          label="Логин"
          fullWidth
          margin="normal"
          value={login}
          onChange={(e) => setLogin(e.target.value)}
          required
        />
        <TextField
          label="Пароль"
          type="password"
          fullWidth
          margin="normal"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          required
        />
        <Button type="submit" variant="contained" fullWidth size="large" sx={{ mt: 2 }}>
          Войти
        </Button>
        <Typography sx={{ mt: 2 }}>
          Нет аккаунта? <RouterLink to="/register">Регистрация студента</RouterLink>
        </Typography>
      </Box>
    </Box>
  );
}

export type { Role };
