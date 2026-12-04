import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { Button } from "@astryxdesign/core/Button";
import { TextInput } from "@astryxdesign/core/TextInput";
import { TextArea } from "@astryxdesign/core/TextArea";
import { Text } from "@astryxdesign/core/Text";
import { Banner } from "@astryxdesign/core/Banner";
import { api } from "../shared/api";
import type { BookDetail } from "../shared/types";

export function BookFormPage() {
  const { id } = useParams();
  const isEdit = Boolean(id);
  const navigate = useNavigate();
  const [error, setError] = useState("");
  const [form, setForm] = useState({
    title: "",
    author: "",
    description: "",
    cover_url: "",
    sort_order: "0",
    is_published: false,
  });

  useEffect(() => {
    if (!id) return;
    void api<BookDetail>(`/api/book/${id}`)
      .then((b) =>
        setForm({
          title: b.title,
          author: b.author || "",
          description: b.description || "",
          cover_url: b.cover_url || "",
          sort_order: String(b.sort_order ?? 0),
          is_published: b.is_published,
        }),
      )
      .catch((err) => setError(err instanceof Error ? err.message : "加载失败"));
  }, [id]);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    const body = {
      title: form.title,
      author: form.author || null,
      description: form.description || null,
      cover_url: form.cover_url || null,
      sort_order: Number(form.sort_order) || 0,
      is_published: form.is_published,
    };
    try {
      if (isEdit) {
        await api(`/api/book/${id}`, { method: "PUT", body: JSON.stringify(body) });
        navigate(`/book/${id}`);
      } else {
        const created = await api<{ id: number }>("/api/book", {
          method: "POST",
          body: JSON.stringify(body),
        });
        navigate(`/book/${created.id}`);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "保存失败");
    }
  }

  return (
    <div style={{ display: "grid", gap: 16, maxWidth: 640 }}>
      <Text size="xl" weight="bold">
        {isEdit ? "编辑书籍" : "新建书籍"}
      </Text>
      {error ? <Banner status="error" title={error} /> : null}
      <form onSubmit={onSubmit} style={{ display: "grid", gap: 12 }}>
        <TextInput label="标题" value={form.title} onChange={(v) => setForm({ ...form, title: v })} isRequired />
        <TextInput label="作者" value={form.author} onChange={(v) => setForm({ ...form, author: v })} />
        <TextArea label="简介" value={form.description} onChange={(v) => setForm({ ...form, description: v })} />
        <TextInput label="封面 URL" value={form.cover_url} onChange={(v) => setForm({ ...form, cover_url: v })} />
        <TextInput label="排序" value={form.sort_order} onChange={(v) => setForm({ ...form, sort_order: v })} />
        <label style={{ display: "flex", gap: 8, alignItems: "center" }}>
          <input
            type="checkbox"
            checked={form.is_published}
            onChange={(e) => setForm({ ...form, is_published: e.target.checked })}
          />
          已发布
        </label>
        <div style={{ display: "flex", gap: 8 }}>
          <Button label="保存" variant="primary" type="submit" />
          <Button label="取消" variant="ghost" onClick={() => navigate("/book")} />
        </div>
      </form>
    </div>
  );
}
