# Screenshots

**Placeholders.** No image-capture tooling is available in this environment (no browser/GUI automation), so this sprint documents exactly what should be captured and where it goes, rather than fabricating or omitting screenshots silently. Add the real images to this directory using the exact filenames below, and the references in the root [`README.md`](../../README.md) and module READMEs will resolve automatically.

| Filename | What to capture | How |
|---|---|---|
| `retailiq-dashboard.png` | The Next.js dashboard (Sprint 11) — see [`frontend/`](../../frontend/) | `npm run dev` in `frontend/` against a running API, screenshot the full page |
| `swagger-ui.png` | The Swagger UI at `http://localhost:8000/docs`, ideally with one endpoint (e.g. `POST /api/v1/auth/login`) expanded | `docker compose up -d --build`, open the URL, expand an endpoint, screenshot |
| `swagger-schemas.png` | The "Schemas" section at the bottom of `/docs`, showing the Pydantic models | Same as above, scroll to Schemas |
| `powerbi-executive-dashboard.png` | The Executive Dashboard (Sprint 5) — see [`dashboard/`](../../dashboard/) | Open the `.pbip` project in Power BI Desktop |
| `powerbi-sales-dashboard.png` | The Sales Dashboard (Sprint 5) | Same as above |
| `ci-pipeline-passing.png` | A green run of [`.github/workflows/ci.yml`](../../.github/workflows/ci.yml) in the GitHub Actions tab | After the first push to GitHub, once CI has run |

## Adding a real screenshot

1. Save the image as one of the exact filenames above, in this directory.
2. It will then render wherever it's already referenced (root `README.md`'s Screenshots section).
3. Keep images reasonably small (PNG, cropped to the relevant UI — not a full 4K desktop capture) so the repository doesn't accumulate multi-MB binary diffs on every re-capture.
