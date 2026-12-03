use axum::extract::{Form, State};
use axum::http::{header, HeaderMap, HeaderValue, StatusCode};
use axum::response::IntoResponse;
use axum::routing::{get, post};
use axum::{Json, Router};
use hellobook_core::{
    create_access_token, hash_password, verify_password, AppError, AppResult, AppState, CurrentUser,
    User,
};
use serde::{Deserialize, Serialize};
use serde_json::json;

pub fn router(state: AppState) -> Router {
    Router::new()
        .route("/api/auth/register", post(register))
        .route("/api/auth/login", post(login_json))
        .route("/api/auth/login/form", post(login_form))
        .route("/api/auth/logout", post(logout))
        .route("/api/auth/me", get(me))
        .with_state(state)
}

#[derive(Debug, Deserialize)]
struct UserCreate {
    username: String,
    email: String,
    password: String,
}

#[derive(Debug, Deserialize)]
struct UserLogin {
    username: String,
    password: String,
}

#[derive(Debug, Deserialize)]
struct LoginForm {
    username: String,
    password: String,
}

#[derive(Debug, Serialize)]
struct Token {
    access_token: String,
    token_type: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    redirect: Option<String>,
}

#[derive(Debug, Serialize)]
struct UserResponse {
    id: i64,
    username: String,
    email: String,
    is_active: bool,
    is_superuser: bool,
    position_id: Option<i64>,
}

impl From<User> for UserResponse {
    fn from(u: User) -> Self {
        Self {
            id: u.id,
            username: u.username,
            email: u.email,
            is_active: u.is_active,
            is_superuser: u.is_superuser,
            position_id: u.position_id,
        }
    }
}

async fn authenticate_user(pool: &sqlx::SqlitePool, username: &str, password: &str) -> Option<User> {
    let user = sqlx::query_as::<_, User>("SELECT * FROM users WHERE username = ?")
        .bind(username)
        .fetch_optional(pool)
        .await
        .ok()
        .flatten()?;
    if verify_password(password, &user.hashed_password) {
        Some(user)
    } else {
        None
    }
}

fn auth_cookie(token: &str, max_age_secs: i64) -> HeaderValue {
    let value = format!(
        "access_token={token}; HttpOnly; Path=/; SameSite=Lax; Max-Age={max_age_secs}"
    );
    HeaderValue::from_str(&value).expect("cookie header")
}

fn token_for_user(state: &AppState, user: &User) -> AppResult<(Token, HeaderValue)> {
    let access_token = create_access_token(
        &user.username,
        &state.settings.secret_key,
        &state.settings.jwt_issuer,
        &state.settings.jwt_audience,
        state.settings.access_token_expire_minutes,
    )?;
    let redirect = if user.is_superuser {
        Some("/admin/users".to_string())
    } else {
        Some("/dashboard".to_string())
    };
    let cookie = auth_cookie(
        &access_token,
        state.settings.access_token_expire_minutes * 60,
    );
    Ok((
        Token {
            access_token,
            token_type: "bearer".into(),
            redirect,
        },
        cookie,
    ))
}

async fn register(
    State(state): State<AppState>,
    Json(body): Json<UserCreate>,
) -> AppResult<Json<UserResponse>> {
    let exists: Option<(i64,)> =
        sqlx::query_as("SELECT id FROM users WHERE username = ?")
            .bind(&body.username)
            .fetch_optional(&state.pool)
            .await?;
    if exists.is_some() {
        return Err(AppError::BadRequest("Username already registered".into()));
    }

    let email_exists: Option<(i64,)> =
        sqlx::query_as("SELECT id FROM users WHERE email = ?")
            .bind(&body.email)
            .fetch_optional(&state.pool)
            .await?;
    if email_exists.is_some() {
        return Err(AppError::BadRequest("Email already registered".into()));
    }

    let hashed = hash_password(&body.password)?;
    let user = sqlx::query_as::<_, User>(
        r#"
        INSERT INTO users (username, email, hashed_password, is_active, is_superuser)
        VALUES (?, ?, ?, 1, 0)
        RETURNING *
        "#,
    )
    .bind(&body.username)
    .bind(&body.email)
    .bind(&hashed)
    .fetch_one(&state.pool)
    .await?;

    Ok(Json(user.into()))
}

async fn login_json(
    State(state): State<AppState>,
    Json(body): Json<UserLogin>,
) -> AppResult<impl IntoResponse> {
    let user = authenticate_user(&state.pool, &body.username, &body.password)
        .await
        .ok_or_else(|| AppError::Unauthorized("Incorrect username or password".into()))?;
    if !user.is_active {
        return Err(AppError::BadRequest("Inactive user".into()));
    }
    let (token, cookie) = token_for_user(&state, &user)?;
    let mut headers = HeaderMap::new();
    headers.insert(header::SET_COOKIE, cookie);
    Ok((headers, Json(token)))
}

async fn login_form(
    State(state): State<AppState>,
    Form(body): Form<LoginForm>,
) -> AppResult<impl IntoResponse> {
    let user = authenticate_user(&state.pool, &body.username, &body.password)
        .await
        .ok_or_else(|| AppError::Unauthorized("Incorrect username or password".into()))?;
    let (token, cookie) = token_for_user(&state, &user)?;
    let mut headers = HeaderMap::new();
    headers.insert(header::SET_COOKIE, cookie);
    Ok((headers, Json(token)))
}

async fn logout() -> impl IntoResponse {
    let mut headers = HeaderMap::new();
    headers.insert(
        header::SET_COOKIE,
        HeaderValue::from_static("access_token=; HttpOnly; Path=/; SameSite=Lax; Max-Age=0"),
    );
    (headers, Json(json!({ "success": true })))
}

async fn me(CurrentUser(user): CurrentUser) -> Json<UserResponse> {
    Json(user.into())
}

#[allow(dead_code)]
fn _status_ok() -> StatusCode {
    StatusCode::OK
}
