import { Outlet, useLocation, useNavigate } from "react-router-dom";
import { AppShell } from "@astryxdesign/core/AppShell";
import { TopNav, TopNavHeading } from "@astryxdesign/core/TopNav";
import { Button } from "@astryxdesign/core/Button";
import {
  SideNav,
  SideNavHeading,
  SideNavItem,
  SideNavSection,
} from "@astryxdesign/core/SideNav";
import { useAuth } from "./AuthContext";

export function AppLayout() {
  const { user, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const path = location.pathname;

  return (
    <AppShell
      height="fill"
      contentPadding={4}
      topNav={
        <TopNav
          heading={<TopNavHeading heading="myapp" />}
          endContent={
            <div style={{ display: "flex", gap: 12, alignItems: "center" }}>
              <span>{user?.username}</span>
              <Button label="退出" variant="ghost" size="sm" onClick={() => void logout()} />
            </div>
          }
        />
      }
      sideNav={
        <SideNav
          collapsible
          header={<SideNavHeading heading="导航" />}
        >
          <SideNavSection title="应用">
            <SideNavItem
              label="Dashboard"
              icon="home"
              isSelected={path.startsWith("/dashboard")}
              onClick={() => navigate("/dashboard")}
            />
            <SideNavItem
              label="书籍"
              icon="book"
              isSelected={path.startsWith("/book")}
              onClick={() => navigate("/book")}
            />
          </SideNavSection>
          {user?.is_superuser ? (
            <SideNavSection title="管理">
              <SideNavItem
                label="用户"
                icon="person"
                isSelected={path.startsWith("/admin/users")}
                onClick={() => navigate("/admin/users")}
              />
              <SideNavItem
                label="角色"
                icon="group"
                isSelected={path.startsWith("/admin/roles")}
                onClick={() => navigate("/admin/roles")}
              />
              <SideNavItem
                label="部门"
                icon="folder"
                isSelected={path.startsWith("/admin/departments")}
                onClick={() => navigate("/admin/departments")}
              />
              <SideNavItem
                label="岗位"
                icon="briefcase"
                isSelected={path.startsWith("/admin/positions")}
                onClick={() => navigate("/admin/positions")}
              />
              <SideNavItem
                label="权限"
                icon="lock"
                isSelected={path.startsWith("/admin/permissions")}
                onClick={() => navigate("/admin/permissions")}
              />
            </SideNavSection>
          ) : null}
        </SideNav>
      }
    >
      <Outlet />
    </AppShell>
  );
}
