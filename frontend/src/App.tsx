import { AppBar, Avatar, Box, Button, Container, Toolbar, Typography } from "@mui/material";
import { Navigate, Route, Routes, useNavigate } from "react-router-dom";

import { useAuth } from "./auth/AuthContext";
import AdminPage from "./pages/AdminPage";
import LoginPage from "./pages/LoginPage";
import ModeratorPage from "./pages/ModeratorPage";
import RegisterPage from "./pages/RegisterPage";
import StudentLabsPage from "./pages/StudentLabsPage";
import StudentReportPage from "./pages/StudentReportPage";
import TeacherCabinetPage from "./pages/TeacherCabinetPage";
import TeacherReportPage from "./pages/TeacherReportPage";

function homeForRole(role: string | null): string {
  switch (role) {
    case "teacher":
      return "/teacher";
    case "admin":
      return "/admin";
    case "moderator":
      return "/moderator";
    default:
      return "/";
  }
}

export default function App() {
  const { role, logout } = useAuth();
  const navigate = useNavigate();
  return (
    <Box>
      <AppBar position="static" color="primary">
        <Toolbar>
          <Typography variant="h6" sx={{ flexGrow: 1, cursor: "pointer" }} onClick={() => navigate(homeForRole(role))}>
            Портал лабораторных работ — кафедра физики УрФУ
          </Typography>
          {role === null && (
            <Button color="inherit" onClick={() => navigate("/login")}>
              Вход
            </Button>
          )}
          {role !== null && (
            <>
              <Avatar sx={{ width: 32, height: 32, mr: 2, bgcolor: "secondary.main", fontSize: 14 }}>
                {role.slice(0, 2).toUpperCase()}
              </Avatar>
              <Button
                color="inherit"
                onClick={() => {
                  logout();
                  navigate("/login");
                }}
              >
                Выйти
              </Button>
            </>
          )}
        </Toolbar>
      </AppBar>
      <Container maxWidth="lg" sx={{ mt: 4, pb: 6 }}>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route
            path="/"
            element={
              role === "student" ? <StudentLabsPage /> : role ? <Navigate to={homeForRole(role)} replace /> : <Navigate to="/login" replace />
            }
          />
          <Route
            path="/labs/:labId"
            element={role === "student" ? <StudentReportPage /> : <Navigate to="/login" replace />}
          />
          <Route
            path="/teacher"
            element={role === "teacher" ? <TeacherCabinetPage /> : <Navigate to="/login" replace />}
          />
          <Route
            path="/teacher/reports/:reportId"
            element={role === "teacher" ? <TeacherReportPage /> : <Navigate to="/login" replace />}
          />
          <Route
            path="/moderator"
            element={role === "moderator" || role === "admin" ? <ModeratorPage /> : <Navigate to="/login" replace />}
          />
          <Route path="/admin" element={role === "admin" ? <AdminPage /> : <Navigate to="/login" replace />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Container>
    </Box>
  );
}
