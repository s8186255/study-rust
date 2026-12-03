use crate::schemas::{PositionCreate, PositionResponse, PositionUpdate};
use axum::extract::{Path, State};
use axum::routing::{get, post, put};
use axum::{Json, Router};
use hellobook_core::{
    models::Position, require_superuser, AppError, AppResult, AppState, CurrentUser,
};
use serde_json::{json, Value};

pub fn routes() -> Router<AppState> {
    Router::new()
        .route(
            "/api/admin/positions",
            get(list_positions).post(create_position),
        )
        .route(
            "/api/admin/positions/{position_id}",
            put(update_position).delete(delete_position),
        )
        .route(
            "/api/admin/positions/{position_id}/toggle-status",
            post(toggle_position_status),
        )
}

async fn position_response(pool: &sqlx::SqlitePool, position_id: i64) -> AppResult<PositionResponse> {
    let position = sqlx::query_as::<_, Position>("SELECT * FROM positions WHERE id = ?")
        .bind(position_id)
        .fetch_one(pool)
        .await?;

    let roles: Vec<(i64, String)> = sqlx::query_as(
        r#"
        SELECT r.id, r.name
        FROM roles r
        INNER JOIN position_roles pr ON pr.role_id = r.id
        WHERE pr.position_id = ?
        ORDER BY r.id
        "#,
    )
    .bind(position_id)
    .fetch_all(pool)
    .await?;

    Ok(PositionResponse {
        id: position.id,
        name: position.name,
        code: position.code,
        description: position.description,
        department_id: position.department_id,
        sort_order: position.sort_order,
        is_active: position.is_active,
        role_ids: roles.iter().map(|(id, _)| *id).collect(),
        role_names: roles.into_iter().map(|(_, name)| name).collect(),
    })
}

async fn list_positions(
    State(state): State<AppState>,
    CurrentUser(user): CurrentUser,
) -> AppResult<Json<Vec<PositionResponse>>> {
    require_superuser(&user)?;
    let positions =
        sqlx::query_as::<_, Position>("SELECT * FROM positions ORDER BY sort_order, id")
            .fetch_all(&state.pool)
            .await?;
    let mut out = Vec::with_capacity(positions.len());
    for p in positions {
        out.push(position_response(&state.pool, p.id).await?);
    }
    Ok(Json(out))
}

async fn create_position(
    State(state): State<AppState>,
    CurrentUser(user): CurrentUser,
    Json(body): Json<PositionCreate>,
) -> AppResult<Json<PositionResponse>> {
    require_superuser(&user)?;
    let position = sqlx::query_as::<_, Position>(
        r#"
        INSERT INTO positions (name, code, description, department_id, sort_order, is_active)
        VALUES (?, ?, ?, ?, ?, 1)
        RETURNING *
        "#,
    )
    .bind(&body.name)
    .bind(&body.code)
    .bind(&body.description)
    .bind(body.department_id)
    .bind(body.sort_order)
    .fetch_one(&state.pool)
    .await?;

    for role_id in &body.role_ids {
        sqlx::query("INSERT OR IGNORE INTO position_roles (position_id, role_id) VALUES (?, ?)")
            .bind(position.id)
            .bind(role_id)
            .execute(&state.pool)
            .await?;
    }

    Ok(Json(position_response(&state.pool, position.id).await?))
}

async fn update_position(
    State(state): State<AppState>,
    CurrentUser(user): CurrentUser,
    Path(position_id): Path<i64>,
    Json(body): Json<PositionUpdate>,
) -> AppResult<Json<PositionResponse>> {
    require_superuser(&user)?;
    let _ = sqlx::query_as::<_, Position>("SELECT * FROM positions WHERE id = ?")
        .bind(position_id)
        .fetch_optional(&state.pool)
        .await?
        .ok_or_else(|| AppError::NotFound("岗位不存在".into()))?;

    sqlx::query(
        r#"
        UPDATE positions
        SET name = ?, code = ?, description = ?, department_id = ?, sort_order = ?
        WHERE id = ?
        "#,
    )
    .bind(&body.name)
    .bind(&body.code)
    .bind(&body.description)
    .bind(body.department_id)
    .bind(body.sort_order)
    .bind(position_id)
    .execute(&state.pool)
    .await?;

    sqlx::query("DELETE FROM position_roles WHERE position_id = ?")
        .bind(position_id)
        .execute(&state.pool)
        .await?;

    for role_id in &body.role_ids {
        sqlx::query("INSERT INTO position_roles (position_id, role_id) VALUES (?, ?)")
            .bind(position_id)
            .bind(role_id)
            .execute(&state.pool)
            .await?;
    }

    Ok(Json(position_response(&state.pool, position_id).await?))
}

async fn toggle_position_status(
    State(state): State<AppState>,
    CurrentUser(user): CurrentUser,
    Path(position_id): Path<i64>,
) -> AppResult<Json<Value>> {
    require_superuser(&user)?;
    let position = sqlx::query_as::<_, Position>("SELECT * FROM positions WHERE id = ?")
        .bind(position_id)
        .fetch_optional(&state.pool)
        .await?
        .ok_or_else(|| AppError::NotFound("岗位不存在".into()))?;
    let new_active = !position.is_active;
    sqlx::query("UPDATE positions SET is_active = ? WHERE id = ?")
        .bind(new_active)
        .bind(position_id)
        .execute(&state.pool)
        .await?;
    Ok(Json(json!({ "success": true, "is_active": new_active })))
}

async fn delete_position(
    State(state): State<AppState>,
    CurrentUser(user): CurrentUser,
    Path(position_id): Path<i64>,
) -> AppResult<Json<Value>> {
    require_superuser(&user)?;
    let _ = sqlx::query_as::<_, Position>("SELECT * FROM positions WHERE id = ?")
        .bind(position_id)
        .fetch_optional(&state.pool)
        .await?
        .ok_or_else(|| AppError::NotFound("岗位不存在".into()))?;

    sqlx::query("DELETE FROM position_roles WHERE position_id = ?")
        .bind(position_id)
        .execute(&state.pool)
        .await?;
    sqlx::query("DELETE FROM positions WHERE id = ?")
        .bind(position_id)
        .execute(&state.pool)
        .await?;
    Ok(Json(json!({ "success": true })))
}
