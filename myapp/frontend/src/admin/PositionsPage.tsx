import { useEffect, useState } from "react";
import { Button } from "@astryxdesign/core/Button";
import { TextInput } from "@astryxdesign/core/TextInput";
import { Text } from "@astryxdesign/core/Text";
import { Banner } from "@astryxdesign/core/Banner";
import { api } from "../shared/api";
import type { Department, Position, Role } from "../shared/types";

export function PositionsPage() {
  const [items, setItems] = useState<Position[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [roles, setRoles] = useState<Role[]>([]);
  const [error, setError] = useState("");
  const [form, setForm] = useState({
    name: "",
    code: "",
    description: "",
    department_id: "",
    sort_order: "0",
    role_ids: [] as number[],
  });

  async function load() {
    try {
      const [p, d, r] = await Promise.all([
        api<Position[]>("/api/admin/positions"),
        api<Department[]>("/api/admin/departments"),
        api<Role[]>("/api/admin/roles"),
      ]);
      setItems(p);
      setDepartments(d);
      setRoles(r);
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
      await api("/api/admin/positions", {
        method: "POST",
        body: JSON.stringify({
          name: form.name,
          code: form.code || null,
          description: form.description || null,
          department_id: form.department_id ? Number(form.department_id) : null,
          sort_order: Number(form.sort_order) || 0,
          role_ids: form.role_ids,
        }),
      });
      setForm({ name: "", code: "", description: "", department_id: "", sort_order: "0", role_ids: [] });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "创建失败");
    }
  }

  return (
    <div style={{ display: "grid", gap: 16 }}>
      <Text size="xl" weight="bold">
        岗位管理
      </Text>
      {error ? <Banner status="error" title={error} /> : null}
      <form onSubmit={createItem} style={{ display: "grid", gap: 12 }}>
        <div style={{ display: "grid", gap: 12, gridTemplateColumns: "repeat(auto-fit,minmax(140px,1fr))", alignItems: "end" }}>
          <TextInput label="名称" value={form.name} onChange={(v) => setForm({ ...form, name: v })} />
          <TextInput label="编码" value={form.code} onChange={(v) => setForm({ ...form, code: v })} />
          <TextInput label="描述" value={form.description} onChange={(v) => setForm({ ...form, description: v })} />
          <label style={{ display: "grid", gap: 4 }}>
            <span>部门</span>
            <select
              value={form.department_id}
              onChange={(e) => setForm({ ...form, department_id: e.target.value })}
            >
              <option value="">无</option>
              {departments.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name}
                </option>
              ))}
            </select>
          </label>
          <Button label="新建岗位" variant="primary" type="submit" />
        </div>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
          {roles.map((r) => (
            <label key={r.id} style={{ display: "flex", gap: 4, alignItems: "center" }}>
              <input
                type="checkbox"
                checked={form.role_ids.includes(r.id)}
                onChange={() =>
                  setForm((f) => ({
                    ...f,
                    role_ids: f.role_ids.includes(r.id)
                      ? f.role_ids.filter((x) => x !== r.id)
                      : [...f.role_ids, r.id],
                  }))
                }
              />
              {r.name}
            </label>
          ))}
        </div>
      </form>
      <table style={{ width: "100%", borderCollapse: "collapse" }}>
        <thead>
          <tr>
            <th align="left">名称</th>
            <th align="left">角色</th>
            <th align="left">状态</th>
            <th align="left">操作</th>
          </tr>
        </thead>
        <tbody>
          {items.map((p) => (
            <tr key={p.id}>
              <td>{p.name}</td>
              <td>{p.role_names.join(", ") || "-"}</td>
              <td>{p.is_active ? "启用" : "停用"}</td>
              <td style={{ display: "flex", gap: 8 }}>
                <Button
                  label={p.is_active ? "停用" : "启用"}
                  size="sm"
                  variant="ghost"
                  onClick={() =>
                    void api(`/api/admin/positions/${p.id}/toggle-status`, { method: "POST" }).then(load)
                  }
                />
                <Button
                  label="删除"
                  size="sm"
                  variant="destructive"
                  onClick={() =>
                    void api(`/api/admin/positions/${p.id}`, { method: "DELETE" }).then(load)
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
