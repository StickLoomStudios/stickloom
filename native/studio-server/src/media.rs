// SPDX-License-Identifier: Apache-2.0
use std::io::{self, Error, ErrorKind, SeekFrom};
use std::path::{Component, Path};

use laravel::axum::body::Body;
use laravel::axum::http::Response as HttpResponse;
use laravel::http::Response;
use tokio::fs::{self, File};
use tokio::io::{AsyncReadExt, AsyncSeekExt};
use tokio_util::io::ReaderStream;

use crate::studio::json_error;

pub async fn deliver(
    workspace: &Path,
    job: &str,
    artifact: &str,
    media_type: &'static str,
    range: Option<&str>,
) -> Response {
    let Ok(file) = open_artifact(workspace, job, artifact).await else {
        return json_error(404, "Studio could not find that item.");
    };
    match open_response(file, media_type, range).await {
        Ok(response) => response,
        Err(_) => json_error(500, "Studio could not open that media file."),
    }
}

async fn open_artifact(workspace: &Path, job: &str, artifact: &str) -> io::Result<File> {
    let relative = Path::new(artifact);
    if !relative
        .components()
        .all(|part| matches!(part, Component::Normal(_)))
    {
        return Err(Error::new(ErrorKind::InvalidData, "Invalid media path."));
    }
    let root = workspace.join("jobs");
    let job_root = root.join(job);
    let selected = fs::canonicalize(root.join(relative)).await?;
    if fs::canonicalize(&job_root).await? != job_root || !selected.starts_with(&job_root) {
        return Err(Error::new(
            ErrorKind::PermissionDenied,
            "Media is outside its job directory.",
        ));
    }
    File::open(selected).await
}

async fn open_response(
    mut file: File,
    media_type: &'static str,
    range: Option<&str>,
) -> io::Result<Response> {
    let length = file.metadata().await?.len();
    if media_type != "video/mp4" {
        let response = HttpResponse::new(Body::from_stream(ReaderStream::new(file)));
        return Ok(Response::from_http(response)
            .with_header("content-type", media_type)
            .with_header("content-length", length.to_string()));
    }
    let Some((start, end)) = window(range, length) else {
        return Ok(json_error(416, "Unsupported byte range.")
            .with_header("content-range", format!("bytes */{length}")));
    };
    let count = end - start + 1;
    if start != 0 {
        file.seek(SeekFrom::Start(start)).await?;
    }
    let stream = Body::from_stream(ReaderStream::new(file.take(count)));
    let response = Response::from_http(HttpResponse::new(stream))
        .with_header("content-type", "video/mp4")
        .with_header("accept-ranges", "bytes")
        .with_header("content-length", count.to_string());
    Ok(if range.is_some() {
        response
            .with_status(206)
            .with_header("content-range", format!("bytes {start}-{end}/{length}"))
    } else {
        response
    })
}

fn window(range: Option<&str>, length: u64) -> Option<(u64, u64)> {
    let last = length.checked_sub(1)?;
    let Some(header) = range else {
        return Some((0, last));
    };
    if header.len() > 80 {
        return None;
    }
    let (start, end) = header.strip_prefix("bytes=")?.split_once('-')?;
    let start = decimal(start)?;
    let end = if end.is_empty() {
        last
    } else {
        decimal(end)?.min(last)
    };
    (start <= end).then_some((start, end))
}

fn decimal(value: &str) -> Option<u64> {
    if !value.bytes().all(|byte| byte.is_ascii_digit()) {
        return None;
    }
    value.parse().ok()
}

#[cfg(test)]
mod tests {
    use super::window;

    #[test]
    fn accepts_complete_and_positive_ranges() {
        assert_eq!(window(None, 500), Some((0, 499)));
        assert_eq!(window(Some("bytes=20-30"), 500), Some((20, 30)));
        assert_eq!(window(Some("bytes=20-"), 500), Some((20, 499)));
        assert_eq!(window(Some("bytes=20-2000"), 500), Some((20, 499)));
    }

    #[test]
    fn rejects_unsupported_or_empty_ranges() {
        for header in [
            "bytes=-30",
            "bytes=30-29",
            "bytes=500-",
            "bytes=+4-",
            "bytes=0-1,2-3",
        ] {
            assert_eq!(window(Some(header), 500), None, "{header}");
        }
        assert_eq!(window(None, 0), None);
    }
}
