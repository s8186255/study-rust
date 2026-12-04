use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::Mutex;

pub struct FrontendWatch {
    child: Mutex<Option<Child>>,
}

impl FrontendWatch {
    pub fn start(frontend_dir: &Path) -> anyhow::Result<Self> {
        if !frontend_dir.join("package.json").exists() {
            tracing::warn!("frontend/package.json missing; skip frontend watch");
            return Ok(Self {
                child: Mutex::new(None),
            });
        }

        let npm = if cfg!(windows) { "npm.cmd" } else { "npm" };
        let child = Command::new(npm)
            .args(["run", "watch"])
            .current_dir(frontend_dir)
            .stdout(Stdio::inherit())
            .stderr(Stdio::inherit())
            .spawn();

        match child {
            Ok(child) => {
                tracing::info!("frontend watch started (pid={})", child.id());
                Ok(Self {
                    child: Mutex::new(Some(child)),
                })
            }
            Err(err) => {
                tracing::error!("npm not found or failed to start watch: {err}");
                let _ = build_once(frontend_dir);
                Ok(Self {
                    child: Mutex::new(None),
                })
            }
        }
    }

    pub fn stop(&self) {
        if let Ok(mut guard) = self.child.lock() {
            if let Some(mut child) = guard.take() {
                let _ = child.kill();
                let _ = child.wait();
                tracing::info!("frontend watch stopped");
            }
        }
    }
}

impl Drop for FrontendWatch {
    fn drop(&mut self) {
        self.stop();
    }
}

pub fn build_once(frontend_dir: &Path) -> bool {
    if !frontend_dir.join("package.json").exists() {
        tracing::warn!("frontend/package.json missing; skip frontend build");
        return false;
    }
    let npm = if cfg!(windows) { "npm.cmd" } else { "npm" };
    match Command::new(npm)
        .args(["run", "build"])
        .current_dir(frontend_dir)
        .status()
    {
        Ok(status) if status.success() => {
            tracing::info!("frontend build ok");
            true
        }
        Ok(status) => {
            tracing::error!("frontend build failed: {status}");
            false
        }
        Err(err) => {
            tracing::error!("npm not found; skip frontend build: {err}");
            false
        }
    }
}

pub fn resolve_root() -> PathBuf {
    // Prefer CARGO_MANIFEST_DIR/../.. when running via cargo; fall back to cwd.
    let manifest = PathBuf::from(env!("CARGO_MANIFEST_DIR"));
    let workspace = manifest.join("../..");
    if workspace.join("Cargo.toml").exists() {
        let canonical = workspace
            .canonicalize()
            .unwrap_or_else(|_| std::env::current_dir().unwrap_or_else(|_| PathBuf::from(".")));
        strip_verbatim_prefix(canonical)
    } else {
        strip_verbatim_prefix(
            std::env::current_dir().unwrap_or_else(|_| PathBuf::from(".")),
        )
    }
}

fn strip_verbatim_prefix(path: PathBuf) -> PathBuf {
    let s = path.to_string_lossy();
    if let Some(rest) = s.strip_prefix(r"\\?\") {
        PathBuf::from(rest)
    } else {
        path
    }
}
