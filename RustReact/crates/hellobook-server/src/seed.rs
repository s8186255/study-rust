use hellobook_core::hash_password;
use sqlx::SqlitePool;

struct SeedPerm {
    name: &'static str,
    code: &'static str,
    module: &'static str,
    description: &'static str,
}

const SEED_PERMISSIONS: &[SeedPerm] = &[
    SeedPerm {
        name: "查看用户",
        code: "user:view",
        module: "user",
        description: "查看用户列表",
    },
    SeedPerm {
        name: "创建用户",
        code: "user:create",
        module: "user",
        description: "创建新用户",
    },
    SeedPerm {
        name: "编辑用户",
        code: "user:edit",
        module: "user",
        description: "编辑用户信息",
    },
    SeedPerm {
        name: "删除用户",
        code: "user:delete",
        module: "user",
        description: "删除用户",
    },
    SeedPerm {
        name: "查看角色",
        code: "role:view",
        module: "role",
        description: "查看角色列表",
    },
    SeedPerm {
        name: "创建角色",
        code: "role:create",
        module: "role",
        description: "创建新角色",
    },
    SeedPerm {
        name: "编辑角色",
        code: "role:edit",
        module: "role",
        description: "编辑角色",
    },
    SeedPerm {
        name: "删除角色",
        code: "role:delete",
        module: "role",
        description: "删除角色",
    },
    SeedPerm {
        name: "查看部门",
        code: "dept:view",
        module: "department",
        description: "查看部门",
    },
    SeedPerm {
        name: "管理部门",
        code: "dept:manage",
        module: "department",
        description: "管理部门",
    },
    SeedPerm {
        name: "查看岗位",
        code: "position:view",
        module: "position",
        description: "查看岗位",
    },
    SeedPerm {
        name: "管理岗位",
        code: "position:manage",
        module: "position",
        description: "管理岗位",
    },
    SeedPerm {
        name: "查看权限",
        code: "permission:view",
        module: "permission",
        description: "查看权限",
    },
    SeedPerm {
        name: "管理权限",
        code: "permission:manage",
        module: "permission",
        description: "管理权限",
    },
];

pub async fn seed_database(pool: &SqlitePool) -> anyhow::Result<()> {
    for perm in SEED_PERMISSIONS {
        let exists: Option<(i64,)> =
            sqlx::query_as("SELECT id FROM permissions WHERE code = ?")
                .bind(perm.code)
                .fetch_optional(pool)
                .await?;
        if exists.is_none() {
            sqlx::query(
                "INSERT INTO permissions (name, code, description, module, is_active) VALUES (?, ?, ?, ?, 1)",
            )
            .bind(perm.name)
            .bind(perm.code)
            .bind(perm.description)
            .bind(perm.module)
            .execute(pool)
            .await?;
            tracing::info!("created permission {}", perm.name);
        }
    }

    let admin_perms: &[&str] = &[
        "user:view",
        "user:create",
        "user:edit",
        "user:delete",
        "role:view",
        "role:create",
        "role:edit",
        "role:delete",
        "dept:view",
        "dept:manage",
        "position:view",
        "position:manage",
        "permission:view",
        "permission:manage",
    ];

    seed_role(pool, "admin", "系统管理员", 100, admin_perms).await?;
    seed_role(pool, "developer", "开发人员", 50, &["user:view"]).await?;
    seed_role(pool, "tester", "测试人员", 50, &["user:view"]).await?;
    seed_role(pool, "marketer", "市场人员", 50, &["user:view"]).await?;

    seed_department(pool, "总公司", "HQ", "集团总部", None, 1).await?;
    seed_department(pool, "技术部", "TECH", "技术研发部门", Some("总公司"), 10).await?;
    seed_department(pool, "市场部", "MARKET", "市场营销部门", Some("总公司"), 20).await?;

    seed_position(pool, "系统管理员", "ADMIN", "系统管理岗位", "总公司", "admin").await?;
    seed_position(pool, "开发工程师", "DEV", "开发岗位", "技术部", "developer").await?;
    seed_position(pool, "测试工程师", "QA", "测试岗位", "技术部", "tester").await?;
    seed_position(pool, "市场专员", "MARKETER", "市场岗位", "市场部", "marketer").await?;

    seed_user(pool, "admin", "admin@example.com", "admin123", true, "系统管理员").await?;
    seed_user(pool, "demo", "demo@example.com", "demo123", false, "开发工程师").await?;

    tracing::info!("database seeded");
    Ok(())
}

async fn seed_role(
    pool: &SqlitePool,
    name: &str,
    description: &str,
    priority: i64,
    perm_codes: &[&str],
) -> anyhow::Result<()> {
    let exists: Option<(i64,)> = sqlx::query_as("SELECT id FROM roles WHERE name = ?")
        .bind(name)
        .fetch_optional(pool)
        .await?;
    if exists.is_some() {
        return Ok(());
    }

    let (role_id,): (i64,) = sqlx::query_as(
        "INSERT INTO roles (name, description, priority, is_active) VALUES (?, ?, ?, 1) RETURNING id",
    )
    .bind(name)
    .bind(description)
    .bind(priority)
    .fetch_one(pool)
    .await?;

    for code in perm_codes {
        let perm: Option<(i64,)> = sqlx::query_as("SELECT id FROM permissions WHERE code = ?")
            .bind(code)
            .fetch_optional(pool)
            .await?;
        if let Some((perm_id,)) = perm {
            sqlx::query(
                "INSERT OR IGNORE INTO role_permissions (role_id, permission_id) VALUES (?, ?)",
            )
            .bind(role_id)
            .bind(perm_id)
            .execute(pool)
            .await?;
        }
    }
    tracing::info!("created role {name}");
    Ok(())
}

async fn seed_department(
    pool: &SqlitePool,
    name: &str,
    code: &str,
    description: &str,
    parent_name: Option<&str>,
    sort_order: i64,
) -> anyhow::Result<()> {
    let exists: Option<(i64,)> = sqlx::query_as("SELECT id FROM departments WHERE code = ?")
        .bind(code)
        .fetch_optional(pool)
        .await?;
    if exists.is_some() {
        return Ok(());
    }

    let parent_id: Option<i64> = if let Some(parent_name) = parent_name {
        sqlx::query_as::<_, (i64,)>("SELECT id FROM departments WHERE name = ?")
            .bind(parent_name)
            .fetch_optional(pool)
            .await?
            .map(|r| r.0)
    } else {
        None
    };

    sqlx::query(
        "INSERT INTO departments (name, code, description, parent_id, sort_order, is_active) VALUES (?, ?, ?, ?, ?, 1)",
    )
    .bind(name)
    .bind(code)
    .bind(description)
    .bind(parent_id)
    .bind(sort_order)
    .execute(pool)
    .await?;
    tracing::info!("created department {name}");
    Ok(())
}

async fn seed_position(
    pool: &SqlitePool,
    name: &str,
    code: &str,
    description: &str,
    dept_name: &str,
    role_name: &str,
) -> anyhow::Result<()> {
    let exists: Option<(i64,)> = sqlx::query_as("SELECT id FROM positions WHERE code = ?")
        .bind(code)
        .fetch_optional(pool)
        .await?;
    if exists.is_some() {
        return Ok(());
    }

    let dept_id: Option<i64> = sqlx::query_as::<_, (i64,)>("SELECT id FROM departments WHERE name = ?")
        .bind(dept_name)
        .fetch_optional(pool)
        .await?
        .map(|r| r.0);

    let (pos_id,): (i64,) = sqlx::query_as(
        "INSERT INTO positions (name, code, description, department_id, is_active, sort_order) VALUES (?, ?, ?, ?, 1, 0) RETURNING id",
    )
    .bind(name)
    .bind(code)
    .bind(description)
    .bind(dept_id)
    .fetch_one(pool)
    .await?;

    if let Some((role_id,)) =
        sqlx::query_as::<_, (i64,)>("SELECT id FROM roles WHERE name = ?")
            .bind(role_name)
            .fetch_optional(pool)
            .await?
    {
        sqlx::query("INSERT OR IGNORE INTO position_roles (position_id, role_id) VALUES (?, ?)")
            .bind(pos_id)
            .bind(role_id)
            .execute(pool)
            .await?;
    }

    tracing::info!("created position {name}");
    Ok(())
}

async fn seed_user(
    pool: &SqlitePool,
    username: &str,
    email: &str,
    password: &str,
    is_superuser: bool,
    position_name: &str,
) -> anyhow::Result<()> {
    let exists: Option<(i64,)> = sqlx::query_as("SELECT id FROM users WHERE username = ?")
        .bind(username)
        .fetch_optional(pool)
        .await?;
    if exists.is_some() {
        return Ok(());
    }

    let position_id: Option<i64> =
        sqlx::query_as::<_, (i64,)>("SELECT id FROM positions WHERE name = ?")
            .bind(position_name)
            .fetch_optional(pool)
            .await?
            .map(|r| r.0);

    let hashed = hash_password(password)?;
    sqlx::query(
        "INSERT INTO users (username, email, hashed_password, is_active, is_superuser, position_id) VALUES (?, ?, ?, 1, ?, ?)",
    )
    .bind(username)
    .bind(email)
    .bind(&hashed)
    .bind(is_superuser)
    .bind(position_id)
    .execute(pool)
    .await?;
    tracing::info!("created user {username}");
    Ok(())
}
