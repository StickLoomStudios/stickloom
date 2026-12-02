// SPDX-License-Identifier: Apache-2.0
use crate::studio;
use crate::worker::Worker;
use laravel::config::Env;
use laravel::foundation::ApplicationBuilder;
use laravel::http::middleware::LimitBody;
use laravel::http::{Next, middleware};
use laravel::prelude::*;
use serde::Serialize;

pub fn configure(port: u16, worker: Option<Worker>) -> ApplicationBuilder {
    let authority = format!("127.0.0.1:{port}");
    let has_worker = worker.is_some();
    Application::configure()
        .replace_env(Env::from_iter([
            ("SERVER_HOST", "127.0.0.1"),
            ("SERVER_PORT", &port.to_string()),
            ("APP_NAME", "StickLoom Studio"),
            ("APP_URL", &format!("http://{authority}")),
            ("APP_DEBUG", "false"),
            ("CACHE_STORE", "memory"),
            ("SESSION_DRIVER", "memory"),
            ("QUEUE_CONNECTION", "sync"),
            ("WORKFLOW_STORE", "memory"),
        ]))
        .with_services(move |services| {
            if let Some(worker) = worker {
                services.instance(worker);
            }
        })
        .with_routing(move |routing, _| {
            routing.routes(routes);
            if has_worker {
                routing.routes(studio::routes);
            }
        })
        .with_middleware(move |middleware, _| {
            middleware.prepend(loopback_only(authority));
            middleware.append(LimitBody::bytes(4_100_000));
        })
}

fn routes(route: &mut Router) {
    route.get("/", async || {
        asset(
            "text/html; charset=utf-8",
            include_bytes!("../../../src/stickloom/studio_assets/index.html"),
        )
    });
    route.get("/studio.css", async || {
        asset(
            "text/css; charset=utf-8",
            include_bytes!("../../../src/stickloom/studio_assets/studio.css"),
        )
    });
    route.get("/studio.mjs", async || {
        asset(
            "text/javascript; charset=utf-8",
            include_bytes!("../../../src/stickloom/studio_assets/studio.mjs"),
        )
    });
    route.get("/library.mjs", async || {
        asset(
            "text/javascript; charset=utf-8",
            include_bytes!("../../../src/stickloom/studio_assets/library.mjs"),
        )
    });
    route.get("/authoring.mjs", async || {
        asset(
            "text/javascript; charset=utf-8",
            include_bytes!("../../../src/stickloom/studio_assets/authoring.mjs"),
        )
    });
    route.get("/apple-icon.svg", async || {
        asset(
            "image/svg+xml",
            include_bytes!("../../../src/stickloom/studio_assets/apple-icon.svg"),
        )
    });
    route.get("/lantern-hero.webp", async || {
        asset(
            "image/webp",
            include_bytes!("../../../src/stickloom/studio_assets/lantern-hero.webp"),
        )
    });
    route.get("/brand-v1/{key}", brand_asset);
    route.get("/api/covers/{key}", cover);
    route.get("/health", health);
    route.post("/api/compatibility", compatibility);
}

async fn brand_asset(Params(key): Params<String>) -> Response {
    macro_rules! branded {
        ($media:literal, $file:literal) => {
            asset(
                $media,
                include_bytes!(concat!("../../../src/stickloom/studio_assets/", $file)),
            )
        };
    }
    match key.as_str() {
        "stickloom.svg" => branded!("image/svg+xml", "apple-icon.svg"),
        "mark.svg" => branded!("image/svg+xml", "stickloom-mark.svg"),
        "favicon-16.png" => branded!("image/png", "favicon-16.png"),
        "favicon-32.png" => branded!("image/png", "favicon-32.png"),
        "apple-touch-icon.png" => branded!("image/png", "apple-touch-icon.png"),
        "stickloom.ico" => branded!("image/x-icon", "stickloom-brand.ico"),
        _ => studio::json_error(404, "Studio could not find that asset."),
    }
}

async fn cover(Params(key): Params<String>) -> Response {
    macro_rules! artwork {
        ($name:literal) => {
            include_bytes!(concat!(
                "../../../src/stickloom/studio_assets/",
                $name,
                ".webp"
            ))
        };
    }
    let body: &[u8] = match key.as_str() {
        "cam-and-follower" => artwork!("cam-and-follower"),
        "cutaway-drive" => artwork!("cutaway-drive"),
        "full-canvas-reference" => artwork!("full-canvas-reference"),
        "lantern-current" => artwork!("lantern-current"),
        "moon-phases" => artwork!("moon-phases"),
        "native-reference" => artwork!("native-reference"),
        "planetary-gearbox" => artwork!("planetary-gearbox"),
        "the-last-ferry" => artwork!("the-last-ferry"),
        "transfer-loop" => artwork!("transfer-loop"),
        _ => return studio::json_error(404, "Studio could not find that item."),
    };
    asset("image/webp", body)
}

#[derive(Serialize)]
struct Health {
    status: &'static str,
    framework: &'static str,
}

async fn health() -> Json<Health> {
    Json(Health {
        status: "ready",
        framework: "laravel-rust",
    })
}

#[laravel::input]
#[validate(anyone)]
struct CompatibilityRequest {
    #[validate(required, max_length(120))]
    title: String,
}

#[derive(Serialize)]
struct CompatibilityReply {
    title: String,
}

async fn compatibility(Valid(request): Valid<CompatibilityRequest>) -> Json<CompatibilityReply> {
    Json(CompatibilityReply {
        title: request.title,
    })
}

#[middleware]
async fn loopback_only(request: Request, next: Next, authority: String) -> Response {
    let trusted_host = request.header("host") == Some(authority.as_str());
    let read_only = matches!(request.method().as_str(), "GET" | "HEAD");
    let valid_origin = request
        .header("origin")
        .and_then(|value| value.strip_prefix("http://"))
        == Some(authority.as_str());
    let json_content = request
        .header("content-type")
        .and_then(|value| value.split(';').next())
        .is_some_and(|value| value.trim().eq_ignore_ascii_case("application/json"));
    let response = if trusted_host && (read_only || valid_origin && json_content) {
        next.run(request).await
    } else {
        studio::json_error(403, "Open Studio at its own local address.")
    };
    response
        .with_header("cache-control", "no-store")
        .with_header("x-content-type-options", "nosniff")
        .with_header("content-security-policy", "default-src 'self'; img-src 'self' blob:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'")
}

fn asset(media_type: &'static str, body: &'static [u8]) -> Response {
    Response::new(body).with_header("content-type", media_type)
}
