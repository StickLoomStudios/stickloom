// SPDX-License-Identifier: Apache-2.0
use laravel::axum::body::Bytes;
use laravel::container::Inject;
use laravel::prelude::*;
use serde_json::json;

use crate::media;
use crate::worker::{Reply, Request as WorkerRequest, Worker};

pub fn routes(route: &mut Router) {
    route.get("/api/examples", examples);
    route.get("/api/examples/{example}", example);
    route.get("/api/capabilities", capabilities);
    route.post("/api/{action}", project);
    route.get("/api/jobs/{id}", status);
    route.get("/api/jobs/{id}/{action}", artifact);
    route.post("/api/jobs/{id}/{action}", change_job);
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

async fn project(
    worker: Inject<Worker>,
    Params(action): Params<String>,
    payload: Bytes,
) -> Response {
    let action = match action.as_str() {
        "inspect" => "inspect",
        "preview" => "preview",
        "render" => "render",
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
                action == "captions",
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
