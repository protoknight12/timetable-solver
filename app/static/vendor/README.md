# Vendored front-end libraries

Served by Flask so the app works without an internet connection (local installs).
Copied unchanged from the npm packages, except that the `sourceMappingURL` comments
were removed (the source maps are not shipped).

| Folder | npm package | Files |
|---|---|---|
| `bootstrap-5.3.3/` | `bootstrap@5.3.3` | `dist/css/bootstrap.min.css`, `dist/js/bootstrap.bundle.min.js` |
| `bootstrap-icons-1.11.3/` | `bootstrap-icons@1.11.3` | `font/bootstrap-icons.min.css`, `font/fonts/*.woff2`, `*.woff` |
| `htmx-2.0.4/` | `htmx.org@2.0.4` | `dist/htmx.min.js` |

All three are MIT-licensed; each folder keeps the package's `LICENSE`.
To upgrade, replace the files, rename the folder to the new version and update `app/templates/base.html`.
