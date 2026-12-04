# myapp — Axum + Astryx SPA

Rust（Axum + SQLx）JSON API 托管 React 19 + Meta Astryx 管理后台。结构对齐 `FastapiReact`：域模块拆成 Cargo workspace crates，前端构建产物在 `www/`，由 Axum 提供；无 Vite proxy。

## 用 dotnet new 创建项目

```bash
# 安装模板（路径按本仓库调整）
dotnet new install ./findata.template/RustReact

# -n 会替换 myapp / myapp（目录、包名、文案、环境变量前缀）
dotnet new rust-react -n MyApp -o MyApp
cd MyApp
```

生成后 crate 目录为 `crates/myapp-core` 等；`cargo run -p myapp-server`。环境变量为 `myapp_FRONTEND_WATCH`。

## 结构

```
crates/myapp-core     配置、DB、JWT、错误、共享模型
crates/myapp-auth     /api/auth/*
crates/myapp-admin    /api/admin/*
crates/myapp-book     /api/book/*
crates/myapp-server   组装 Router、seed、SPA、frontend watch
frontend/                 Astryx SPA（与 FastapiReact 同源）
www/                      前端构建产物（gitignore）
migrations/               SQLx SQLite 迁移
```

## 启动

```bash
# 前端依赖
cd frontend 
pnpm approve-builds
pnpm install 
cd ..

# 开发（推荐）：server 启动时默认拉起 esbuild watch
cargo run -p myapp-server
```

浏览器打开 `http://127.0.0.1:8000/`（静态资源 `Cache-Control: no-cache`）。

可选：单独开 watch（避免双开）：

```bash
cd frontend && npm run watch
# 另一终端
set myapp_FRONTEND_WATCH=0
cargo run -p myapp-server
```

生产一次性构建：

```bash
cd frontend && npm run build
set myapp_FRONTEND_WATCH=0
cargo run -p myapp-server --release
```

默认账号：`admin` / `admin123`（另有 `demo` / `demo123`）

- SPA：`http://127.0.0.1:8000/`
- Health：`http://127.0.0.1:8000/api/health`

## 说明

- 鉴权：HttpOnly Cookie JWT（`access_token`；亦支持 Bearer）
- 默认 `myapp_FRONTEND_WATCH=1`：启动时跑 `npm run watch`
- 配置：`appsettings.json` + `appsettings.{ASPNETCORE_ENVIRONMENT}.json`（默认 Development）
- 扩展业务模块：新建 crate → `pub fn router(state) -> Router` → 在 `myapp-server` `merge`

## 多模块约定

依赖方向：`server` → `auth|admin|book` → `core`。域 crate 互不依赖。

命名遵循 Rust 惯例：crate 目录/包名 `myapp-*`（连字符），代码里 `myapp_*`（下划线）；`dotnet new -n` 会同步改掉这些前缀。
