import { Text } from "@astryxdesign/core/Text";
import { Card } from "@astryxdesign/core/Card";
import { useAuth } from "./AuthContext";

export function DashboardPage() {
  const { user } = useAuth();
  return (
    <div style={{ display: "grid", gap: 16, maxWidth: 720 }}>
      <Text size="xl" weight="bold">
        Dashboard
      </Text>
      <Card>
        <div style={{ padding: 16, display: "grid", gap: 8 }}>
          <Text>欢迎，{user?.username}</Text>
          <Text color="secondary">邮箱：{user?.email}</Text>
          <Text color="secondary">
            角色：{user?.is_superuser ? "超级管理员" : "普通用户"}
          </Text>
        </div>
      </Card>
    </div>
  );
}
