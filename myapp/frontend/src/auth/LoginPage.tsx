import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Button } from "@astryxdesign/core/Button";
import { TextInput } from "@astryxdesign/core/TextInput";
import { Text } from "@astryxdesign/core/Text";
import { Banner } from "@astryxdesign/core/Banner";
import { Card } from "@astryxdesign/core/Card";
import { api, setAccessToken } from "../shared/api";
import { useAuth } from "../app/AuthContext";

type LoginResult = { access_token: string; redirect?: string };

export function LoginPage() {
  const [username, setUsername] = useState("admin");
  const [password, setPassword] = useState("admin123");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const navigate = useNavigate();
  const { refresh } = useAuth();

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const res = await api<LoginResult>("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({ username, password }),
      });
      // Cookie may be enough; also keep Bearer so /me works if Set-Cookie is dropped.
      setAccessToken(res.access_token);
      const me = await refresh();
      if (!me) {
        throw new Error("登录成功但未能读取用户信息，请重试");
      }
      navigate(res.redirect || "/dashboard");
    } catch (err) {
      setAccessToken(null);
      setError(err instanceof Error ? err.message : "登录失败");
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
            myapp 登录
          </Text>
          {error ? <Banner status="error" title={error} /> : null}
          <TextInput label="用户名" value={username} onChange={setUsername} isRequired />
          <TextInput
            label="密码"
            type="password"
            value={password}
            onChange={setPassword}
            isRequired
          />
          <Button label="登录" variant="primary" type="submit" isLoading={loading} width="100%" />
          <Text color="secondary">
            没有账号？ <Link to="/register">注册</Link>
          </Text>
        </form>
      </Card>
    </div>
  );
}
