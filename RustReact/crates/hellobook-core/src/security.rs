use crate::error::AppError;
use crate::models::User;
use crate::state::AppState;
use axum::extract::FromRequestParts;
use axum::http::request::Parts;
use axum_extra::extract::CookieJar;
use chrono::{Duration, Utc};
use jsonwebtoken::{decode, encode, DecodingKey, EncodingKey, Header, Validation};
use serde::{Deserialize, Serialize};
use sqlx::SqlitePool;

#[derive(Debug, Serialize, Deserialize)]
struct Claims {
    sub: String,
    exp: i64,
    iss: String,
    aud: String,
}

pub fn hash_password(password: &str) -> Result<String, AppError> {
    bcrypt::hash(password, bcrypt::DEFAULT_COST)
        .map_err(|e| AppError::Other(anyhow::anyhow!("bcrypt hash failed: {e}")))
}

pub fn verify_password(plain: &str, hashed: &str) -> bool {
    bcrypt::verify(plain, hashed).unwrap_or(false)
}

pub fn create_access_token(
    username: &str,
    secret: &str,
    issuer: &str,
    audience: &str,
    expire_minutes: i64,
) -> Result<String, AppError> {
    let exp = (Utc::now() + Duration::minutes(expire_minutes)).timestamp();
    let claims = Claims {
        sub: username.to_string(),
        exp,
        iss: issuer.to_string(),
        aud: audience.to_string(),
    };
    encode(
        &Header::default(),
        &claims,
        &EncodingKey::from_secret(secret.as_bytes()),
    )
    .map_err(|e| AppError::Other(anyhow::anyhow!("jwt encode failed: {e}")))
}

pub async fn user_from_token(pool: &SqlitePool, settings: &crate::Settings, token: &str) -> Option<User> {
    let mut validation = Validation::default();
    validation.set_audience(&[settings.jwt_audience.clone()]);
    validation.set_issuer(&[settings.jwt_issuer.clone()]);

    let data = decode::<Claims>(
        token,
        &DecodingKey::from_secret(settings.secret_key.as_bytes()),
        &validation,
    )
    .ok()?;

    sqlx::query_as::<_, User>("SELECT * FROM users WHERE username = ?")
        .bind(&data.claims.sub)
        .fetch_optional(pool)
        .await
        .ok()
        .flatten()
}

fn extract_token(parts: &Parts) -> Option<String> {
    let jar = CookieJar::from_headers(&parts.headers);
    if let Some(cookie) = jar.get("access_token") {
        let value = cookie.value().to_string();
        if !value.is_empty() {
            return Some(value);
        }
    }

    parts
        .headers
        .get(axum::http::header::AUTHORIZATION)
        .and_then(|v| v.to_str().ok())
        .and_then(|v| v.strip_prefix("Bearer "))
        .map(|s| s.to_string())
}

pub struct OptionalUser(pub Option<User>);

impl FromRequestParts<AppState> for OptionalUser {
    type Rejection = AppError;

    async fn from_request_parts(
        parts: &mut Parts,
        state: &AppState,
    ) -> Result<Self, Self::Rejection> {
        let Some(token) = extract_token(parts) else {
            return Ok(OptionalUser(None));
        };
        let user = user_from_token(&state.pool, &state.settings, &token).await;
        Ok(OptionalUser(user))
    }
}

pub struct CurrentUser(pub User);

impl FromRequestParts<AppState> for CurrentUser {
    type Rejection = AppError;

    async fn from_request_parts(
        parts: &mut Parts,
        state: &AppState,
    ) -> Result<Self, Self::Rejection> {
        let OptionalUser(user) = OptionalUser::from_request_parts(parts, state).await?;
        let user = user.ok_or_else(|| AppError::Unauthorized("Not authenticated".into()))?;
        if !user.is_active {
            return Err(AppError::BadRequest("Inactive user".into()));
        }
        Ok(CurrentUser(user))
    }
}

pub fn require_superuser(user: &User) -> Result<(), AppError> {
    if user.is_superuser {
        Ok(())
    } else {
        Err(AppError::Forbidden("需要管理员权限".into()))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn password_roundtrip() {
        let hash = hash_password("admin123").expect("hash");
        assert!(verify_password("admin123", &hash));
        assert!(!verify_password("wrong", &hash));
    }

    #[test]
    fn jwt_issues_token() {
        let token = create_access_token(
            "admin",
            "secret-key-32-chars-minimum!!!!!",
            "hellobook",
            "hellobook-users",
            30,
        )
        .expect("token");
        assert!(!token.is_empty());
    }
}
