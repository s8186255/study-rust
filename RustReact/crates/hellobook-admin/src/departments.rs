use crate::schemas::{DepartmentCreate, DepartmentResponse, DepartmentUpdate};
use axum::extract::{Path, State};
use axum::routing::{get, post, put};
use axum::{Json, Router};
use hellobook_core::{
    models::Department, require_superuser, AppError, AppResult, AppState, CurrentUser,
};
use serde_json::{json, Value};

pub fn routes() -> Router<AppState> {
    Router::new()
        .route(
            "/api/admin/departments",
            get(list_departments).post(create_department),
        )
        .route("/api/admin/departments/tree", get(departments_tree))
        .route(
            "/api/admin/departments/{department_id}",
            put(update_department).delete(delete_department),
        )
        .route(
            "/api/admin/departments/{department_id}/toggle-status",
            post(toggle_department_status),
        )
}

fn to_response(d: &Department) -> DepartmentResponse {
    DepartmentResponse {
        id: d.id,
        name: d.name.clone(),
        code: d.code.clone(),
        description: d.description.clone(),
        parent_id: d.parent_id,
        sort_order: d.sort_order,
        is_active: d.is_active,
        children: vec![],
    }
}

fn build_dept_tree(departments: &[Department], parent_id: Option<i64>) -> Vec<Value> {
    let mut tree = Vec::new();
    for dept in departments {
        if dept.parent_id == parent_id {
            tree.push(json!({
                "id": dept.id,
                "name": dept.name,
                "code": dept.code,
                "description": dept.description,
                "parent_id": dept.parent_id,
                "sort_order": dept.sort_order,
                "is_active": dept.is_active,
                "children": build_dept_tree(departments, Some(dept.id)),
            }));
        }
    }
    tree
}

async fn list_departments(
    State(state): State<AppState>,
    CurrentUser(user): CurrentUser,
) -> AppResult<Json<Vec<DepartmentResponse>>> {
    require_superuser(&user)?;
    let departments = sqlx::query_as::<_, Department>(
        "SELECT * FROM departments ORDER BY sort_order, id",
    )
    .fetch_all(&state.pool)
    .await?;
    Ok(Json(departments.iter().map(to_response).collect()))
}

async fn departments_tree(
    State(state): State<AppState>,
    CurrentUser(user): CurrentUser,
) -> AppResult<Json<Value>> {
    require_superuser(&user)?;
    let departments = sqlx::query_as::<_, Department>(
        "SELECT * FROM departments ORDER BY sort_order, id",
    )
    .fetch_all(&state.pool)
    .await?;
    Ok(Json(json!({ "tree": build_dept_tree(&departments, None) })))
}

async fn create_department(
    State(state): State<AppState>,
    CurrentUser(user): CurrentUser,
    Json(body): Json<DepartmentCreate>,
) -> AppResult<Json<DepartmentResponse>> {
    require_superuser(&user)?;
    let department = sqlx::query_as::<_, Department>(
        r#"
        INSERT INTO departments (name, code, description, parent_id, sort_order, is_active)
        VALUES (?, ?, ?, ?, ?, 1)
        RETURNING *
        "#,
    )
    .bind(&body.name)
    .bind(&body.code)
    .bind(&body.description)
    .bind(body.parent_id)
    .bind(body.sort_order)
    .fetch_one(&state.pool)
    .await?;
    Ok(Json(to_response(&department)))
}

async fn update_department(
    State(state): State<AppState>,
    CurrentUser(user): CurrentUser,
    Path(department_id): Path<i64>,
    Json(body): Json<DepartmentUpdate>,
) -> AppResult<Json<DepartmentResponse>> {
    require_superuser(&user)?;
    let _ = sqlx::query_as::<_, Department>("SELECT * FROM departments WHERE id = ?")
        .bind(department_id)
        .fetch_optional(&state.pool)
        .await?
        .ok_or_else(|| AppError::NotFound("部门不存在".into()))?;

    let department = sqlx::query_as::<_, Department>(
        r#"
        UPDATE departments
        SET name = ?, code = ?, description = ?, parent_id = ?, sort_order = ?
        WHERE id = ?
        RETURNING *
        "#,
    )
    .bind(&body.name)
    .bind(&body.code)
    .bind(&body.description)
    .bind(body.parent_id)
    .bind(body.sort_order)
    .bind(department_id)
    .fetch_one(&state.pool)
    .await?;
    Ok(Json(to_response(&department)))
}

async fn toggle_department_status(
    State(state): State<AppState>,
    CurrentUser(user): CurrentUser,
    Path(department_id): Path<i64>,
) -> AppResult<Json<Value>> {
    require_superuser(&user)?;
    let department = sqlx::query_as::<_, Department>("SELECT * FROM departments WHERE id = ?")
        .bind(department_id)
        .fetch_optional(&state.pool)
        .await?
        .ok_or_else(|| AppError::NotFound("部门不存在".into()))?;
    let new_active = !department.is_active;
    sqlx::query("UPDATE departments SET is_active = ? WHERE id = ?")
        .bind(new_active)
        .bind(department_id)
        .execute(&state.pool)
        .await?;
    Ok(Json(json!({ "success": true, "is_active": new_active })))
}

async fn delete_department(
    State(state): State<AppState>,
    CurrentUser(user): CurrentUser,
    Path(department_id): Path<i64>,
) -> AppResult<Json<Value>> {
    require_superuser(&user)?;
    let _ = sqlx::query_as::<_, Department>("SELECT * FROM departments WHERE id = ?")
        .bind(department_id)
        .fetch_optional(&state.pool)
        .await?
        .ok_or_else(|| AppError::NotFound("部门不存在".into()))?;
    sqlx::query("DELETE FROM departments WHERE id = ?")
        .bind(department_id)
        .execute(&state.pool)
        .await?;
    Ok(Json(json!({ "success": true })))
}
