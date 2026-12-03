use crate::schemas::{UserAdminCreate, UserAdminResponse, UserAdminUpdate};
use axum::extract::{Path, State};
use axum::routing::{get, post, put};
use axum::{Json, Router};
use hellobook_core::{
    hash_password, require_superuser, AppError, AppResult, AppState, CurrentUser, User,
};
use serde_json::{json, Value};
use sqlx::FromRow;

pub fn routes() -> Router<AppState> {
    Router::new()
        .route("/api/admin/users", get(list_users).post(create_user))
        .route(
            "/api/admin/users/{user_id}",
            put(update_user).delete(delete_user),
        )
        .route(
            "/api/admin/users/{user_id}/toggle-status",
            post(toggle_user_status),
        )
}

#[derive(FromRow)]
struct UserRow {
    id: i64,
    username: String,
    email: String,
    is_active: bool,
    is_superuser: bool,
    position_id: Option<i64>,
    position_name: Option<String>,
}

impl From<UserRow> for UserAdminResponse {
    fn from(r: UserRow) -> Self {
        Self {
            id: r.id,
            username: r.username,
            email: r.email,
            is_active: r.is_active,
            is_superuser: r.is_superuser,
            position_id: r.position_id,
            position_name: r.position_name,
        }
    }
}

async fn list_users(
    State(state): State<AppState>,
    CurrentUser(user): CurrentUser,
) -> AppResult<Json<Vec<UserAdminResponse>>> {
    require_superuser(&user)?;
    let rows = sqlx::query_as::<_, UserRow>(
        r#"
        SELECT u.id, u.username, u.email, u.is_active, u.is_superuser, u.position_id,
               p.name AS position_name
        FROM users u
        LEFT JOIN positions p ON p.id = u.position_id
        ORDER BY u.id
        "#,
    )
    .fetch_all(&state.pool)
    .await?;
    Ok(Json(rows.into_iter().map(Into::into).collect()))
}

async fn create_user(
    State(state): State<AppState>,
    CurrentUser(user): CurrentUser,
    Json(body): Json<UserAdminCreate>,
) -> AppResult<Json<UserAdminResponse>> {
    require_superuser(&user)?;
    let exists: Option<(i64,)> = sqlx::query_as("SELECT id FROM users WHERE username = ?")
        .bind(&body.username)
        .fetch_optional(&state.pool)
        .await?;
    if exists.is_some() {
        return Err(AppError::BadRequest("用户名已存在".into()));
    }

    let hashed = hash_password(&body.password)?;
    let created = sqlx::query_as::<_, User>(
        r#"
        INSERT INTO users (username, email, hashed_password, is_active, is_superuser, position_id)
        VALUES (?, ?, ?, 1, ?, ?)
        RETURNING *
        "#,
    )
    .bind(&body.username)
    .bind(&body.email)
    .bind(&hashed)
    .bind(body.is_superuser)
    .bind(body.position_id)
    .fetch_one(&state.pool)
    .await?;

    Ok(Json(UserAdminResponse {
        id: created.id,
        username: created.username,
        email: created.email,
        is_active: created.is_active,
        is_superuser: created.is_superuser,
        position_id: created.position_id,
        position_name: None,
    }))
}

async fn update_user(
    State(state): State<AppState>,
    CurrentUser(user): CurrentUser,
    Path(user_id): Path<i64>,
    Json(body): Json<UserAdminUpdate>,
) -> AppResult<Json<UserAdminResponse>> {
    require_superuser(&user)?;
    let existing = sqlx::query_as::<_, User>("SELECT * FROM users WHERE id = ?")
        .bind(user_id)
        .fetch_optional(&state.pool)
        .await?
        .ok_or_else(|| AppError::NotFound("用户不存在".into()))?;

    let dup: Option<(i64,)> =
        sqlx::query_as("SELECT id FROM users WHERE username = ? AND id != ?")
            .bind(&body.username)
            .bind(user_id)
            .fetch_optional(&state.pool)
            .await?;
    if dup.is_some() {
        return Err(AppError::BadRequest("用户名已存在".into()));
    }

    let hashed = if let Some(pw) = body.password.as_ref().filter(|p| !p.is_empty()) {
        hash_password(pw)?
    } else {
        existing.hashed_password
    };

    sqlx::query(
        r#"
        UPDATE users
        SET username = ?, email = ?, hashed_password = ?, position_id = ?, is_superuser = ?
        WHERE id = ?
        "#,
    )
    .bind(&body.username)
    .bind(&body.email)
    .bind(&hashed)
    .bind(body.position_id)
    .bind(body.is_superuser)
    .bind(user_id)
    .execute(&state.pool)
    .await?;

    let row = sqlx::query_as::<_, UserRow>(
        r#"
        SELECT u.id, u.username, u.email, u.is_active, u.is_superuser, u.position_id,
               p.name AS position_name
        FROM users u
        LEFT JOIN positions p ON p.id = u.position_id
        WHERE u.id = ?
        "#,
    )
    .bind(user_id)
    .fetch_one(&state.pool)
    .await?;

    Ok(Json(row.into()))
}

async fn toggle_user_status(
    State(state): State<AppState>,
    CurrentUser(user): CurrentUser,
    Path(user_id): Path<i64>,
) -> AppResult<Json<Value>> {
    require_superuser(&user)?;
    let existing = sqlx::query_as::<_, User>("SELECT * FROM users WHERE id = ?")
        .bind(user_id)
        .fetch_optional(&state.pool)
        .await?
        .ok_or_else(|| AppError::NotFound("用户不存在".into()))?;

    let new_active = !existing.is_active;
    sqlx::query("UPDATE users SET is_active = ? WHERE id = ?")
        .bind(new_active)
        .bind(user_id)
        .execute(&state.pool)
        .await?;

    Ok(Json(json!({ "success": true, "is_active": new_active })))
}

async fn delete_user(
    State(state): State<AppState>,
    CurrentUser(user): CurrentUser,
    Path(user_id): Path<i64>,
) -> AppResult<Json<Value>> {
    require_superuser(&user)?;
    let existing = sqlx::query_as::<_, User>("SELECT * FROM users WHERE id = ?")
        .bind(user_id)
        .fetch_optional(&state.pool)
        .await?
        .ok_or_else(|| AppError::NotFound("用户不存在".into()))?;

    if existing.id == user.id {
        return Err(AppError::BadRequest("不能删除自己".into()));
    }

    sqlx::query("DELETE FROM users WHERE id = ?")
        .bind(user_id)
        .execute(&state.pool)
        .await?;

    Ok(Json(json!({ "success": true })))
}
