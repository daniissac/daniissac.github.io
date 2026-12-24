# daniissac.com

The source for [daniissac.com](https://daniissac.com), a concise professional profile focused on network engineering, observability, and technical education.

## Local preview

The site uses plain HTML and CSS with no packages or build step.

```bash
python3 -m http.server 4173
python3 scripts/check_site.py
```

Then open `http://127.0.0.1:4173/`.

## Deployment

GitHub Actions publishes the files from `main` to GitHub Pages while preserving the custom domain.
