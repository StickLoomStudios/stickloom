// SPDX-License-Identifier: Apache-2.0
mod app;
mod media;
mod studio;
mod worker;

use std::{env, io, process::ExitCode};

fn main() -> ExitCode {
    let port = match env::var("STICKLOOM_STUDIO_PORT") {
        Err(env::VarError::NotPresent) => 8779,
        Ok(value) => match value.parse::<u16>().ok().filter(|port| *port != 0) {
            Some(port) => port,
            None => return invalid_port(),
        },
        Err(_) => return invalid_port(),
    };
    match serve(port) {
        Ok(()) => ExitCode::SUCCESS,
        Err(error) => {
            eprintln!("Studio startup or shutdown failed: {error}");
            ExitCode::FAILURE
        }
    }
}

fn serve(port: u16) -> io::Result<()> {
    let settings = worker::Settings::from_environment()?;
    let runtime = tokio::runtime::Builder::new_multi_thread()
        .enable_all()
        .build()?;
    runtime.block_on(async {
        let managed = settings.map(worker::Worker::start);
        let channel = managed.as_ref().map(|(worker, _)| worker.clone());
        let app = app::configure(port, channel)
            .try_create()
            .map_err(|error| io::Error::other(error.to_string()));
        let result = match app {
            Ok(app) => app.serve((std::net::Ipv4Addr::LOCALHOST, port)).await,
            Err(error) => Err(error),
        };
        if let Some((worker, actor)) = managed {
            worker.close().await;
            let _ = actor.await;
        }
        result
    })
}

fn invalid_port() -> ExitCode {
    eprintln!("Set STICKLOOM_STUDIO_PORT to a TCP port between 1 and 65535.");
    ExitCode::FAILURE
}
