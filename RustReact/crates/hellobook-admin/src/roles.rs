use crate::schemas::{RoleCreate, RoleResponse, RoleUpdate};
use axum::extract::{Path, State};
use axum::routing::{get, post, put};
use axum::{Json, Router};
use hellobook_core::{
    models::Role, require_superuser, AppError, AppResult, AppState, CurrentUser,
};
use serde_json::{json, Value};

pub fn routes() -> Router<AppState> {
    Router::new()
        .route("/api/admin/roles", get(list_roles).post(create_role))
        .route(
            "/api/admin/roles/{role_id}",
            put(update_role).delete(delete_role),
        )
        .route(
            "/api/admin/roles/{role_id}/toggle-status",
            post(toggle_role_status),
        )
}

async fn role_response(pool: &sqlx::SqlitePool, role_id: i64) -> AppResult<RoleResponse> {
    let role = sqlx::query_as::<_, Role>("SELECT * FROM roles WHERE id = ?")
        .bind(role_id)
        .fetch_one(pool)
        .await?;

    let perms: Vec<(i64, String)> = sqlx::query_as(
        r#"
        SELECT p.id, p.name
        FROM permissions p
        INNER JOIN role_permissions rp ON rp.permission_id = p.id
        WHERE rp.role_id = ?
        ORDER BY p.id
        "#,
    )
    .bind(role_id)
    .fetch_all(pool)
    .await?;

    Ok(RoleResponse {
        id: role.id,
        name: role.name,
        description: role.description,
        is_active: role.is_active,
        priority: role.priority,
        permission_ids: perms.iter().map(|(id, _)| *id).collect(),
        permission_names: perms.into_iter().map(|(_, name)| name).collect(),
    })
}

async fn list_roles(
    State(state): State<AppState>,
    CurrentUser(user): CurrentUser,
) -> AppResult<Json<Vec<RoleResponse>>> {
    require_superuser(&user)?;
    let roles = sqlx::query_as::<_, Role>("SELECT * FROM roles ORDER BY priority DESC")
        .fetch_all(&state.pool)
        .await?;
    let mut out = Vec::with_capacity(roles.len());
    for role in roles {
        out.push(role_response(&state.pool, role.id).await?);
    }
    Ok(Json(out))
}

async fn create_role(
    State(state): State<AppState>,
    CurrentUser(user): CurrentUser,
    Json(body): Json<RoleCreate>,
) -> AppResult<Json<RoleResponse>> {
    require_superuser(&user)?;
    let exists: Option<(i64,)> = sqlx::query_as("SELECT id FROM roles WHERE name = ?")
        .bind(&body.name)
        .fetch_optional(&state.pool)
        .await?;
    if exists.is_some() {
        return Err(AppError::BadRequest("角色名已存在".into()));
    }

    let role = sqlx::query_as::<_, Role>(
        r#"
        INSERT INTO roles (name, description, priority, is_active)
        VALUES (?, ?, ?, 1)
        RETURNING *
        "#,
    )
    .bind(&body.name)
    .bind(&body.description)
    .bind(body.priority)
    .fetch_one(&state.pool)
    .await?;

    for perm_id in &body.permission_ids {
        sqlx::query("INSERT OR IGNORE INTO role_permissions (role_id, permission_id) VALUES (?, ?)")
            .bind(role.id)
            .bind(perm_id)
            .execute(&state.pool)
            .await?;
    }

    Ok(Json(role_response(&state.pool, role.id).await?))
}

async fn update_role(
    State(state): State<AppState>,
    CurrentUser(user): CurrentUser,
    Path(role_id): Path<i64>,
    Json(body): Json<RoleUpdate>,
) -> AppResult<Json<RoleResponse>> {
    require_superuser(&user)?;
    let _ = sqlx::query_as::<_, Role>("SELECT * FROM roles WHERE id = ?")
        .bind(role_id)
        .fetch_optional(&state.pool)
        .await?
        .ok_or_else(|| AppError::NotFound("角色不存在".into()))?;

    let dup: Option<(i64,)> =
        sqlx::query_as("SELECT id FROM roles WHERE name = ? AND id != ?")
            .bind(&body.name)
            .bind(role_id)
            .fetch_optional(&state.pool)
            .await?;
    if dup.is_some() {
        return Err(AppError::BadRequest("角色名已存在".into()));
    }

    sqlx::query("UPDATE roles SET name = ?, description = ?, priority = ? WHERE id = ?")
        .bind(&body.name)
        .bind(&body.description)
        .bind(body.priority)
        .bind(role_id)
        .execute(&state.pool)
        .await?;

    sqlx::query("DELETE FROM role_permissions WHERE role_id = ?")
        .bind(role_id)
        .execute(&state.pool)
        .await?;

    for perm_id in &body.permission_ids {
        sqlx::query("INSERT INTO role_permissions (role_id, permission_id) VALUES (?, ?)")
            .bind(role_id)
            .bind(perm_id)
            .execute(&state.pool)
            .await?;
    }

    Ok(Json(role_response(&state.pool, role_id).await?))
}

async fn toggle_role_status(
    State(state): State<AppState>,
    CurrentUser(user): CurrentUser,
    Path(role_id): Path<i64>,
) -> AppResult<Json<Value>> {
    require_superuser(&user)?;
    let role = sqlx::query_as::<_, Role>("SELECT * FROM roles WHERE id = ?")
        .bind(role_id)
        .fetch_optional(&state.pool)
        .await?
        .ok_or_else(|| AppError::NotFound("角色不存在".into()))?;
    let new_active = !role.is_active;
    sqlx::query("UPDATE roles SET is_active = ? WHERE id = ?")
        .bind(new_active)
        .bind(role_id)
        .execute(&state.pool)
        .await?;
    Ok(Json(json!({ "success": true, "is_active": new_active })))
}

async fn delete_role(
    State(state): State<AppState>,
    CurrentUser(user): CurrentUser,
    Path(role_id): Path<i64>,
) -> AppResult<Json<Value>> {
    require_superuser(&user)?;
    let _ = sqlx::query_as::<_, Role>("SELECT * FROM roles WHERE id = ?")
        .bind(role_id)
        .fetch_optional(&state.pool)
        .await?
        .ok_or_else(|| AppError::NotFound("角色不存在".into()))?;

    sqlx::query("DELETE FROM role_permissions WHERE role_id = ?")
        .bind(role_id)
        .execute(&state.pool)
        .await?;
    sqlx::query("DELETE FROM roles WHERE id = ?")
        .bind(role_id)
        .execute(&state.pool)
        .await?;
    Ok(Json(json!({ "success": true })))
}
