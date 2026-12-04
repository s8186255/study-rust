use serde::{Deserialize, Serialize};

#[derive(Debug, Deserialize)]
pub struct UserAdminCreate {
    pub username: String,
    pub email: String,
    pub password: String,
    pub position_id: Option<i64>,
    #[serde(default)]
    pub is_superuser: bool,
}

#[derive(Debug, Deserialize)]
pub struct UserAdminUpdate {
    pub username: String,
    pub email: String,
    pub password: Option<String>,
    pub position_id: Option<i64>,
    #[serde(default)]
    pub is_superuser: bool,
}

#[derive(Debug, Serialize)]
pub struct UserAdminResponse {
    pub id: i64,
    pub username: String,
    pub email: String,
    pub is_active: bool,
    pub is_superuser: bool,
    pub position_id: Option<i64>,
    pub position_name: Option<String>,
}

#[derive(Debug, Deserialize)]
pub struct RoleCreate {
    pub name: String,
    pub description: Option<String>,
    #[serde(default)]
    pub priority: i64,
    #[serde(default)]
    pub permission_ids: Vec<i64>,
}

#[derive(Debug, Deserialize)]
pub struct RoleUpdate {
    pub name: String,
    pub description: Option<String>,
    #[serde(default)]
    pub priority: i64,
    #[serde(default)]
    pub permission_ids: Vec<i64>,
}

#[derive(Debug, Serialize)]
pub struct RoleResponse {
    pub id: i64,
    pub name: String,
    pub description: Option<String>,
    pub is_active: bool,
    pub priority: i64,
    pub permission_ids: Vec<i64>,
    pub permission_names: Vec<String>,
}

#[derive(Debug, Deserialize)]
pub struct DepartmentCreate {
    pub name: String,
    pub code: Option<String>,
    pub description: Option<String>,
    pub parent_id: Option<i64>,
    #[serde(default)]
    pub sort_order: i64,
}

#[derive(Debug, Deserialize)]
pub struct DepartmentUpdate {
    pub name: String,
    pub code: Option<String>,
    pub description: Option<String>,
    pub parent_id: Option<i64>,
    #[serde(default)]
    pub sort_order: i64,
}

#[derive(Debug, Serialize, Clone)]
pub struct DepartmentResponse {
    pub id: i64,
    pub name: String,
    pub code: Option<String>,
    pub description: Option<String>,
    pub parent_id: Option<i64>,
    pub sort_order: i64,
    pub is_active: bool,
    pub children: Vec<DepartmentResponse>,
}

#[derive(Debug, Deserialize)]
pub struct PositionCreate {
    pub name: String,
    pub code: Option<String>,
    pub description: Option<String>,
    pub department_id: Option<i64>,
    #[serde(default)]
    pub sort_order: i64,
    #[serde(default)]
    pub role_ids: Vec<i64>,
}

#[derive(Debug, Deserialize)]
pub struct PositionUpdate {
    pub name: String,
    pub code: Option<String>,
    pub description: Option<String>,
    pub department_id: Option<i64>,
    #[serde(default)]
    pub sort_order: i64,
    #[serde(default)]
    pub role_ids: Vec<i64>,
}

#[derive(Debug, Serialize)]
pub struct PositionResponse {
    pub id: i64,
    pub name: String,
    pub code: Option<String>,
    pub description: Option<String>,
    pub department_id: Option<i64>,
    pub sort_order: i64,
    pub is_active: bool,
    pub role_ids: Vec<i64>,
    pub role_names: Vec<String>,
}

#[derive(Debug, Deserialize)]
pub struct PermissionCreate {
    pub name: String,
    pub code: String,
    pub description: Option<String>,
    pub module: Option<String>,
}

#[derive(Debug, Deserialize)]
pub struct PermissionUpdate {
    pub name: String,
    pub code: String,
    pub description: Option<String>,
    pub module: Option<String>,
}

#[derive(Debug, Serialize)]
pub struct PermissionResponse {
    pub id: i64,
    pub name: String,
    pub code: String,
    pub description: Option<String>,
    pub module: Option<String>,
    pub is_active: bool,
}
