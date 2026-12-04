import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Button } from "@astryxdesign/core/Button";
import { TextInput } from "@astryxdesign/core/TextInput";
import { Text } from "@astryxdesign/core/Text";
import { Banner } from "@astryxdesign/core/Banner";
import { Card } from "@astryxdesign/core/Card";
import { api } from "../shared/api";

export function RegisterPage() {
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const navigate = useNavigate();

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      await api("/api/auth/register", {
        method: "POST",
        body: JSON.stringify({ username, email, password }),
      });
      navigate("/login");
    } catch (err) {
      setError(err instanceof Error ? err.message : "注册失败");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div
      style={{
        minHeight: "100dvh",
        display: "grid",
        placeItems: "center",
        padding: 24,
        background: "var(--astryx-color-background-wash, #f4f4f5)",
      }}
    >
      <Card>
        <form onSubmit={onSubmit} style={{ padding: 24, width: 360, display: "grid", gap: 16 }}>
          <Text size="xl" weight="bold">
            注册
          </Text>
          {error ? <Banner status="error" title={error} /> : null}
          <TextInput label="用户名" value={username} onChange={setUsername} isRequired />
          <TextInput label="邮箱" type="email" value={email} onChange={setEmail} isRequired />
          <TextInput
            label="密码"
            type="password"
            value={password}
            onChange={setPassword}
            isRequired
          />
          <Button label="注册" variant="primary" type="submit" isLoading={loading} width="100%" />
          <Text color="secondary">
            已有账号？ <Link to="/login">登录</Link>
          </Text>
        </form>
      </Card>
    </div>
  );
}
