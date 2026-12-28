# Project page

A static site with no build step. Preview it from the repository root and open <http://127.0.0.1:8123/>.

```bash
python3 -m http.server 8123 --bind 127.0.0.1 --directory site
```

- **Tasks:** add an entry to `tasks.json`. Its pictures load when a visitor opens the task.
- **Leaderboard:** add released results to `RESULTS` in `page.js`. The Overall formula is provisional.
- **Opening film:** `film.js` holds the edit and `film/` holds the meshes and motion. It is an animated draft with hand-authored motion and example times. Replace both with a recorded model run before release, then remove the draft label.
