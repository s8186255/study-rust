---
name: rust-react-add-subsystem
description: >-
  Add a full subsystem to RustReact (like book): ask the user for a snake_case
  name, then run the bundled add-subsystem binary to generate lib crate,
  migration, seed, and frontend. Use when creating a new business area end-to-end.
---

# RustReact：新增子系统（add-subsystem）

**子系统** = 类似 **book** 的完整业务切片：后端 lib + migration + 种子数据 + 前端页面。

**优先用本 skill 自带的可执行文件生成**，再按需改字段/文案；不要手搓整套样板。**不要用 `cargo run` 调脚手架**。

## 自带二进制（直接调用）

相对仓库根目录：

| 平台 | 路径 |
|------|------|
| Windows | `skills/add-subsystem/bin/add-subsystem.exe` |

源码在 `crates/{prefix}-add-subsystem/`（仅维护/重编二进制时用）。

## Agent 执行流程（必须）

1. **询问用户**子系统名称（`snake_case` 英文单数，如 `note`、`order`）。可选询问中文显示名（如「笔记」）。
2. 确认名称合法：小写字母/数字/下划线；不能是保留名（`book` / `auth` / `admin` / `core` / `server` 等）。
3. 在**仓库根目录**（含 workspace `Cargo.toml`）直接执行自带二进制（**不要** `cargo run`）：

```powershell
.\skills\add-subsystem\bin\add-subsystem.exe --name {name} --title "{显示名}"
```

示例：

```powershell
.\skills\add-subsystem\bin\add-subsystem.exe --name note --title 笔记
```

可选参数：

- `--root <path>`：workspace 根（默认从当前目录向上查找）
- `--prefix <prefix>`：强制前缀（默认从 `crates/*-core` 推断；`dotnet new -n MyApp` 后为 `myapp`）

若二进制不存在或无法运行（例如非 Windows），先在仓库根重编并覆盖：

```powershell
cargo build -p {prefix}-add-subsystem --release
Copy-Item -Force target\release\add-subsystem.exe skills\add-subsystem\bin\add-subsystem.exe
```

4. 工具会生成/改写：
   - `crates/{prefix}-{name}/`（lib，`router` + CRUD）
   - `migrations/*_create_{name}s.sql`
   - seed 钩子（`seed.rs` 标记区）
   - `frontend/src/{name}/*List|Detail|Form*Page.tsx`
   - `App.tsx` / `AppLayout.tsx` / workspace 与 server 依赖 / `main.rs` merge
5. 运行 `cargo check -p {prefix}-server`；按需调整字段、文案、权限。
6. 未询问名称、未跑工具前，不要声称子系统已创建。

## 工具产出约定（类 book 的简化 CRUD）

| 项 | 约定 |
|----|------|
| 表名 | `{name}s`（如 `note` → `notes`） |
| 字段 | `id, title, description, is_published, sort_order` |
| API | `/api/{name}` 列表/创建；`/api/{name}/{id}` 读改删 |
| 前端路由 | `/{name}`、`/{name}/new`、`/{name}/:id`、`/{name}/:id/edit` |
| 种子 | 一条「示例{title}」演示行（幂等） |

需要章节子资源等 book 级复杂度时：先脚手架，再手工扩展（对照 `crates/{prefix}-book`）。

## 架构硬规则

1. 子系统边界 = **workspace lib crate**，不是只在别的 crate 里加 `mod`。
2. 依赖：`server` → 子系统 libs → `core`；子系统 lib 互不依赖。
3. Schema 只进 `migrations/`；seed 只插数据。
4. 注入点标记勿删：`// <subsystem-routers>`、`// <subsystem-seeds>`、`{/* <subsystem-routes> */}`、`{/* <subsystem-nav> */}`、`// <subsystem-imports>`。

## 手改对照样板

| 层 | 样板 |
|----|------|
| 后端 | `crates/{prefix}-book/` |
| 迁移 | `migrations/` |
| 种子 | `crates/{prefix}-server/src/seed.rs` |
| 前端 | `frontend/src/book/` |

## 完成前自检

- [ ] 已询问并确认 `{name}` / 显示名  
- [ ] 已成功执行 `skills/add-subsystem/bin/add-subsystem`（本机 `.exe`）  
- [ ] `cargo check -p {prefix}-server` 通过  
- [ ] 列表页路由与侧栏入口存在  

未完成自检前不要宣称子系统已加完。
