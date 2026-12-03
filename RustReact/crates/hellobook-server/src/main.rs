mod frontend;
mod seed;

use axum::body::Body;
use axum::extract::Request;
use axum::http::{header, HeaderValue, StatusCode};
use axum::middleware::{self, Next};
use axum::response::{Html, IntoResponse, Response};
use axum::routing::get;
use axum::{Json, Router};
use frontend::{build_once, resolve_root, FrontendWatch};
use hellobook_core::{AppState, Settings};
use serde_json::json;
use sqlx::sqlite::SqlitePoolOptions;
use std::net::SocketAddr;
use std::path::PathBuf;
use tower_http::services::ServeDir;

#[tokio::main]
async fn main() -> anyhow::Result<()> {
    tracing_subscriber::fmt()
        .with_env_filter(
            tracing_subscriber::EnvFilter::try_from_default_env()
                .unwrap_or_else(|_| "hellobook_server=info,tower_http=info".into()),
        )
        .init();

    let root = resolve_root();
    let settings = Settings::load(root.clone())?;
    tracing::info!(
        app = %settings.app_name,
        version = %settings.app_version,
        db = %settings.database_url,
        "starting"
    );

    let pool = SqlitePoolOptions::new()
        .max_connections(5)
        .connect(&settings.database_url)
        .await?;

    let migrations = root.join("migrations");
    sqlx::migrate::Migrator::new(migrations.as_path())
        .await?
        .run(&pool)
        .await?;

    seed::seed_database(&pool).await?;

    let frontend_dir = root.join("frontend");
    let www_dir = root.join("www");
    std::fs::create_dir_all(www_dir.join("assets"))?;

    let watch_enabled = std::env::var("HELLOBOOK_FRONTEND_WATCH")
        .map(|v| v != "0")
        .unwrap_or(true);

    let _watch_guard = if watch_enabled {
        Some(FrontendWatch::start(&frontend_dir)?)
    } else {
        if !www_dir.join("index.html").exists() {
            build_once(&frontend_dir);
        }
        None
    };

    let state = AppState::new(pool, settings.clone());

    let api = Router::new()
        .route("/api/health", get(health))
        .merge(hellobook_auth::router(state.clone()))
        .merge(hellobook_admin::router(state.clone()))
        .merge(hellobook_book::router(state.clone()));

    // Same-origin SPA — no CORS layer (wildcard ACAO + credentials breaks some browsers).
    let app = Router::new()
        .merge(api)
        .nest_service("/assets", ServeDir::new(www_dir.join("assets")))
        .fallback(move |req: Request| {
            let www_dir = www_dir.clone();
            async move { spa_fallback(req, www_dir).await }
        })
        .layer(middleware::from_fn(no_cache_static));

    let addr: SocketAddr = format!("{}:{}", settings.host, settings.port).parse()?;
    tracing::info!("listening on http://{addr}");
    let listener = tokio::net::TcpListener::bind(addr).await?;
    axum::serve(listener, app).await?;
    Ok(())
}

async fn health() -> Json<serde_json::Value> {
    Json(json!({ "status": "ok" }))
}

async fn no_cache_static(req: Request, next: Next) -> Response {
    let path = req.uri().path().to_string();
    let mut response = next.run(req).await;
    if path == "/" || path.starts_with("/assets") || path.ends_with(".html") {
        response.headers_mut().insert(
            header::CACHE_CONTROL,
            HeaderValue::from_static("no-cache, no-store, must-revalidate"),
        );
        response
            .headers_mut()
            .insert(header::PRAGMA, HeaderValue::from_static("no-cache"));
    }
    response
}

async fn spa_fallback(req: Request, www_dir: PathBuf) -> Response {
    let path = req.uri().path();
    if path.starts_with("/api/") {
        return (StatusCode::NOT_FOUND, Json(json!({ "detail": "Not Found" }))).into_response();
    }

    let trimmed = path.trim_start_matches('/');
    if !trimmed.is_empty() {
        let candidate = www_dir.join(trimmed);
        if candidate.is_file() {
            if let Ok(bytes) = tokio::fs::read(&candidate).await {
                let mut res = Response::new(Body::from(bytes));
                if let Some(mime) = mime_guess(trimmed) {
                    res.headers_mut().insert(header::CONTENT_TYPE, mime);
                }
                return res;
            }
        }
    }

    let index = www_dir.join("index.html");
    if !index.exists() {
        return spa_missing().into_response();
    }
    match tokio::fs::read(&index).await {
        Ok(bytes) => Response::builder()
            .status(StatusCode::OK)
            .header(header::CONTENT_TYPE, "text/html; charset=utf-8")
            .body(Body::from(bytes))
            .unwrap_or_else(|_| StatusCode::INTERNAL_SERVER_ERROR.into_response()),
        Err(_) => spa_missing().into_response(),
    }
}

fn mime_guess(path: &str) -> Option<HeaderValue> {
    let mime = if path.ends_with(".js") {
        "application/javascript"
    } else if path.ends_with(".css") {
        "text/css"
    } else if path.ends_with(".html") {
        "text/html; charset=utf-8"
    } else if path.ends_with(".svg") {
        "image/svg+xml"
    } else if path.ends_with(".woff2") {
        "font/woff2"
    } else if path.ends_with(".png") {
        "image/png"
    } else {
        return None;
    };
    HeaderValue::from_str(mime).ok()
}

fn spa_missing() -> Html<&'static str> {
    Html(
        "<h1>Frontend not built</h1>\
         <p>Run <code>cd frontend && npm run watch</code> \
         (or <code>npm run build</code>), or start with default watch.</p>",
    )
}
