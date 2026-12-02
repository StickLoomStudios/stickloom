// SPDX-License-Identifier: Apache-2.0
use std::env;
use std::io::{self, Error, ErrorKind};
use std::path::PathBuf;
use std::process::Stdio;
use std::time::Duration;

use serde::{Deserialize, Serialize};
use serde_json::Value;
use tokio::io::{AsyncBufReadExt, AsyncReadExt, AsyncWriteExt, BufReader};
use tokio::process::{Child, ChildStdin, ChildStdout, Command};
use tokio::sync::{mpsc, oneshot};
use tokio::task::JoinHandle;
use tokio::time::timeout;

const MAX_FRAME: usize = 16 * 1024 * 1024;
const RPC_TIMEOUT: Duration = Duration::from_secs(12);

pub struct Settings {
    python: PathBuf,
    workspace: PathBuf,
    models: Option<PathBuf>,
}

impl Settings {
    pub fn from_environment() -> io::Result<Option<Self>> {
        let Some(python) = env::var_os("STICKLOOM_STUDIO_PYTHON") else {
            return Ok(None);
        };
        let python = PathBuf::from(python);
        if !python.is_absolute() || !python.is_file() {
            return Err(Error::new(
                ErrorKind::InvalidInput,
                "Set STICKLOOM_STUDIO_PYTHON to the managed Python executable.",
            ));
        }
        let workspace = env::var_os("STICKLOOM_STUDIO_WORKSPACE")
            .map(PathBuf::from)
            .ok_or_else(|| {
                Error::new(
                    ErrorKind::InvalidInput,
                    "Set STICKLOOM_STUDIO_WORKSPACE to a local folder.",
                )
            })?;
        if !workspace.is_absolute() {
            return Err(Error::new(
                ErrorKind::InvalidInput,
                "The Studio workspace must be an absolute path.",
            ));
        }
        std::fs::create_dir_all(&workspace)?;
        let workspace = workspace.canonicalize()?;
        let models = env::var_os("STICKLOOM_STUDIO_MODELS")
            .map(PathBuf::from)
            .map(|path| {
                if !path.is_absolute() || !path.is_dir() {
                    Err(Error::new(
                        ErrorKind::InvalidInput,
                        "The model directory must be an existing absolute path.",
                    ))
                } else {
                    path.canonicalize()
                }
            })
            .transpose()?;
        Ok(Some(Self {
            python: python.canonicalize()?,
            workspace,
            models,
        }))
    }

    fn launch(&self) -> io::Result<Process> {
        let mut command = Command::new(&self.python);
        command
            .args(["-I", "-B", "-m", "stickloom.studio_bridge", "--workspace"])
            .arg(&self.workspace)
            .current_dir(&self.workspace)
            .env_remove("PYTHONPATH")
            .env("PYTHONNOUSERSITE", "1")
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::inherit())
            .kill_on_drop(true);
        if let Some(models) = &self.models {
            command.arg("--models").arg(models);
        }
        #[cfg(windows)]
        command.creation_flags(0x0800_0000); // CREATE_NO_WINDOW
        let mut child = command.spawn()?;
        let stdin = child
            .stdin
            .take()
            .ok_or_else(|| Error::other("Worker input is unavailable."))?;
        let stdout = child
            .stdout
            .take()
            .ok_or_else(|| Error::other("Worker output is unavailable."))?;
        Ok(Process {
            child,
            stdin,
            stdout: BufReader::new(stdout),
        })
    }
}

#[derive(Serialize)]
pub struct Request {
    pub action: &'static str,
    pub key: Option<String>,
    pub payload: Option<String>,
}

#[derive(Deserialize)]
pub struct Reply {
    pub status: u16,
    pub kind: String,
    pub body: Value,
}

enum Message {
    Call(Request, oneshot::Sender<io::Result<Reply>>),
    Close,
}

#[derive(Clone)]
pub struct Worker {
    messages: mpsc::Sender<Message>,
    pub workspace: PathBuf,
}

impl Worker {
    pub fn start(settings: Settings) -> (Self, JoinHandle<()>) {
        let workspace = settings.workspace.clone();
        let (messages, receiver) = mpsc::channel(16);
        let actor = tokio::spawn(serve(settings, receiver));
        (
            Self {
                messages,
                workspace,
            },
            actor,
        )
    }

    pub async fn request(&self, request: Request) -> io::Result<Reply> {
        let (reply, response) = oneshot::channel();
        self.messages
            .try_send(Message::Call(request, reply))
            .map_err(|_| Error::other("Studio's local worker is busy or closed."))?;
        response
            .await
            .map_err(|_| Error::other("Studio's local worker stopped."))?
    }

    pub async fn close(&self) {
        let _ = self.messages.send(Message::Close).await;
    }
}

async fn serve(settings: Settings, mut messages: mpsc::Receiver<Message>) {
    let mut process = None;
    while let Some(message) = messages.recv().await {
        let Message::Call(request, answer) = message else {
            break;
        };
        if answer.is_closed() {
            continue;
        }
        if process.is_none() {
            match settings.launch() {
                Ok(child) => process = Some(child),
                Err(error) => {
                    let _ = answer.send(Err(error));
                    continue;
                }
            }
        }
        let result = match timeout(RPC_TIMEOUT, process.as_mut().unwrap().exchange(request)).await {
            Ok(result) => result,
            Err(_) => Err(Error::new(
                ErrorKind::TimedOut,
                "Studio's local worker did not respond.",
            )),
        };
        let failed = result.is_err();
        let _ = answer.send(result);
        if failed && let Some(child) = process.take() {
            child.stop().await;
        }
    }
    if let Some(child) = process {
        child.stop().await;
    }
}

struct Process {
    child: Child,
    stdin: ChildStdin,
    stdout: BufReader<ChildStdout>,
}

impl Process {
    async fn exchange(&mut self, request: Request) -> io::Result<Reply> {
        let mut frame = serde_json::to_vec(&request)?;
        frame.push(b'\n');
        self.stdin.write_all(&frame).await?;
        self.stdin.flush().await?;

        let mut reply = Vec::new();
        (&mut self.stdout)
            .take((MAX_FRAME + 1) as u64)
            .read_until(b'\n', &mut reply)
            .await?;
        if reply.len() > MAX_FRAME || reply.last() != Some(&b'\n') {
            return Err(Error::new(
                ErrorKind::InvalidData,
                "Studio's local worker sent an incomplete frame.",
            ));
        }
        serde_json::from_slice(&reply).map_err(Error::from)
    }

    async fn stop(mut self) {
        drop(self.stdin);
        if timeout(Duration::from_secs(16), self.child.wait())
            .await
            .is_err()
        {
            let _ = self.child.kill().await;
        }
    }
}
