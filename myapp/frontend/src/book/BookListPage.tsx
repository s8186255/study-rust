import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Button } from "@astryxdesign/core/Button";
import { Text } from "@astryxdesign/core/Text";
import { Banner } from "@astryxdesign/core/Banner";
import { api } from "../shared/api";
import type { Book } from "../shared/types";

export function BookListPage() {
  const [books, setBooks] = useState<Book[]>([]);
  const [error, setError] = useState("");
  const navigate = useNavigate();

  async function load() {
    try {
      setBooks(await api<Book[]>("/api/book"));
    } catch (err) {
      setError(err instanceof Error ? err.message : "加载失败");
    }
  }

  useEffect(() => {
    void load();
  }, []);

  return (
    <div style={{ display: "grid", gap: 16 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <Text size="xl" weight="bold">
          书籍
        </Text>
        <Button label="新建书籍" variant="primary" onClick={() => navigate("/book/new")} />
      </div>
      {error ? <Banner status="error" title={error} /> : null}
      <table style={{ width: "100%", borderCollapse: "collapse" }}>
        <thead>
          <tr>
            <th align="left">标题</th>
            <th align="left">作者</th>
            <th align="left">章节</th>
            <th align="left">操作</th>
          </tr>
        </thead>
        <tbody>
          {books.map((b) => (
            <tr key={b.id}>
              <td>
                <Button label={b.title} variant="ghost" onClick={() => navigate(`/book/${b.id}`)} />
              </td>
              <td>{b.author || "-"}</td>
              <td>{b.chapter_count ?? 0}</td>
              <td style={{ display: "flex", gap: 8 }}>
                <Button label="编辑" size="sm" variant="ghost" onClick={() => navigate(`/book/${b.id}/edit`)} />
                <Button
                  label="删除"
                  size="sm"
                  variant="destructive"
                  onClick={() => void api(`/api/book/${b.id}`, { method: "DELETE" }).then(load)}
                />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
