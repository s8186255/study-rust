import { useEffect, useState } from "react";
import { Button } from "@astryxdesign/core/Button";
import { TextInput } from "@astryxdesign/core/TextInput";
import { Text } from "@astryxdesign/core/Text";
import { Banner } from "@astryxdesign/core/Banner";
import { api } from "../shared/api";
import type { Department } from "../shared/types";

export function DepartmentsPage() {
  const [items, setItems] = useState<Department[]>([]);
  const [error, setError] = useState("");
  const [form, setForm] = useState({ name: "", code: "", description: "", parent_id: "", sort_order: "0" });

  async function load() {
    try {
      setItems(await api<Department[]>("/api/admin/departments"));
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
      await api("/api/admin/departments", {
        method: "POST",
        body: JSON.stringify({
          name: form.name,
          code: form.code || null,
          description: form.description || null,
          parent_id: form.parent_id ? Number(form.parent_id) : null,
          sort_order: Number(form.sort_order) || 0,
        }),
      });
      setForm({ name: "", code: "", description: "", parent_id: "", sort_order: "0" });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "创建失败");
    }
  }

  return (
    <div style={{ display: "grid", gap: 16 }}>
      <Text size="xl" weight="bold">
        部门管理
      </Text>
      {error ? <Banner status="error" title={error} /> : null}
      <form
        onSubmit={createItem}
        style={{ display: "grid", gap: 12, gridTemplateColumns: "repeat(auto-fit,minmax(140px,1fr))", alignItems: "end" }}
      >
        <TextInput label="名称" value={form.name} onChange={(v) => setForm({ ...form, name: v })} />
        <TextInput label="编码" value={form.code} onChange={(v) => setForm({ ...form, code: v })} />
        <TextInput label="描述" value={form.description} onChange={(v) => setForm({ ...form, description: v })} />
        <label style={{ display: "grid", gap: 4 }}>
          <span>上级</span>
          <select value={form.parent_id} onChange={(e) => setForm({ ...form, parent_id: e.target.value })}>
            <option value="">无</option>
            {items.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name}
              </option>
            ))}
          </select>
        </label>
        <TextInput label="排序" value={form.sort_order} onChange={(v) => setForm({ ...form, sort_order: v })} />
        <Button label="新建部门" variant="primary" type="submit" />
      </form>
      <table style={{ width: "100%", borderCollapse: "collapse" }}>
        <thead>
          <tr>
            <th align="left">名称</th>
            <th align="left">编码</th>
            <th align="left">状态</th>
            <th align="left">操作</th>
          </tr>
        </thead>
        <tbody>
          {items.map((d) => (
            <tr key={d.id}>
              <td>{d.name}</td>
              <td>{d.code || "-"}</td>
              <td>{d.is_active ? "启用" : "停用"}</td>
              <td style={{ display: "flex", gap: 8 }}>
                <Button
                  label={d.is_active ? "停用" : "启用"}
                  size="sm"
                  variant="ghost"
                  onClick={() =>
                    void api(`/api/admin/departments/${d.id}/toggle-status`, { method: "POST" }).then(load)
                  }
                />
                <Button
                  label="删除"
                  size="sm"
                  variant="destructive"
                  onClick={() =>
                    void api(`/api/admin/departments/${d.id}`, { method: "DELETE" }).then(load)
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
