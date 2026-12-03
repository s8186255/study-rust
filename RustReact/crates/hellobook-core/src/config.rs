use serde_json::Value;
use std::env;
use std::fs;
use std::path::{Path, PathBuf};

#[derive(Debug, Clone)]
pub struct Settings {
    pub app_name: String,
    pub app_version: String,
    pub database_url: String,
    pub secret_key: String,
    pub jwt_issuer: String,
    pub jwt_audience: String,
    pub access_token_expire_minutes: i64,
    pub host: String,
    pub port: u16,
    pub root_dir: PathBuf,
}

impl Settings {
    pub fn load(root_dir: PathBuf) -> anyhow::Result<Self> {
        let mut config = Value::Object(serde_json::Map::new());

        let base = root_dir.join("appsettings.json");
        if base.exists() {
            config = read_json(&base)?;
        }

        let env_name = env::var("ASPNETCORE_ENVIRONMENT").unwrap_or_else(|_| "Development".into());
        let env_path = root_dir.join(format!("appsettings.{env_name}.json"));
        if env_path.exists() {
            let override_cfg = read_json(&env_path)?;
            config = deep_merge(config, override_cfg);
        }

        let database_url = normalize_sqlite_url(
            config
                .pointer("/ConnectionStrings/DefaultConnection")
                .and_then(|v| v.as_str())
                .unwrap_or("sqlite:./hellobook.db"),
            &root_dir,
        );

        Ok(Self {
            app_name: config
                .pointer("/App/Name")
                .and_then(|v| v.as_str())
                .unwrap_or("HelloBook")
                .to_string(),
            app_version: config
                .pointer("/App/Version")
                .and_then(|v| v.as_str())
                .unwrap_or("0.1.0")
                .to_string(),
            database_url,
            secret_key: config
                .pointer("/Jwt/SecretKey")
                .and_then(|v| v.as_str())
                .unwrap_or("default-secret-key")
                .to_string(),
            jwt_issuer: config
                .pointer("/Jwt/Issuer")
                .and_then(|v| v.as_str())
                .unwrap_or("hellobook")
                .to_string(),
            jwt_audience: config
                .pointer("/Jwt/Audience")
                .and_then(|v| v.as_str())
                .unwrap_or("hellobook-users")
                .to_string(),
            access_token_expire_minutes: config
                .pointer("/Jwt/AccessTokenExpireMinutes")
                .and_then(|v| v.as_i64())
                .unwrap_or(30),
            host: config
                .pointer("/Server/Host")
                .and_then(|v| v.as_str())
                .unwrap_or("0.0.0.0")
                .to_string(),
            port: config
                .pointer("/Server/Port")
                .and_then(|v| v.as_u64())
                .unwrap_or(8000) as u16,
            root_dir,
        })
    }
}

fn read_json(path: &Path) -> anyhow::Result<Value> {
    let text = fs::read_to_string(path)?;
    Ok(serde_json::from_str(&text)?)
}

fn deep_merge(base: Value, overlay: Value) -> Value {
    match (base, overlay) {
        (Value::Object(mut base_map), Value::Object(overlay_map)) => {
            for (k, v) in overlay_map {
                let entry = base_map.remove(&k).unwrap_or(Value::Null);
                base_map.insert(k, deep_merge(entry, v));
            }
            Value::Object(base_map)
        }
        (_, overlay) => overlay,
    }
}

/// Convert FastAPI-style `sqlite+aiosqlite:///./file.db` into sqlx URL.
fn normalize_sqlite_url(raw: &str, root_dir: &Path) -> String {
    let trimmed = raw
        .trim()
        .strip_prefix("sqlite+aiosqlite://")
        .or_else(|| raw.strip_prefix("sqlite://"))
        .unwrap_or(raw);

    let path_part = trimmed.trim_start_matches('/');
    let path = if Path::new(path_part).is_absolute() {
        PathBuf::from(path_part)
    } else {
        let relative = path_part.trim_start_matches("./");
        root_dir.join(relative)
    };

    let raw_path = path.to_string_lossy();
    // canonicalize() on Windows may yield \\?\C:\... — strip verbatim prefix for sqlx.
    let stripped = raw_path
        .strip_prefix(r"\\?\")
        .or_else(|| raw_path.strip_prefix("//?/"))
        .unwrap_or(raw_path.as_ref());
    let normalized = stripped.replace('\\', "/");

    // Windows drive paths need sqlite:///C:/... (three slashes).
    if normalized.chars().nth(1) == Some(':') || normalized.starts_with('/') {
        format!("sqlite:///{normalized}?mode=rwc")
    } else {
        format!("sqlite:{normalized}?mode=rwc")
    }
}
