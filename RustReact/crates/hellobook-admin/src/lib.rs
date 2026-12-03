mod departments;
mod permissions;
mod positions;
mod roles;
mod schemas;
mod users;

use axum::Router;
use hellobook_core::AppState;

pub fn router(state: AppState) -> Router {
    Router::new()
        .merge(users::routes())
        .merge(roles::routes())
        .merge(departments::routes())
        .merge(positions::routes())
        .merge(permissions::routes())
        .with_state(state)
}
