import * as esbuild from "esbuild";
import { mkdirSync, rmSync, writeFileSync, existsSync } from "fs";
import { dirname, resolve } from "path";
import { fileURLToPath } from "url";

const __dirname = dirname(fileURLToPath(import.meta.url));
const www = resolve(__dirname, "../www");
const assets = resolve(www, "assets");
const watch = process.argv.includes("--watch");

function writeIndexHtml() {
  const bust = watch ? `?t=${Date.now()}` : "";
  writeFileSync(
    resolve(www, "index.html"),
    `<!doctype html>
<html lang="zh-CN">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <meta http-equiv="Cache-Control" content="no-cache, no-store, must-revalidate" />
    <title>HelloBook Admin</title>
    <link rel="stylesheet" href="/assets/main.css${bust}" />
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/assets/main.js${bust}"></script>
  </body>
</html>
`,
  );
  if (!existsSync(resolve(assets, "main.css"))) {
    writeFileSync(resolve(assets, "main.css"), "/* bundled styles may live in JS */\n");
  }
}

const buildOptions = {
  entryPoints: [resolve(__dirname, "src/main.tsx")],
  bundle: true,
  outfile: resolve(assets, "main.js"),
  format: "esm",
  jsx: "automatic",
  loader: {
    ".tsx": "tsx",
    ".ts": "ts",
    ".css": "css",
    ".svg": "file",
    ".png": "file",
    ".woff2": "file",
  },
  define: {
    "process.env.NODE_ENV": watch ? '"development"' : '"production"',
  },
  logLevel: "info",
};

function prepareOutDir({ clean }) {
  if (clean) {
    rmSync(www, { recursive: true, force: true });
  }
  mkdirSync(assets, { recursive: true });
}

if (watch) {
  prepareOutDir({ clean: true });
  const ctx = await esbuild.context({
    ...buildOptions,
    plugins: [
      {
        name: "www-index",
        setup(build) {
          build.onEnd((result) => {
            if (result.errors.length) return;
            writeIndexHtml();
            console.log(`[watch] rebuilt → ${www}`);
          });
        },
      },
    ],
  });
  await ctx.watch();
  console.log(`[watch] watching frontend → ${www}`);
} else {
  prepareOutDir({ clean: true });
  await esbuild.build(buildOptions);
  writeIndexHtml();
  console.log("built →", www);
}
