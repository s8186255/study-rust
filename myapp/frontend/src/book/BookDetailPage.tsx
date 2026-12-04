import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { Button } from "@astryxdesign/core/Button";
import { TextInput } from "@astryxdesign/core/TextInput";
import { TextArea } from "@astryxdesign/core/TextArea";
import { Text } from "@astryxdesign/core/Text";
import { Banner } from "@astryxdesign/core/Banner";
import { api } from "../shared/api";
import type { BookDetail } from "../shared/types";

export function BookDetailPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [book, setBook] = useState<BookDetail | null>(null);
  const [error, setError] = useState("");
  const [chapter, setChapter] = useState({ title: "", content: "", sort_order: "0" });

  async function load() {
    if (!id) return;
    try {
      setBook(await api<BookDetail>(`/api/book/${id}`));
    } catch (err) {
      setError(err instanceof Error ? err.message : "加载失败");
    }
  }

  useEffect(() => {
    void load();
  }, [id]);

  async function addChapter(e: React.FormEvent) {
    e.preventDefault();
    try {
      await api(`/api/book/${id}/chapters`, {
        method: "POST",
        body: JSON.stringify({
          title: chapter.title,
          content: chapter.content || null,
          sort_order: Number(chapter.sort_order) || 0,
        }),
      });
      setChapter({ title: "", content: "", sort_order: "0" });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "创建章节失败");
    }
  }

  if (!book && !error) return <div>Loading…</div>;

  return (
    <div style={{ display: "grid", gap: 16 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <Text size="xl" weight="bold">
          {book?.title}
        </Text>
        <div style={{ display: "flex", gap: 8 }}>
          <Button label="编辑" variant="secondary" onClick={() => navigate(`/book/${id}/edit`)} />
          <Button label="返回" variant="ghost" onClick={() => navigate("/book")} />
        </div>
      </div>
      {error ? <Banner status="error" title={error} /> : null}
      <Text color="secondary">作者：{book?.author || "-"}</Text>
      <Text>{book?.description || "暂无简介"}</Text>

      <Text size="lg" weight="semibold">
        章节
      </Text>
      <form onSubmit={addChapter} style={{ display: "grid", gap: 12, maxWidth: 640 }}>
        <TextInput label="章节标题" value={chapter.title} onChange={(v) => setChapter({ ...chapter, title: v })} />
        <TextArea label="内容" value={chapter.content} onChange={(v) => setChapter({ ...chapter, content: v })} />
        <Button label="添加章节" variant="primary" type="submit" />
      </form>
      <table style={{ width: "100%", borderCollapse: "collapse" }}>
        <thead>
          <tr>
            <th align="left">标题</th>
            <th align="left">字数</th>
            <th align="left">操作</th>
          </tr>
        </thead>
        <tbody>
          {(book?.chapters || []).map((c) => (
            <tr key={c.id}>
              <td>{c.title}</td>
              <td>{c.word_count}</td>
              <td>
                <Button
                  label="删除"
                  size="sm"
                  variant="destructive"
                  onClick={() =>
                    void api(`/api/book/${id}/chapters/${c.id}`, { method: "DELETE" }).then(load)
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
