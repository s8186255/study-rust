use crate::schemas::{PermissionCreate, PermissionResponse, PermissionUpdate};
use axum::extract::{Path, State};
use axum::routing::{get, post, put};
use axum::{Json, Router};
use hellobook_core::{
    models::Permission, require_superuser, AppError, AppResult, AppState, CurrentUser,
};
use serde_json::{json, Value};

pub fn routes() -> Router<AppState> {
    Router::new()
        .route(
            "/api/admin/permissions",
            get(list_permissions).post(create_permission),
        )
        .route(
            "/api/admin/permissions/{permission_id}",
            put(update_permission).delete(delete_permission),
        )
        .route(
            "/api/admin/permissions/{permission_id}/toggle-status",
            post(toggle_permission_status),
        )
}

fn to_response(p: Permission) -> PermissionResponse {
    PermissionResponse {
        id: p.id,
        name: p.name,
        code: p.code,
        description: p.description,
        module: p.module,
        is_active: p.is_active,
    }
}

async fn list_permissions(
    State(state): State<AppState>,
    CurrentUser(user): CurrentUser,
) -> AppResult<Json<Vec<PermissionResponse>>> {
    require_superuser(&user)?;
    let rows = sqlx::query_as::<_, Permission>(
        "SELECT * FROM permissions ORDER BY module, id",
    )
    .fetch_all(&state.pool)
    .await?;
    Ok(Json(rows.into_iter().map(to_response).collect()))
}

async fn create_permission(
    State(state): State<AppState>,
    CurrentUser(user): CurrentUser,
    Json(body): Json<PermissionCreate>,
) -> AppResult<Json<PermissionResponse>> {
    require_superuser(&user)?;
    let exists: Option<(i64,)> = sqlx::query_as("SELECT id FROM permissions WHERE code = ?")
        .bind(&body.code)
        .fetch_optional(&state.pool)
        .await?;
    if exists.is_some() {
        return Err(AppError::BadRequest("权限编码已存在".into()));
    }

    let permission = sqlx::query_as::<_, Permission>(
        r#"
        INSERT INTO permissions (name, code, description, module, is_active)
        VALUES (?, ?, ?, ?, 1)
        RETURNING *
        "#,
    )
    .bind(&body.name)
    .bind(&body.code)
    .bind(&body.description)
    .bind(&body.module)
    .fetch_one(&state.pool)
    .await?;
    Ok(Json(to_response(permission)))
}

async fn update_permission(
    State(state): State<AppState>,
    CurrentUser(user): CurrentUser,
    Path(permission_id): Path<i64>,
    Json(body): Json<PermissionUpdate>,
) -> AppResult<Json<PermissionResponse>> {
    require_superuser(&user)?;
    let _ = sqlx::query_as::<_, Permission>("SELECT * FROM permissions WHERE id = ?")
        .bind(permission_id)
        .fetch_optional(&state.pool)
        .await?
        .ok_or_else(|| AppError::NotFound("权限不存在".into()))?;

    let dup: Option<(i64,)> =
        sqlx::query_as("SELECT id FROM permissions WHERE code = ? AND id != ?")
            .bind(&body.code)
            .bind(permission_id)
            .fetch_optional(&state.pool)
            .await?;
    if dup.is_some() {
        return Err(AppError::BadRequest("权限编码已存在".into()));
    }

    let permission = sqlx::query_as::<_, Permission>(
        r#"
        UPDATE permissions
        SET name = ?, code = ?, description = ?, module = ?
        WHERE id = ?
        RETURNING *
        "#,
    )
    .bind(&body.name)
    .bind(&body.code)
    .bind(&body.description)
    .bind(&body.module)
    .bind(permission_id)
    .fetch_one(&state.pool)
    .await?;
    Ok(Json(to_response(permission)))
}

async fn toggle_permission_status(
    State(state): State<AppState>,
    CurrentUser(user): CurrentUser,
    Path(permission_id): Path<i64>,
) -> AppResult<Json<Value>> {
    require_superuser(&user)?;
    let permission = sqlx::query_as::<_, Permission>("SELECT * FROM permissions WHERE id = ?")
        .bind(permission_id)
        .fetch_optional(&state.pool)
        .await?
        .ok_or_else(|| AppError::NotFound("权限不存在".into()))?;
    let new_active = !permission.is_active;
    sqlx::query("UPDATE permissions SET is_active = ? WHERE id = ?")
        .bind(new_active)
        .bind(permission_id)
        .execute(&state.pool)
        .await?;
    Ok(Json(json!({ "success": true, "is_active": new_active })))
}

async fn delete_permission(
    State(state): State<AppState>,
    CurrentUser(user): CurrentUser,
    Path(permission_id): Path<i64>,
) -> AppResult<Json<Value>> {
    require_superuser(&user)?;
    let _ = sqlx::query_as::<_, Permission>("SELECT * FROM permissions WHERE id = ?")
        .bind(permission_id)
        .fetch_optional(&state.pool)
        .await?
        .ok_or_else(|| AppError::NotFound("权限不存在".into()))?;
    sqlx::query("DELETE FROM permissions WHERE id = ?")
        .bind(permission_id)
        .execute(&state.pool)
        .await?;
    Ok(Json(json!({ "success": true })))
}
