import { useEffect, useState } from "react";
import { Button } from "@astryxdesign/core/Button";
import { TextInput } from "@astryxdesign/core/TextInput";
import { Text } from "@astryxdesign/core/Text";
import { Banner } from "@astryxdesign/core/Banner";
import { api } from "../shared/api";
import type { Position, User } from "../shared/types";

export function UsersPage() {
  const [users, setUsers] = useState<User[]>([]);
  const [positions, setPositions] = useState<Position[]>([]);
  const [error, setError] = useState("");
  const [form, setForm] = useState({
    username: "",
    email: "",
    password: "",
    position_id: "",
    is_superuser: false,
  });

  async function load() {
    setError("");
    try {
      const [u, p] = await Promise.all([
        api<User[]>("/api/admin/users"),
        api<Position[]>("/api/admin/positions"),
      ]);
      setUsers(u);
      setPositions(p);
    } catch (err) {
      setError(err instanceof Error ? err.message : "加载失败");
    }
  }

  useEffect(() => {
    void load();
  }, []);

  async function createUser(e: React.FormEvent) {
    e.preventDefault();
    try {
      await api("/api/admin/users", {
        method: "POST",
        body: JSON.stringify({
          username: form.username,
          email: form.email,
          password: form.password,
          position_id: form.position_id ? Number(form.position_id) : null,
          is_superuser: form.is_superuser,
        }),
      });
      setForm({ username: "", email: "", password: "", position_id: "", is_superuser: false });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "创建失败");
    }
  }

  return (
    <div style={{ display: "grid", gap: 16 }}>
      <Text size="xl" weight="bold">
        用户管理
      </Text>
      {error ? <Banner status="error" title={error} /> : null}
      <form
        onSubmit={createUser}
        style={{ display: "grid", gap: 12, gridTemplateColumns: "repeat(auto-fit,minmax(160px,1fr))", alignItems: "end" }}
      >
        <TextInput label="用户名" value={form.username} onChange={(v) => setForm({ ...form, username: v })} />
        <TextInput label="邮箱" value={form.email} onChange={(v) => setForm({ ...form, email: v })} />
        <TextInput label="密码" type="password" value={form.password} onChange={(v) => setForm({ ...form, password: v })} />
        <label style={{ display: "grid", gap: 4 }}>
          <span>岗位</span>
          <select
            value={form.position_id}
            onChange={(e) => setForm({ ...form, position_id: e.target.value })}
          >
            <option value="">无</option>
            {positions.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
        </label>
        <label style={{ display: "flex", gap: 8, alignItems: "center" }}>
          <input
            type="checkbox"
            checked={form.is_superuser}
            onChange={(e) => setForm({ ...form, is_superuser: e.target.checked })}
          />
          超管
        </label>
        <Button label="新建用户" variant="primary" type="submit" />
      </form>
      <table style={{ width: "100%", borderCollapse: "collapse" }}>
        <thead>
          <tr>
            <th align="left">ID</th>
            <th align="left">用户名</th>
            <th align="left">邮箱</th>
            <th align="left">岗位</th>
            <th align="left">状态</th>
            <th align="left">操作</th>
          </tr>
        </thead>
        <tbody>
          {users.map((u) => (
            <tr key={u.id}>
              <td>{u.id}</td>
              <td>
                {u.username}
                {u.is_superuser ? " ★" : ""}
              </td>
              <td>{u.email}</td>
              <td>{u.position_name || "-"}</td>
              <td>{u.is_active ? "启用" : "停用"}</td>
              <td style={{ display: "flex", gap: 8 }}>
                <Button
                  label={u.is_active ? "停用" : "启用"}
                  size="sm"
                  variant="ghost"
                  onClick={() =>
                    void api(`/api/admin/users/${u.id}/toggle-status`, { method: "POST" }).then(load)
                  }
                />
                <Button
                  label="删除"
                  size="sm"
                  variant="destructive"
                  onClick={() =>
                    void api(`/api/admin/users/${u.id}`, { method: "DELETE" }).then(load)
                  }
                />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
