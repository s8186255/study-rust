# add-subsystem binary

Prebuilt Windows executable used by this skill. Agents call it directly — no `cargo run`.

Rebuild (from repo root) after changing `crates/*-add-subsystem`:

```powershell
cargo build -p hellobook-add-subsystem --release
Copy-Item -Force target\release\add-subsystem.exe skills\add-subsystem\bin\add-subsystem.exe
```

After `dotnet new -n MyApp`, replace package name with `myapp-add-subsystem`.
