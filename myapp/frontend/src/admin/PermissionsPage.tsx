import { useEffect, useState } from "react";
import { Button } from "@astryxdesign/core/Button";
import { TextInput } from "@astryxdesign/core/TextInput";
import { Text } from "@astryxdesign/core/Text";
import { Banner } from "@astryxdesign/core/Banner";
import { api } from "../shared/api";
import type { Permission } from "../shared/types";

export function PermissionsPage() {
  const [items, setItems] = useState<Permission[]>([]);
  const [error, setError] = useState("");
  const [form, setForm] = useState({ name: "", code: "", description: "", module: "" });

  async function load() {
    try {
      setItems(await api<Permission[]>("/api/admin/permissions"));
    } catch (err) {
      setError(err instanceof Error ? err.message : "加载失败");
    }
  }

  useEffect(() => {
    void load();
  }, []);

  async function createItem(e: React.FormEvent) {
    e.preventDefault();
    try {
      await api("/api/admin/permissions", {
        method: "POST",
        body: JSON.stringify({
          name: form.name,
          code: form.code,
          description: form.description || null,
          module: form.module || null,
        }),
      });
      setForm({ name: "", code: "", description: "", module: "" });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "创建失败");
    }
  }

  return (
    <div style={{ display: "grid", gap: 16 }}>
      <Text size="xl" weight="bold">
        权限管理
      </Text>
      {error ? <Banner status="error" title={error} /> : null}
      <form
        onSubmit={createItem}
        style={{ display: "grid", gap: 12, gridTemplateColumns: "repeat(auto-fit,minmax(140px,1fr))", alignItems: "end" }}
      >
        <TextInput label="名称" value={form.name} onChange={(v) => setForm({ ...form, name: v })} />
        <TextInput label="编码" value={form.code} onChange={(v) => setForm({ ...form, code: v })} />
        <TextInput label="模块" value={form.module} onChange={(v) => setForm({ ...form, module: v })} />
        <TextInput label="描述" value={form.description} onChange={(v) => setForm({ ...form, description: v })} />
        <Button label="新建权限" variant="primary" type="submit" />
      </form>
      <table style={{ width: "100%", borderCollapse: "collapse" }}>
        <thead>
          <tr>
            <th align="left">名称</th>
            <th align="left">编码</th>
            <th align="left">模块</th>
            <th align="left">状态</th>
            <th align="left">操作</th>
          </tr>
        </thead>
        <tbody>
          {items.map((p) => (
            <tr key={p.id}>
              <td>{p.name}</td>
              <td>{p.code}</td>
              <td>{p.module || "-"}</td>
              <td>{p.is_active ? "启用" : "停用"}</td>
              <td style={{ display: "flex", gap: 8 }}>
                <Button
                  label={p.is_active ? "停用" : "启用"}
                  size="sm"
                  variant="ghost"
                  onClick={() =>
                    void api(`/api/admin/permissions/${p.id}/toggle-status`, { method: "POST" }).then(load)
                  }
                />
                <Button
                  label="删除"
                  size="sm"
                  variant="destructive"
                  onClick={() =>
                    void api(`/api/admin/permissions/${p.id}`, { method: "DELETE" }).then(load)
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
