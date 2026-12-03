// SPDX-License-Identifier: Apache-2.0
use laravel::axum::body::Bytes;
use laravel::container::Inject;
use laravel::prelude::*;
use serde_json::json;

use crate::media;
use crate::worker::{Reply, Request as WorkerRequest, Worker};

pub fn routes(route: &mut Router) {
    route.get("/api/authoring-contract", authoring_contract);
    route.get("/api/new-project", new_project);
    route.get("/api/examples", examples);
    route.get("/api/examples/{example}", example);
    route.get("/api/capabilities", capabilities);
    route.get("/api/library", library);
    route.post("/api/library", library_change);
    route.get("/api/library/thumbnails/{id}", thumbnail);
    route.get("/api/history", history);
    route.post("/api/{action}", project);
    route.get("/api/jobs/{id}", status);
    route.get("/api/jobs/{id}/{action}", artifact);
    route.post("/api/jobs/{id}/{action}", change_job);
}

async fn authoring_contract(worker: Inject<Worker>) -> Response {
    request(&worker, "authoring-contract", None, None).await
}

async fn new_project(worker: Inject<Worker>) -> Response {
    request(&worker, "new-project", None, None).await
}

async fn examples(worker: Inject<Worker>) -> Response {
    request(&worker, "examples", None, None).await
}

async fn example(worker: Inject<Worker>, Params(key): Params<String>) -> Response {
    request(&worker, "example", Some(key), None).await
}

async fn capabilities(worker: Inject<Worker>) -> Response {
    request(&worker, "capabilities", None, None).await
}

async fn library(worker: Inject<Worker>) -> Response {
    request(&worker, "library", None, None).await
}

async fn history(worker: Inject<Worker>) -> Response {
    request(&worker, "history", None, None).await
}

async fn thumbnail(worker: Inject<Worker>, Params(key): Params<String>) -> Response {
    if !valid_job(&key) {
        return json_error(404, "Studio could not find that item.");
    }
    request(&worker, "thumbnail", Some(key), None).await
}

async fn library_change(worker: Inject<Worker>, payload: Bytes) -> Response {
    let Ok(text) = String::from_utf8(payload.to_vec()) else {
        return json_error(422, "Choose a UTF-8 project.");
    };
    request(&worker, "library-change", None, Some(text)).await
}

async fn project(
    worker: Inject<Worker>,
    Params(action): Params<String>,
    payload: Bytes,
) -> Response {
    let action = match action.as_str() {
        "inspect" => "inspect",
        "preview" => "preview",
        "render" => "render",
        "narration-check" => "narration-check",
        "windows-components" => "windows-components",
        "close-studio" => "close-studio",
        _ => return json_error(404, "Studio could not find that action."),
    };
    let Ok(text) = String::from_utf8(payload.to_vec()) else {
        return json_error(422, "Choose a UTF-8 project.");
    };
    request(&worker, action, None, Some(text)).await
}

async fn status(worker: Inject<Worker>, Params(key): Params<String>) -> Response {
    if !valid_job(&key) {
        return json_error(404, "Studio could not find that item.");
    }
    request(&worker, "status", Some(key), None).await
}

async fn change_job(
    worker: Inject<Worker>,
    Params((key, action)): Params<(String, String)>,
    payload: Bytes,
) -> Response {
    if !valid_job(&key) {
        return json_error(404, "Studio could not find that action.");
    }
    let action = match action.as_str() {
        "cancel" => "cancel",
        "recover" => "recover",
        _ => return json_error(404, "Studio could not find that action."),
    };
    let Ok(text) = String::from_utf8(payload.to_vec()) else {
        return json_error(422, "Choose a UTF-8 request.");
    };
    request(&worker, action, Some(key), Some(text)).await
}

async fn artifact(
    worker: Inject<Worker>,
    Params((key, name)): Params<(String, String)>,
    request: Request,
) -> Response {
    if !valid_job(&key) {
        return json_error(404, "Studio could not find that item.");
    }
    let action = match name.as_str() {
        "video" => "video",
        "captions" => "captions",
        "poster" => "poster",
        "project" => return self::request(&worker, "project", Some(key), None).await,
        _ => return json_error(404, "Studio could not find that item."),
    };
    match worker
        .request(WorkerRequest {
            action,
            key: Some(key.clone()),
            payload: None,
        })
        .await
    {
        Ok(reply) if reply.kind == "file" && reply.status == 200 => {
            let Some(path) = reply.body.as_str() else {
                return json_error(
                    503,
                    "Studio's local worker returned invalid media information.",
                );
            };
            media::deliver(
                &worker.workspace,
                &key,
                path,
                match action {
                    "captions" => "text/vtt",
                    "poster" => "image/png",
                    _ => "video/mp4",
                },
                request.header("range"),
            )
            .await
        }
        Ok(reply) => response(reply),
        Err(_) => unavailable(),
    }
}

async fn request(
    worker: &Worker,
    action: &'static str,
    key: Option<String>,
    payload: Option<String>,
) -> Response {
    match worker
        .request(WorkerRequest {
            action,
            key,
            payload,
        })
        .await
    {
        Ok(reply) => response(reply),
        Err(_) => unavailable(),
    }
}

fn response(reply: Reply) -> Response {
    if !(200..=599).contains(&reply.status) {
        return unavailable();
    }
    match reply.kind.as_str() {
        "application/json" => Response::new(Json(reply.body)).with_status(reply.status),
        "application/json-source" | "image/svg+xml" => match reply.body.as_str() {
            Some(content) => Response::new(content.to_owned())
                .with_status(reply.status)
                .with_header(
                    "content-type",
                    if reply.kind == "application/json-source" {
                        "application/json"
                    } else {
                        "image/svg+xml"
                    },
                ),
            None => unavailable(),
        },
        _ => unavailable(),
    }
}

fn valid_job(key: &str) -> bool {
    key.len() == 24
        && key
            .bytes()
            .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
}

fn unavailable() -> Response {
    json_error(503, "Studio's local renderer is busy or unavailable.")
}

pub fn json_error(status: u16, message: &str) -> Response {
    Response::new(Json(json!({"error": message}))).with_status(status)
}
