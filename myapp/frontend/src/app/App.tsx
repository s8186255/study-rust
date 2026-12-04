import { Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./AuthContext";
import { AppLayout } from "./AppLayout";
import { LoginPage } from "../auth/LoginPage";
import { RegisterPage } from "../auth/RegisterPage";
import { DashboardPage } from "./DashboardPage";
import { UsersPage } from "../admin/UsersPage";
import { RolesPage } from "../admin/RolesPage";
import { DepartmentsPage } from "../admin/DepartmentsPage";
import { PositionsPage } from "../admin/PositionsPage";
import { PermissionsPage } from "../admin/PermissionsPage";
import { BookListPage } from "../book/BookListPage";
import { BookDetailPage } from "../book/BookDetailPage";
import { BookFormPage } from "../book/BookFormPage";

function PrivateRoute({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) return <div style={{ padding: 24 }}>Loading…</div>;
  if (!user) return <Navigate to="/login" replace />;
  return <>{children}</>;
}

function AdminRoute({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) return <div style={{ padding: 24 }}>Loading…</div>;
  if (!user) return <Navigate to="/login" replace />;
  if (!user.is_superuser) return <Navigate to="/dashboard" replace />;
  return <>{children}</>;
}

export function App() {
  return (
    <AuthProvider>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route
          path="/"
          element={
            <PrivateRoute>
              <AppLayout />
            </PrivateRoute>
          }
        >
          <Route index element={<Navigate to="/dashboard" replace />} />
          <Route path="dashboard" element={<DashboardPage />} />
          <Route
            path="admin/users"
            element={
              <AdminRoute>
                <UsersPage />
              </AdminRoute>
            }
          />
          <Route
            path="admin/roles"
            element={
              <AdminRoute>
                <RolesPage />
              </AdminRoute>
            }
          />
          <Route
            path="admin/departments"
            element={
              <AdminRoute>
                <DepartmentsPage />
              </AdminRoute>
            }
          />
          <Route
            path="admin/positions"
            element={
              <AdminRoute>
                <PositionsPage />
              </AdminRoute>
            }
          />
          <Route
            path="admin/permissions"
            element={
              <AdminRoute>
                <PermissionsPage />
              </AdminRoute>
            }
          />
          <Route path="book" element={<BookListPage />} />
          <Route path="book/new" element={<BookFormPage />} />
          <Route path="book/:id" element={<BookDetailPage />} />
          <Route path="book/:id/edit" element={<BookFormPage />} />
        </Route>
        <Route path="*" element={<Navigate to="/dashboard" replace />} />
      </Routes>
    </AuthProvider>
  );
}
