use axum::extract::{Path, State};
use axum::routing::{get, post, put};
use axum::{Json, Router};
use hellobook_core::{
    models::{Book, Chapter},
    AppError, AppResult, AppState, CurrentUser,
};
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};

pub fn router(state: AppState) -> Router {
    Router::new()
        .route("/api/book", get(list_books).post(create_book))
        .route("/api/book/", get(list_books).post(create_book))
        .route(
            "/api/book/{book_id}",
            get(get_book).put(update_book).delete(delete_book),
        )
        .route(
            "/api/book/{book_id}/chapters",
            get(list_chapters).post(create_chapter),
        )
        .route(
            "/api/book/{book_id}/chapters/reorder",
            post(reorder_chapters),
        )
        .route(
            "/api/book/{book_id}/chapters/{chapter_id}",
            put(update_chapter).delete(delete_chapter),
        )
        .with_state(state)
}

#[derive(Debug, Deserialize)]
struct BookCreate {
    title: String,
    author: Option<String>,
    description: Option<String>,
    cover_url: Option<String>,
    #[serde(default)]
    is_published: bool,
    #[serde(default)]
    sort_order: i64,
}

#[derive(Debug, Deserialize)]
struct BookUpdate {
    title: Option<String>,
    author: Option<String>,
    description: Option<String>,
    cover_url: Option<String>,
    is_published: Option<bool>,
    sort_order: Option<i64>,
}

#[derive(Debug, Serialize)]
struct BookResponse {
    id: i64,
    title: String,
    author: Option<String>,
    description: Option<String>,
    cover_url: Option<String>,
    is_published: bool,
    sort_order: i64,
    chapter_count: i64,
}

#[derive(Debug, Serialize)]
struct BookDetailResponse {
    id: i64,
    title: String,
    author: Option<String>,
    description: Option<String>,
    cover_url: Option<String>,
    is_published: bool,
    sort_order: i64,
    chapters: Vec<ChapterResponse>,
}

#[derive(Debug, Deserialize)]
struct ChapterCreate {
    title: String,
    content: Option<String>,
    #[serde(default)]
    sort_order: i64,
}

#[derive(Debug, Deserialize)]
struct ChapterUpdate {
    title: Option<String>,
    content: Option<String>,
    sort_order: Option<i64>,
}

#[derive(Debug, Serialize)]
struct ChapterResponse {
    id: i64,
    book_id: i64,
    title: String,
    content: Option<String>,
    sort_order: i64,
    word_count: i64,
}

impl From<Chapter> for ChapterResponse {
    fn from(c: Chapter) -> Self {
        Self {
            id: c.id,
            book_id: c.book_id,
            title: c.title,
            content: c.content,
            sort_order: c.sort_order,
            word_count: c.word_count,
        }
    }
}

#[derive(Debug, Deserialize)]
struct ReorderBody {
    #[serde(default)]
    order: Vec<i64>,
}

async fn chapter_count(pool: &sqlx::SqlitePool, book_id: i64) -> AppResult<i64> {
    let (count,): (i64,) =
        sqlx::query_as("SELECT COUNT(*) FROM chapters WHERE book_id = ?")
            .bind(book_id)
            .fetch_one(pool)
            .await?;
    Ok(count)
}

fn book_response(book: Book, chapter_count: i64) -> BookResponse {
    BookResponse {
        id: book.id,
        title: book.title,
        author: book.author,
        description: book.description,
        cover_url: book.cover_url,
        is_published: book.is_published,
        sort_order: book.sort_order,
        chapter_count,
    }
}

async fn list_books(State(state): State<AppState>) -> AppResult<Json<Vec<BookResponse>>> {
    let books =
        sqlx::query_as::<_, Book>("SELECT * FROM books ORDER BY sort_order, id DESC")
            .fetch_all(&state.pool)
            .await?;
    let mut out = Vec::with_capacity(books.len());
    for book in books {
        let count = chapter_count(&state.pool, book.id).await?;
        out.push(book_response(book, count));
    }
    Ok(Json(out))
}

async fn create_book(
    State(state): State<AppState>,
    CurrentUser(_user): CurrentUser,
    Json(body): Json<BookCreate>,
) -> AppResult<Json<BookResponse>> {
    let book = sqlx::query_as::<_, Book>(
        r#"
        INSERT INTO books (title, author, description, cover_url, is_published, sort_order)
        VALUES (?, ?, ?, ?, ?, ?)
        RETURNING *
        "#,
    )
    .bind(&body.title)
    .bind(&body.author)
    .bind(&body.description)
    .bind(&body.cover_url)
    .bind(body.is_published)
    .bind(body.sort_order)
    .fetch_one(&state.pool)
    .await?;
    Ok(Json(book_response(book, 0)))
}

async fn get_book(
    State(state): State<AppState>,
    Path(book_id): Path<i64>,
) -> AppResult<Json<BookDetailResponse>> {
    let book = sqlx::query_as::<_, Book>("SELECT * FROM books WHERE id = ?")
        .bind(book_id)
        .fetch_optional(&state.pool)
        .await?
        .ok_or_else(|| AppError::NotFound("书籍不存在".into()))?;

    let chapters = sqlx::query_as::<_, Chapter>(
        "SELECT * FROM chapters WHERE book_id = ? ORDER BY sort_order, id",
    )
    .bind(book_id)
    .fetch_all(&state.pool)
    .await?;

    Ok(Json(BookDetailResponse {
        id: book.id,
        title: book.title,
        author: book.author,
        description: book.description,
        cover_url: book.cover_url,
        is_published: book.is_published,
        sort_order: book.sort_order,
        chapters: chapters.into_iter().map(Into::into).collect(),
    }))
}

async fn update_book(
    State(state): State<AppState>,
    CurrentUser(_user): CurrentUser,
    Path(book_id): Path<i64>,
    Json(body): Json<BookUpdate>,
) -> AppResult<Json<BookResponse>> {
    let existing = sqlx::query_as::<_, Book>("SELECT * FROM books WHERE id = ?")
        .bind(book_id)
        .fetch_optional(&state.pool)
        .await?
        .ok_or_else(|| AppError::NotFound("书籍不存在".into()))?;

    let book = sqlx::query_as::<_, Book>(
        r#"
        UPDATE books
        SET title = ?, author = ?, description = ?, cover_url = ?, is_published = ?, sort_order = ?
        WHERE id = ?
        RETURNING *
        "#,
    )
    .bind(body.title.unwrap_or(existing.title))
    .bind(body.author.or(existing.author))
    .bind(body.description.or(existing.description))
    .bind(body.cover_url.or(existing.cover_url))
    .bind(body.is_published.unwrap_or(existing.is_published))
    .bind(body.sort_order.unwrap_or(existing.sort_order))
    .bind(book_id)
    .fetch_one(&state.pool)
    .await?;

    let count = chapter_count(&state.pool, book.id).await?;
    Ok(Json(book_response(book, count)))
}

async fn delete_book(
    State(state): State<AppState>,
    CurrentUser(_user): CurrentUser,
    Path(book_id): Path<i64>,
) -> AppResult<Json<Value>> {
    let _ = sqlx::query_as::<_, Book>("SELECT * FROM books WHERE id = ?")
        .bind(book_id)
        .fetch_optional(&state.pool)
        .await?
        .ok_or_else(|| AppError::NotFound("书籍不存在".into()))?;
    sqlx::query("DELETE FROM books WHERE id = ?")
        .bind(book_id)
        .execute(&state.pool)
        .await?;
    Ok(Json(json!({ "success": true })))
}

async fn list_chapters(
    State(state): State<AppState>,
    Path(book_id): Path<i64>,
) -> AppResult<Json<Vec<ChapterResponse>>> {
    let _ = sqlx::query_as::<_, Book>("SELECT * FROM books WHERE id = ?")
        .bind(book_id)
        .fetch_optional(&state.pool)
        .await?
        .ok_or_else(|| AppError::NotFound("书籍不存在".into()))?;
    let chapters = sqlx::query_as::<_, Chapter>(
        "SELECT * FROM chapters WHERE book_id = ? ORDER BY sort_order, id",
    )
    .bind(book_id)
    .fetch_all(&state.pool)
    .await?;
    Ok(Json(chapters.into_iter().map(Into::into).collect()))
}

async fn create_chapter(
    State(state): State<AppState>,
    CurrentUser(_user): CurrentUser,
    Path(book_id): Path<i64>,
    Json(body): Json<ChapterCreate>,
) -> AppResult<Json<ChapterResponse>> {
    let _ = sqlx::query_as::<_, Book>("SELECT * FROM books WHERE id = ?")
        .bind(book_id)
        .fetch_optional(&state.pool)
        .await?
        .ok_or_else(|| AppError::NotFound("书籍不存在".into()))?;

    let content = body.content.clone().unwrap_or_default();
    let word_count = content.chars().count() as i64;
    let chapter = sqlx::query_as::<_, Chapter>(
        r#"
        INSERT INTO chapters (book_id, title, content, sort_order, word_count)
        VALUES (?, ?, ?, ?, ?)
        RETURNING *
        "#,
    )
    .bind(book_id)
    .bind(&body.title)
    .bind(&body.content)
    .bind(body.sort_order)
    .bind(word_count)
    .fetch_one(&state.pool)
    .await?;
    Ok(Json(chapter.into()))
}

async fn update_chapter(
    State(state): State<AppState>,
    CurrentUser(_user): CurrentUser,
    Path((book_id, chapter_id)): Path<(i64, i64)>,
    Json(body): Json<ChapterUpdate>,
) -> AppResult<Json<ChapterResponse>> {
    let existing = sqlx::query_as::<_, Chapter>(
        "SELECT * FROM chapters WHERE id = ? AND book_id = ?",
    )
    .bind(chapter_id)
    .bind(book_id)
    .fetch_optional(&state.pool)
    .await?
    .ok_or_else(|| AppError::NotFound("章节不存在".into()))?;

    let title = body.title.unwrap_or(existing.title);
    let content = if body.content.is_some() {
        body.content
    } else {
        existing.content
    };
    let sort_order = body.sort_order.unwrap_or(existing.sort_order);
    let word_count = content.as_ref().map(|c| c.chars().count() as i64).unwrap_or(0);

    let chapter = sqlx::query_as::<_, Chapter>(
        r#"
        UPDATE chapters
        SET title = ?, content = ?, sort_order = ?, word_count = ?
        WHERE id = ? AND book_id = ?
        RETURNING *
        "#,
    )
    .bind(&title)
    .bind(&content)
    .bind(sort_order)
    .bind(word_count)
    .bind(chapter_id)
    .bind(book_id)
    .fetch_one(&state.pool)
    .await?;
    Ok(Json(chapter.into()))
}

async fn delete_chapter(
    State(state): State<AppState>,
    CurrentUser(_user): CurrentUser,
    Path((book_id, chapter_id)): Path<(i64, i64)>,
) -> AppResult<Json<Value>> {
    let _ = sqlx::query_as::<_, Chapter>(
        "SELECT * FROM chapters WHERE id = ? AND book_id = ?",
    )
    .bind(chapter_id)
    .bind(book_id)
    .fetch_optional(&state.pool)
    .await?
    .ok_or_else(|| AppError::NotFound("章节不存在".into()))?;

    sqlx::query("DELETE FROM chapters WHERE id = ? AND book_id = ?")
        .bind(chapter_id)
        .bind(book_id)
        .execute(&state.pool)
        .await?;
    Ok(Json(json!({ "success": true })))
}

async fn reorder_chapters(
    State(state): State<AppState>,
    CurrentUser(_user): CurrentUser,
    Path(book_id): Path<i64>,
    Json(body): Json<ReorderBody>,
) -> AppResult<Json<Value>> {
    for (idx, chapter_id) in body.order.iter().enumerate() {
        sqlx::query(
            "UPDATE chapters SET sort_order = ? WHERE id = ? AND book_id = ?",
        )
        .bind(idx as i64)
        .bind(chapter_id)
        .bind(book_id)
        .execute(&state.pool)
        .await?;
    }
    Ok(Json(json!({ "success": true })))
}
