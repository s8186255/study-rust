import { useEffect, useState } from "react";
import { Button } from "@astryxdesign/core/Button";
import { TextInput } from "@astryxdesign/core/TextInput";
import { Text } from "@astryxdesign/core/Text";
import { Banner } from "@astryxdesign/core/Banner";
import { api } from "../shared/api";
import type { Permission, Role } from "../shared/types";

export function RolesPage() {
  const [roles, setRoles] = useState<Role[]>([]);
  const [permissions, setPermissions] = useState<Permission[]>([]);
  const [error, setError] = useState("");
  const [form, setForm] = useState({ name: "", description: "", priority: "0", permission_ids: [] as number[] });

  async function load() {
    try {
      const [r, p] = await Promise.all([
        api<Role[]>("/api/admin/roles"),
        api<Permission[]>("/api/admin/permissions"),
      ]);
      setRoles(r);
      setPermissions(p);
    } catch (err) {
      setError(err instanceof Error ? err.message : "加载失败");
    }
  }

  useEffect(() => {
    void load();
  }, []);

  async function createRole(e: React.FormEvent) {
    e.preventDefault();
    try {
      await api("/api/admin/roles", {
        method: "POST",
        body: JSON.stringify({
          name: form.name,
          description: form.description || null,
          priority: Number(form.priority) || 0,
          permission_ids: form.permission_ids,
        }),
      });
      setForm({ name: "", description: "", priority: "0", permission_ids: [] });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "创建失败");
    }
  }

  function togglePerm(id: number) {
    setForm((f) => ({
      ...f,
      permission_ids: f.permission_ids.includes(id)
        ? f.permission_ids.filter((x) => x !== id)
        : [...f.permission_ids, id],
    }));
  }

  return (
    <div style={{ display: "grid", gap: 16 }}>
      <Text size="xl" weight="bold">
        角色管理
      </Text>
      {error ? <Banner status="error" title={error} /> : null}
      <form onSubmit={createRole} style={{ display: "grid", gap: 12 }}>
        <div style={{ display: "grid", gap: 12, gridTemplateColumns: "1fr 1fr 120px auto", alignItems: "end" }}>
          <TextInput label="名称" value={form.name} onChange={(v) => setForm({ ...form, name: v })} />
          <TextInput label="描述" value={form.description} onChange={(v) => setForm({ ...form, description: v })} />
          <TextInput label="优先级" value={form.priority} onChange={(v) => setForm({ ...form, priority: v })} />
          <Button label="新建角色" variant="primary" type="submit" />
        </div>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
          {permissions.map((p) => (
            <label key={p.id} style={{ display: "flex", gap: 4, alignItems: "center" }}>
              <input
                type="checkbox"
                checked={form.permission_ids.includes(p.id)}
                onChange={() => togglePerm(p.id)}
              />
              {p.name}
            </label>
          ))}
        </div>
      </form>
      <table style={{ width: "100%", borderCollapse: "collapse" }}>
        <thead>
          <tr>
            <th align="left">名称</th>
            <th align="left">优先级</th>
            <th align="left">权限</th>
            <th align="left">状态</th>
            <th align="left">操作</th>
          </tr>
        </thead>
        <tbody>
          {roles.map((r) => (
            <tr key={r.id}>
              <td>{r.name}</td>
              <td>{r.priority}</td>
              <td>{r.permission_names.join(", ") || "-"}</td>
              <td>{r.is_active ? "启用" : "停用"}</td>
              <td style={{ display: "flex", gap: 8 }}>
                <Button
                  label={r.is_active ? "停用" : "启用"}
                  size="sm"
                  variant="ghost"
                  onClick={() =>
                    void api(`/api/admin/roles/${r.id}/toggle-status`, { method: "POST" }).then(load)
                  }
                />
                <Button
                  label="删除"
                  size="sm"
                  variant="destructive"
                  onClick={() => void api(`/api/admin/roles/${r.id}`, { method: "DELETE" }).then(load)}
                />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
